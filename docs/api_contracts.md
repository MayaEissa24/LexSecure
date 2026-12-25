# LexSecure API contracts

This document is for the whole LexSecure team. It describes what the backend
accepts and returns, and what each module must provide.

**Status:** the GAN is real. Encryption, LLM summary, detector and SHAP are
**mocks**. Error correction works but is temporary. The mock encryption does
**not** encrypt, so use invented messages only.

## General rules

- Address during development: `http://localhost:8000`. Live documentation: `/docs`.
- Every route except register, login, `/` and `/health` needs the header
  `Authorization: Bearer <token>`. Tokens expire after 1 hour.
- Stored images are always 256x256 PNG files. Never convert them to JPEG or
  resize them: this destroys the hidden data.
- Uploads: at most 5 MB and 25 million pixels. The real file content is checked,
  not the file name.
- `is_mock: true` means the result is not real. The frontend must show
  "Demo result".
- The database and the logs never contain messages, summaries or keys.

### Errors

Errors look like `{"detail": "The key is wrong."}`. When a field is missing or
invalid, `detail` is a list: `[{"loc": ["body", "key"], "msg": "..."}]`.

These can happen on any route that needs them:

| Code | Meaning |
|---|---|
| 401 | Not logged in, or the token expired |
| 413 | The image is too large |
| 415 | The file is not a valid image of an accepted type |
| 422 | A field is missing or invalid |

## Login

| Route | Input | Output | Other errors |
|---|---|---|---|
| `POST /api/auth/register` | JSON `email`, `full_name` (1-100 characters), `password` (at least 8 characters, at most 72 bytes) | 201 `{id, email, full_name}` | 409 email already registered |
| `POST /api/auth/login` | **Form** `username` (the email), `password` | 200 `{access_token, token_type}` | 401 wrong email or password |
| `GET /api/auth/me` | - | 200 `{id, email, full_name}` | |

## Messages

### `POST /api/messages/summarize` (mock)

- Input: JSON `{"text": "..."}`, 1 to 20,000 characters
- Output: 200 `{"summary": "...", "is_mock": true}`

Nothing is saved. The sender must approve or edit the summary, and the frontend
sends the approved text to `embed`.

### `GET /api/messages/inbox`

Output: 200, a list with the newest message first. It contains only messages
sent to the logged-in user.

```json
[{
  "id": 1,
  "sender_name": "User A",
  "sender_email": "a@example.com",
  "sent_at": "2026-12-25T18:00:00Z",
  "opened_at": null,
  "image_url": "/api/messages/1/image"
}]
```

`opened_at` is set the first time the message is read with the right key.

### `GET /api/messages/{message_id}/image`

- Output: 200, the PNG file
- 404 for everyone except the receiver, including the sender

## Steganography

### `POST /api/steganography/embed` (real GAN, mock encryption)

Input: multipart form

| Field | Rule |
|---|---|
| `receiver_email` | Email of a registered user |
| `message` | The approved text. With the mock encryption, at most 3,989 bytes: about 3,900 English or 1,900 Arabic letters |
| `key` | 8 to 128 characters. It is not saved. The sender must give it to the receiver in another safe way |
| `image` | PNG or JPEG. It is resized and cropped to 256x256 |

Steps: encrypt, add error correction, hide, save as PNG in memory, extract again,
compare. The message is saved and sent only if the comparison is exact.

- Output: 201 `{"message_id": 1, "receiver_email": "b@example.com", "is_mock": true}`
- 404 no user has this email
- 422 the message is empty or too long
- 422 `This image cannot carry the message safely. Please choose another image.`

### `POST /api/steganography/extract` (real GAN, mock encryption)

- Input: JSON `{"message_id": 1, "key": "..."}`
- Output: 200 `{"message_id": 1, "message": "...", "is_mock": true}`
- 400 `The key is wrong.`
- 404 for everyone except the receiver, even with the right key
- 422 the stored image is damaged

## Detection

Input for both: multipart form with `image`, a PNG of exactly 256x256 pixels.
Uploaded images and results are not saved at the moment.

| Route | Output |
|---|---|
| `POST /api/detection/predict` (mock) | 200 `{"label": "cover" or "stego", "probability": 0.5, "is_mock": true}` |
| `POST /api/explain/shap` (mock) | 200 `{"explanation": "...", "heatmap": null, "is_mock": true}` |

`probability` is between 0 and 1 and says how sure the detector is of `label`.
`heatmap` will be a PNG picture as base64 text.

## What each module must provide

The backend calls these Python functions in `backend/services/`. When a real
module arrives, only its service file changes.

| Module | Functions | Status |
|---|---|---|
| GAN | `capacity_bytes() -> int`, `embed(cover_file: bytes, payload: bytes) -> bytes` (PNG), `extract(stego_png: bytes) -> bytes` | Real, `ai_models/gan` v3 |
| Error correction | `max_data_bytes(frame_size) -> int`, `encode(data, frame_size) -> bytes`, `decode(frame) -> bytes` | Works, temporary |
| Encryption | `encrypt(message: str, key: str) -> bytes`, `decrypt(data: bytes, key: str) -> str`; raises `WrongKeyError` for a wrong key | Mock |
| LLM | `summarize(text: str) -> dict` with `summary`, `is_mock` | Mock |
| Detector | `predict(image_png: bytes) -> dict` with `label`, `probability`, `is_mock` | Mock |
| SHAP | `explain(image_png: bytes) -> dict` with `explanation`, `heatmap`, `is_mock` | Mock |

The GAN hides exactly 8,192 bytes. The temporary error correction can repair 64
wrong bytes in every block of 255, which leaves 4,056 bytes for encrypted data.

## The team must confirm

| Topic | Question |
|---|---|
| GAN and decoder | Who owns them? The GAN commits are by NourMohamed02. Is v3 the final model? |
| Encryption | Who owns it? Which method, how is the key made from the user's text, and how many extra bytes does it add? |
| Error correction | Who owns it? Can we keep the temporary version? |
| LLM | Who owns it? Which model? Does the text leave our computers? |
| Detector | Who delivers the trained model file, and when? Was it trained with images from GAN v3? Git ignores `.pt` and `.pth` files unless `.gitignore` has an exception. |
| SHAP | Who delivers the code, and when? Is a base64 PNG heatmap suitable? |
| Labels | The classifier says `clean`; the API says `cover`. Is `cover` correct for everyone? |
| Message size | Is about 3,900 English or 1,900 Arabic letters enough? |
| Key | How does the sender give the key to the receiver? |

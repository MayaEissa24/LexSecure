# LexSecure API contracts

This document is for the whole LexSecure team. It describes what the backend
accepts and returns, and what each module must provide.

**Status:** every module is real: GAN, encryption, error correction, detector and
SHAP. This is a student project: use invented messages only.

## General rules

- Address during development: `http://localhost:8000`. Live documentation: `/docs`.
- Every route except register, login, `/` and `/health` needs the header
  `Authorization: Bearer <token>`. Tokens expire after 1 hour.
- Stored images are always 256x256 PNG files. Never convert them to JPEG or
  resize them: this destroys the hidden data.
- Uploads: at most 5 MB and 25 million pixels. The real file content is checked,
  not the file name.
- The database and the logs never contain messages or keys. The case number is
  stored as readable text: do not write client names or private details in it.
- A message that belongs to someone else gives the same 404 as a message that
  does not exist.

### Errors

Errors look like `{"detail": "Message not found."}`. When a field is missing or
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

## The flow

1. The sender calls `prepare`. The answer has the key, once only.
2. The sender looks at the image, the original photo, the detector result and SHAP.
3. The sender calls `send`, or calls `prepare` again to regenerate.
4. The sender gives the key to the receiver in another safe way, never with the image.
5. The receiver finds the message in the inbox and calls `extract` with the key.

Before `send`, the receiver sees nothing.

## Sending

### `POST /api/steganography/prepare`

Input: JSON

| Field | Rule |
|---|---|
| `receiver_email` | Email of a registered user |
| `message` | At most 6,587 bytes: about 6,500 English or 3,200 Arabic letters |
| `case_number` | Optional. At most 20 characters: letters, numbers, spaces and `-` `/` `.` |
| `replace_message_id` | Optional, to regenerate. The ID of the sender's prepared message to replace |

The backend creates a new key, encrypts the message, hides it in a random
approved photo and reads it back to check it. It tries up to 5 photos. The
sender never chooses or uploads a photo.

Output: 201

```json
{
  "message_id": 1,
  "receiver_email": "b@example.com",
  "case_number": "24-0817",
  "image_url": "/api/messages/1/image",
  "original_url": "/api/messages/1/original",
  "key": "44 characters",
  "key_fingerprint": "a1b2-c3d4"
}
```

- **The key is shown only here.** It is not saved. If it is lost, the sender must
  prepare the message again. The frontend must not store it.
- The fingerprint is not secret. Both people can compare it to check that they
  have the same key.
- **Regenerate:** send the message again with `replace_message_id`. The new image
  has a new key and a different photo (if there is another one). The old image is
  deleted and can never be sent. If regenerating fails, the old image is kept.

| Code | Meaning |
|---|---|
| 404 | No user has this email, or the message to replace was not found |
| 409 | The message to replace was already sent |
| 422 | The message is empty or too long, or the case number is not valid |
| 503 | No photo is available, all photos are used, or 5 photos failed |

### `POST /api/messages/{message_id}/send`

Delivers a prepared message. No input.

- Output: 200 `{"message_id": 1, "sent_at": "2026-12-26T18:00:00Z"}`
- 404 for everyone except the sender
- 409 `This message was already sent.`

### `GET /api/messages/{message_id}/image`

- Output: 200, the PNG file with the hidden message
- The sender can always see it. The receiver can see it only after it is sent.
- 404 for everyone else

### `GET /api/messages/{message_id}/original`

- Output: 200, the photo before the message was hidden, as a 256x256 PNG with the
  same crop
- 404 for everyone except the sender, including the receiver

## Receiving

### `GET /api/messages/inbox`

Output: 200, a list with the newest message first. It contains only messages
that were sent to the logged-in user.

```json
[{
  "id": 1,
  "sender_name": "User A",
  "sender_email": "a@example.com",
  "case_number": "24-0817",
  "sent_at": "2026-12-26T18:00:00Z",
  "opened_at": null,
  "status": "New",
  "image_url": "/api/messages/1/image"
}]
```

`status` is `New` or `Opened`. `opened_at` is set the first time the receiver
opens the message with the right key. A wrong key changes nothing.

### `POST /api/steganography/extract`

- Input: JSON `{"message_id": 1, "key": "..."}`
- Output: 200 `{"message_id": 1, "message": "..."}`
- 400 `The key is not valid. Check that you copied it completely.`
- 400 `Authentication failed: wrong key or corrupted message.` The two cases are
  not separated on purpose.
- 404 for everyone except the receiver, and for the receiver before it is sent
- 422 the stored image is damaged

## Activity log

The table `activity_logs` says who did what and when. It has no page and no route: only someone with
access to the database can read it. It never contains a message, key, password or email.

| Column | Content |
|---|---|
| `user_id` | The number of the user |
| `action` | `login`, `prepare`, `send`, `open` or `wrong_key` |
| `communication_id` | The number of the message. Empty for a login, and for an image that was replaced |
| `created_at` | The time |

- An entry is saved together with the action, so an action that failed is not logged as done.
- `open` is saved every time a message is opened, not only the first time.
- `wrong_key` can also mean that the image was changed: the two cases can't be separated.
- Not logged: failed logins, damaged images, and messages that a user is not allowed to see.

## Detection and SHAP

Results are not saved.

| Route | Input |
|---|---|
| `POST /api/detection/predict/{message_id}` | A prepared message |
| `POST /api/explain/shap/{message_id}` | A prepared message |
| `POST /api/detection/predict` | Multipart form with `image`, an 8-bit PNG of exactly 256x256 pixels |
| `POST /api/explain/shap` | Multipart form with `image`, an 8-bit PNG of exactly 256x256 pixels |

With a message ID, only the sender can use them (404 for everyone else), and only
before sending (409 after). A `stego` result never blocks sending: the sender can
regenerate or send anyway.

### Detector result

```json
{
  "label": "stego",
  "probability": 0.55,
  "cover_probability": 0.45,
  "stego_probability": 0.55
}
```

`probability` belongs to `label`. The two others are for the two bars.

**How good is it?** The detector is only a little better than guessing (50%), and
most results are close to 50%. The website must not make a result look certain.

| Test | Accuracy | Stego images caught | Normal photos called stego |
|---|---|---|---|
| Team test: 150 photos, with and without a message | 63% | 72% | 47% |
| Our 26 approved photos, with and without a message | 69% | 81% | 42% |

Our own test is small: with 26 photos, one photo more or less changes a result by up to 4%.

### SHAP result

```json
{
  "label": "stego",
  "explanation": "The detector leaned towards Stego, and the middle right area pushed most in that direction.",
  "note": "SHAP explains the detector's decision. It does not prove that the decision is right.",
  "regions": [
    {"name": "Middle right", "pushes_towards": "stego", "share": 0.23},
    {"name": "Middle left", "pushes_towards": "stego", "share": 0.19},
    {"name": "Upper left", "pushes_towards": "stego", "share": 0.14}
  ],
  "heatmap": "base64 text of a 256x256 PNG"
}
```

- **Heatmap:** the image in grey, with **red = towards Stego** and **blue = towards
  Cover**. The team's own SHAP plots use the opposite colours.
- Strong colours show which areas mattered most in this image. They do not mean
  that the detector is sure, so show the percentages next to the heatmap.
- **Regions:** the 3 most important of 9 places, strongest first: Upper left, Upper
  centre, Upper right, Middle left, Centre, Middle right, Lower left, Lower centre
  and Lower right. `share` is the region's part of the influence of all 9.
- Always show `note`.
- SHAP explains one image at a time. On Hana's laptop, each image takes about 1
  second, and requests wait for each other. The whole server needs about 0.7 GB of
  memory, and up to about 2.3 GB while SHAP works. Show a loading state.
- 503 the reference photos are missing, or SHAP could not explain the image. The
  message can still be sent.

### SHAP reference photos

SHAP compares each image with 10 normal photos, always the same ones.

- Now: the first 10 approved photos in `assets/covers`, by name: 000, 001, 002, 003, 004,
  009, 010, 011, 013 and 015. This is temporary. After changing the approved photos,
  restart the server, because it reads the reference photos only at the start.
  The app can also hide messages in these photos, so SHAP can be less reliable for
  them.
- Later: the 10 training photos from Nour. Put exactly 10 photos in a folder that is
  not on GitHub, set `SHAP_REFERENCE_DIR` in `backend/.env`, and restart the server.
  A relative path starts at the project folder.

## What the backend uses from each module

| Module | Used by the backend | Status |
|---|---|---|
| Encryption, error correction, GAN connection | `integration/pipeline.py`: `create_key`, `send_secure_message`, `open_secure_message`, `message_limit_bytes`. `integration/gan_adapter.py`: `load_approved_covers` and its error types | Real |
| GAN | `ai_models/gan/inference.py`: `prepare_cover`, for the original photo | Real, v3 |
| Detector | `ai_models/detection/preprocessing.py`: `preprocess_image`. `ai_models/detection/classifier.py`: `load_discriminator`, `predict`, `CoverProbabilityModel`, `CHECKPOINT_PATH` | Real, uses the discriminator of GAN v3 |
| SHAP | `ai_models/detection/explain_shap.py`: `explain_image`, `TOLERANCE` | Real |

Please tell the backend owner before changing any of these.

## Cover photos

- They are in `assets/covers/`, with the list of approved photos in
  `approved.json`. They are not on GitHub: each computer needs its own copy.
- 26 photos are approved. On 27 December 2026, 13 photos were removed because they do not
  suit a legal app: 005, 006, 007, 008, 012, 014, 018, 022, 027, 031, 032, 033 and 037.
  Remove them on every computer.
- `COVERS_SINGLE_USE=true` in `backend/.env` uses each photo only once. When none
  are left, `prepare` gives 503. The default is `false`, for testing.
- A photo counts as used when an image is prepared with it. Regenerating frees the
  old photo, because it was never sent.

## The team must confirm

| Topic | Question |
|---|---|
| GAN | Is v3 the final model? |
| SHAP | Can Nour send the 10 training photos that SHAP should compare with? |
| Cover photos | They are from COCO val2017 (Creative Commons, from Flickr). Which photos need credit to the photographer in the website and the report? |

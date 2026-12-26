# LexSecure

AI-based secure communication for legal professionals. A confidential message is encrypted, then hidden inside an ordinary-looking image by a GAN. The receiver extracts it and decrypts it with a secret key that travels on a separate channel.

## How the security module works

```
SEND     message -> AES-256-GCM -> payload -> Reed-Solomon frame -> GAN -> stego PNG
RECEIVE  stego PNG -> GAN decoder -> Reed-Solomon repair -> payload -> AES-256-GCM -> message
```

| Layer | File | Job |
|---|---|---|
| Key management | `security/key_management.py` | Secure key generation, validation, text form, fingerprint, hidden input |
| Encryption / decryption | `security/encryption.py`, `security/decryption.py` | AES-256-GCM with a fresh 96-bit nonce per message; one generic error for any failure |
| Payload format | `security/payload.py` | 37-byte overhead: magic, version, length, nonce, ciphertext, tag |
| Error correction | `security/error_correction.py` | RS(255,207): repairs up to 24 wrong bytes per 255-byte block |
| GAN adapter | `integration/gan_adapter.py` | Only code that calls the GAN; verifies every image before returning it |
| Public API | `steganography/` | `send_message(text, key)` and `receive_and_decrypt(png, key)` |
| Pipeline | `integration/pipeline.py` | Entry point for the backend, with safe error codes |

## Setup

```bash
python3 -m venv env
source env/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

## Cover images

Real covers go in `assets/covers/` (not committed). Then screen them with Maya's model:

```bash
python -m examples.screen_covers
```

Only approved covers (worst block of 8 wrong bytes or fewer) are used. `assets/covers_demo/` holds a small demo set. Without `assets/covers/`, 17 tests are skipped.

Cover photos come from the COCO val2017 holdout set (Creative Commons, from Flickr). They were never used to train the GAN and are kept out of Git.

## Demo

```bash
python -m examples.demo          # receiver types the key (hidden)
python -m examples.demo --auto   # automatic
```

## Limits

- Maximum message: **6,587 UTF-8 bytes** per image (about 6,500 English characters or 3,200 Arabic).
- The stego image must stay **PNG**. JPEG or other lossy formats destroy the hidden data.
- Images are 256x256 RGB.

## Key handling

The key is never stored in the image, in files or in logs. Sender and receiver share it through a separate secure channel and can compare the key fingerprint by phone.

## Known limitations

- **Fixed cover set.** Someone who obtains the original covers could detect that an image was modified. Message confidentiality does not depend on this, because the payload is protected by AES-256-GCM. A production system would use private, larger or user-supplied cover sets.
- **Cover type matters.** The GAN works on ordinary photographs. Synthetic or unnatural images fail, so covers are screened and every embedding is verified before sending.
- **Translation step.** After successful decryption, the message is translated by a local open model that runs on the receiver's machine. The decrypted text is never sent to a third-party service. Translation runs only if AES-GCM authentication succeeded, so a wrong key or modified image never reaches the model. The decrypted text exists in memory on the receiver's device, so protecting that device matters too.
- Reed-Solomon failures are possible but rare (Maya's test: 0 failures in 150 images); the app retries with another cover.

## Team

- GAN, detection and training: Maya
- Encryption, payload, error correction, decoder integration: Areej
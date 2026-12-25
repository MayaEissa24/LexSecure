# LexSecure: Generator / Decoder Interface Contract

**Status:** v0.2, agreed with Maya. Reed-Solomon added; GAN signatures final.
Items marked **[MAYA]** are for Maya to confirm or change. Nothing here assumes
a specific GAN architecture.

## 1. Division of responsibility

| Owner | Component |
|---|---|
| Areej | AES-256-GCM, key handling, payload format, bit conversion, padding, (optional) error correction, decoder wrapper, decryption |
| Maya | Generator network, learned extraction (decoder) network, training, model weights |

The Generator only ever sees **bits**. It never sees the key, the plaintext or the ciphertext as meaningful data.

## 2. Data flow

```
plaintext --AES-GCM--> payload bytes --> bits --(pad to capacity)--> GENERATOR + cover image
    --> stego image (PNG) ==== sent to receiver ====> DECODER --> bits
    --> strip padding using header --> payload bytes --> AES-GCM decrypt (receiver's key)
```

The key travels by a separate channel and is never embedded in the image.

## 3. Image specification **[MAYA]**

| Property | Proposal |
|---|---|
| Color mode | RGB, 3 channels |
| Size | Fixed H x W (proposal: 256 x 256). Maya to state the exact size(s) |
| File format | **PNG only** (lossless). JPEG and other lossy formats destroy the hidden bits |
| Stored dtype | uint8, values 0-255 |
| Tensor form (model input) | float32, shape [1, 3, H, W], value range [-1, 1] **[MAYA: confirm normalization]** |

The Generator's output must be **quantized to uint8 before it is saved**, and the Decoder must work on the image *after* the PNG save and reload. If training used float outputs, extraction may fail on real files. This must be tested (section 9).

## 4. Payload representation

- Bits are a 1-D NumPy array, `dtype=uint8`, containing only 0 and 1.
- Bit order is **most significant bit first** within each byte.
- The payload starts with a fixed 9-byte header (magic `LXSP`, version, ciphertext length), so the receiver learns the true length from the header and **cuts off padding exactly**.
- Fixed overhead: **37 bytes (296 bits)** per message (header + 12-byte nonce + 16-byte tag).

## 5. Capacity **[MAYA]**

Maya states the model's capacity in bits:

    capacity_bits = D x H x W        (D = hidden bits per pixel; example)

| Example | capacity_bits | capacity_bytes | max message bytes (no error correction) |
|---|---|---|---|
| 256 x 256, D = 1 | 65,536 | 8,192 | 8,155 |
| 256 x 256, D = 2 | 131,072 | 16,384 | 16,347 |

    max_message_bytes = capacity_bits / 8 - 37

If error correction is added, usable capacity shrinks by the code rate. Areej validates the payload size against `capacity_bits` **before** calling the Generator and raises a clear capacity error if it is too large.

## 6. Proposed function signatures (not final until Maya confirms)

```python
# Generator side (Maya implements, Areej calls through integration/gan_adapter.py)
def generate_stego_image(cover_image, payload_bits) -> stego_image:
    """
    cover_image : PIL.Image, RGB, size (W, H)
    payload_bits: np.ndarray uint8 of 0/1, length EXACTLY capacity_bits (already padded)
    returns     : PIL.Image, RGB, same size as the cover, uint8
    """

# Decoder side (Maya implements the network; Areej wraps it in steganography/decoder.py)
def extract_bits(stego_image) -> payload_bits:
    """
    stego_image : PIL.Image, RGB, size (W, H), loaded from the PNG file
    returns     : np.ndarray uint8 of 0/1, length capacity_bits
                  (padding included; Areej strips it using the header)
    """

# Shared constants
def get_capacity_bits() -> int: ...
def get_image_size() -> tuple[int, int]: ...   # (W, H)
```

**[MAYA]** If the decoder needs the payload length as an input, tell me. The header-based design means it shouldn't be necessary.

Bit layout: bits are flattened to the model's message tensor in **row-major order** (e.g. `bits.reshape(D, H, W)`). **[MAYA]** confirm the tensor shape and order.

## 7. Reliability requirement

AES-GCM fails completely if even one bit is wrong.

- **[MAYA]** Report bit error rate on a held-out set of at least 100 cover images, **after PNG save and reload**.
- If BER > 0, Areej adds an error-correcting code and the usable capacity is reduced.
- If BER = 0 on all tests, no extra code is needed.

## 8. Runtime requirements **[MAYA]**

- Must run on CPU. GPU (CUDA or Apple MPS) optional.
- Models are loaded once, set to eval mode, and run under `torch.no_grad()`.
- Checkpoints are loaded from a path in configuration, never a hardcoded absolute path. State which file(s) hold generator and decoder weights.
- State the exact PyTorch version, so both environments match.
- Large weight files are not committed to Git. Agree on a shared location (or Git LFS).
- Inference must be deterministic for a given input, or Maya states where randomness is used.
- Nothing in the Generator or Decoder logs, prints or saves payload bits.

## 9. Compatibility test (both sides run it)

1. Random payload bits of the maximum allowed length.
2. Generate stego image, **save as PNG, reload**.
3. Extract bits.
4. Compare: bit-for-bit equal, or report the BER.

## 10. Temporary baseline (Areej)

Until the real GAN is ready, Areej provides a **MOCK** with the same signatures, using least-significant-bit embedding in PNG pixels. It exists only to test the encryption and decoding pipeline. It is **not** the final method and is clearly labeled as such in code.

## 11. Open questions for Maya

1. Image size(s) and normalization?
2. Capacity in bits, and the tensor shape of the message input?
3. Does the Decoder output exactly `capacity_bits` bits?
4. Measured BER after PNG round-trip?
5. Is the decoder a separate network, trained jointly with the Generator?
6. PyTorch version, checkpoint file names and sizes, CPU speed per image?
7. Is a fixed cover image used, or arbitrary covers?
## 12. Final agreement (v0.2)

- Image: 256x256 RGB, PNG only. Capacity 65,536 bits (8,192 bytes).
- Functions (ai_models/gan/inference.py): `prepare_cover(image)`, `generate_stego_image(cover, payload_bits)`, `extract_bits(stego_image)`, `get_capacity_bits()`, `get_image_size()`.
- The GAN has built-in bit interleaving. Do not add another.
- Measured bit errors are about 0.03%, so a Reed-Solomon layer is required: RS(255,207), 24 repairable bytes per block, 32 blocks, 6,624 payload bytes, 6,587 message bytes after 37 bytes of overhead.
- Frames are padded with random bytes. The receiver decodes block 0, reads the length from the payload header, and decodes only the blocks in use.
- Every image is verified (extract, repair, compare) before sending. Failed covers are replaced.
- Verified on real photos: worst block 2 to 4 wrong bytes (limit 24). Synthetic covers fail, so covers are screened.
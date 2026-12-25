"""
gan_smoke_test.py - Quick check that Maya's GAN loads and round-trips bits.

Uses synthetic covers, so the numbers are only indicative. The real
compatibility test will use real photos. Nothing is saved to disk.
"""

import io
import time

import numpy as np
from PIL import Image

from ai_models.gan.inference import (
    extract_bits,
    generate_stego_image,
    get_capacity_bits,
    get_image_size,
    get_model_info,
    prepare_cover,
)

BLOCK = 255            # bytes per Reed-Solomon block
N_BLOCKS = 32          # 32 x 255 = 8160 of the 8192 bytes


def make_test_cover(seed):
    """A smooth gradient plus mild noise, as a 256x256 RGB PIL image."""
    rng = np.random.default_rng(seed)
    h, w = 256, 256
    y, x = np.mgrid[0:h, 0:w]
    base = np.stack([x * 255 / w, y * 255 / h, (x + y) * 255 / (w + h)], axis=-1)
    pixels = np.clip(base + rng.normal(0, 12, size=(h, w, 3)), 0, 255).astype(np.uint8)
    return prepare_cover(Image.fromarray(pixels))


def main():
    print("model info    :", get_model_info())
    print("image size    :", get_image_size())
    capacity = get_capacity_bits()
    print("capacity bits :", capacity, "=", capacity // 8, "bytes")

    for seed in range(5):
        rng = np.random.default_rng(1000 + seed)
        bits = rng.integers(0, 2, size=capacity, dtype=np.uint8)
        cover = make_test_cover(seed)

        t0 = time.time()
        stego = generate_stego_image(cover, bits)
        t_embed = time.time() - t0

        # Real PNG save and reload, like the real application.
        buffer = io.BytesIO()
        stego.save(buffer, format="PNG")
        reloaded = Image.open(io.BytesIO(buffer.getvalue())).convert("RGB")

        t0 = time.time()
        got = extract_bits(reloaded)
        t_extract = time.time() - t0

        wrong_bits = int((got != bits).sum())
        wrong_bytes = (got.reshape(-1, 8) != bits.reshape(-1, 8)).any(axis=1)
        per_block = wrong_bytes[: BLOCK * N_BLOCKS].reshape(N_BLOCKS, BLOCK).sum(axis=1)

        mse = np.mean((np.asarray(cover, float) - np.asarray(reloaded, float)) ** 2)
        psnr = 99.0 if mse == 0 else 10 * np.log10(255**2 / mse)

        print(
            f"cover {seed}: wrong bits={wrong_bits:4d}  "
            f"worst block={int(per_block.max()):2d} wrong bytes  "
            f"PSNR={psnr:.1f} dB  embed={t_embed:.2f}s  extract={t_extract:.2f}s"
        )


if __name__ == "__main__":
    main()
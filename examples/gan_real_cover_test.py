"""
gan_real_cover_test.py - Test Maya's GAN on REAL photos.

Usage (from the repo root):
    python -m examples.gan_real_cover_test PATH [PATH ...]

Each PATH is an image file (jpg/png) or a folder of images.
Nothing is written to disk. Random bits are embedded, the stego image goes
through a real PNG save/reload, and wrong bits/bytes are counted per
255-byte block, the same way Maya's evaluate.py counts them.
"""

import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from ai_models.gan.inference import extract_bits, generate_stego_image, get_capacity_bits, prepare_cover

BLOCK = 255
EXTENSIONS = {".jpg", ".jpeg", ".png"}


def collect(paths):
    files = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in EXTENSIONS)
        elif p.suffix.lower() in EXTENSIONS:
            files.append(p)
    return files


def main(paths):
    files = collect(paths)
    if not files:
        print("No jpg/png images found in:", paths)
        return

    capacity = get_capacity_bits()
    rng = np.random.default_rng(2024)
    worst_overall = []

    for f in files[:30]:
        try:
            cover = prepare_cover(Image.open(f))
        except Exception as exc:  # unreadable image
            print(f"{f.name}: skipped ({type(exc).__name__})")
            continue

        bits = rng.integers(0, 2, size=capacity, dtype=np.uint8)
        stego = generate_stego_image(cover, bits)

        buf = io.BytesIO()
        stego.save(buf, format="PNG")
        got = extract_bits(Image.open(io.BytesIO(buf.getvalue())).convert("RGB"))

        wrong_bits = int((got != bits).sum())
        wrong_bytes = (got != bits).reshape(-1, 8).any(axis=1)
        blocks = [int(wrong_bytes[s:s + BLOCK].sum()) for s in range(0, len(wrong_bytes), BLOCK)]
        mse = np.mean((np.asarray(cover, float) - np.asarray(stego, float)) ** 2)
        psnr = 99.0 if mse == 0 else 10 * np.log10(255**2 / mse)
        worst_overall.append(max(blocks))
        print(f"{f.name[:28]:28s} wrong bits={wrong_bits:5d}  worst block={max(blocks):3d}  PSNR={psnr:.1f} dB")

    if worst_overall:
        print(f"\nimages tested: {len(worst_overall)}   median worst-block: {int(np.median(worst_overall))}"
              f"   max: {max(worst_overall)}   (correctable limit with RS(255,207): 24)")


if __name__ == "__main__":
    main(sys.argv[1:])
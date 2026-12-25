"""
screen_covers.py - Test every cover in assets/covers with Maya's GAN.

For each photo: embed random bits 3 times, save/reload as PNG, extract, and
find the worst 255-byte block (most wrong bytes). Covers whose worst block is
at most MAX_WORST_BLOCK are approved; the rest are rejected. The result is
written to assets/covers/approved.json.

Run from the repo root:
    python -m examples.screen_covers
"""

import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from ai_models.gan.inference import (
    extract_bits,
    generate_stego_image,
    get_capacity_bits,
    prepare_cover,
)

COVER_DIR = Path("assets/covers")
EXTENSIONS = {".jpg", ".jpeg", ".png"}
BLOCK = 255
N_BLOCKS = 32            # the blocks we actually use (32 x 255 = 8160 bytes)
MAX_WORST_BLOCK = 8      # a third of the repair limit (24): a safe margin
TRIALS = 3


def worst_block(cover, seed):
    rng = np.random.default_rng(seed)
    bits = rng.integers(0, 2, size=get_capacity_bits(), dtype=np.uint8)
    stego = generate_stego_image(cover, bits)

    buffer = io.BytesIO()
    stego.save(buffer, format="PNG")
    got = extract_bits(Image.open(io.BytesIO(buffer.getvalue())).convert("RGB"))

    wrong = (got != bits).reshape(-1, 8).any(axis=1)
    return max(int(wrong[s:s + BLOCK].sum()) for s in range(0, N_BLOCKS * BLOCK, BLOCK))


def main():
    files = sorted(f for f in COVER_DIR.iterdir() if f.suffix.lower() in EXTENSIONS)
    if not files:
        print(f"No images found in {COVER_DIR}")
        return

    results = {}
    for f in files:
        try:
            cover = prepare_cover(Image.open(f))
            worst = max(worst_block(cover, seed) for seed in range(TRIALS))
        except Exception as exc:
            print(f"{f.name:30s} REJECTED (unreadable: {type(exc).__name__})")
            continue
        status = "approved" if worst <= MAX_WORST_BLOCK else "REJECTED"
        results[f.name] = worst
        print(f"{f.name:30s} worst block = {worst:3d}   {status}")

    approved = sorted(n for n, w in results.items() if w <= MAX_WORST_BLOCK)
    (COVER_DIR / "approved.json").write_text(
        json.dumps({"max_worst_block": MAX_WORST_BLOCK, "approved": approved}, indent=2)
    )
    print(f"\n{len(approved)} of {len(files)} covers approved -> {COVER_DIR / 'approved.json'}")


if __name__ == "__main__":
    main()
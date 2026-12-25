import argparse
import io
import time
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from skimage.metrics import peak_signal_noise_ratio, structural_similarity

from ai_models.gan.dataset import DATA_DIR
from ai_models.gan.evaluate import RESULTS_DIR, RS_TABLE, error_stats
from ai_models.gan.inference import (
    extract_bits,
    generate_stego_image,
    get_capacity_bits,
    get_model_info,
    prepare_cover,
)


def evaluate(args):
    rng = np.random.default_rng(args.seed)
    data_dir = Path(DATA_DIR)
    names = (data_dir / f"{args.split}.txt").read_text(encoding="utf-8").split()
    if args.limit:
        names = names[:args.limit]

    capacity = get_capacity_bits()
    print("Model:", get_model_info())
    print(f"Split: {args.split} | {len(names)} images x {args.payloads} payloads")

    with Image.open(data_dir / "cover_images" / names[0]) as raw:
        probe_cover = prepare_cover(raw)
    probe_bits = rng.integers(0, 2, capacity).astype(np.uint8)
    first = generate_stego_image(probe_cover, probe_bits)
    second = generate_stego_image(probe_cover, probe_bits)
    deterministic = np.array_equal(np.array(first), np.array(second)) and np.array_equal(
        extract_bits(first), extract_bits(second)
    )

    rows = []
    generate_times = []
    extract_times = []

    for index, name in enumerate(names):
        with Image.open(data_dir / "cover_images" / name) as raw:
            cover = prepare_cover(raw)
        cover_array = np.array(cover)

        for number in range(args.payloads):
            bits = rng.integers(0, 2, capacity).astype(np.uint8)

            start = time.perf_counter()
            stego, self_errors = generate_stego_image(cover, bits, return_bit_errors=True)
            generate_times.append(time.perf_counter() - start)

            buffer = io.BytesIO()
            stego.save(buffer, format="PNG")
            buffer.seek(0)
            with Image.open(buffer) as reloaded:
                loaded = reloaded.convert("RGB")
            stego_array = np.array(stego)
            if not np.array_equal(np.array(loaded), stego_array):
                raise RuntimeError("The PNG round trip changed pixel values!")

            start = time.perf_counter()
            received = extract_bits(loaded)
            extract_times.append(time.perf_counter() - start)

            bit_errors, byte_errors, blocks = error_stats(bits, received)
            rows.append(
                {
                    "image": name,
                    "payload": number,
                    "bit_errors": bit_errors,
                    "byte_errors": byte_errors,
                    "worst_block": max(blocks),
                    "self_check_agrees": self_errors == bit_errors,
                    "psnr": float(peak_signal_noise_ratio(cover_array, stego_array, data_range=255)),
                    "ssim": float(
                        structural_similarity(
                            cover_array, stego_array, channel_axis=2, data_range=255
                        )
                    ),
                }
            )

        if (index + 1) % 10 == 0 or index + 1 == len(names):
            print(f"  done {index + 1}/{len(names)}")

    table = pd.DataFrame(rows)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = RESULTS_DIR / f"eval_{args.split}_inference.csv"
    table.to_csv(csv_path, index=False)

    total = len(table)
    print(f"\n=== {args.split.upper()} through inference.py ({total} embeddings) ===")
    print(f"Deterministic (same input, same output): {deterministic}")
    print(f"Self-check matches the real PNG round trip: {int(table.self_check_agrees.sum())} of {total}")
    print(f"PSNR: mean {table.psnr.mean():.2f} | min {table.psnr.min():.2f} dB")
    print(f"SSIM: mean {table.ssim.mean():.4f} | min {table.ssim.min():.4f}")
    print(f"Wrong bits: mean {table.bit_errors.mean():.1f} | median {int(table.bit_errors.median())} | max {table.bit_errors.max()}")
    print(f"BER: mean {100 * table.bit_errors.mean() / capacity:.4f}%")
    print(f"Embeddings with at least 1 wrong bit: {int((table.bit_errors > 0).sum())} of {total}")
    print(f"Worst 255-byte block: mean {table.worst_block.mean():.1f} | max {table.worst_block.max()}")
    print("\nReed-Solomon planning (255-byte blocks): fixable bytes per block -> failing embeddings")
    for t in RS_TABLE:
        failing = int((table.worst_block > t).sum())
        print(f"  {t:>3}: {failing} of {total} ({100 * failing / total:.1f}%)")
    print(
        f"\nSpeed on this CPU: generate with self-check {np.mean(generate_times):.2f} s"
        f" | extract {np.mean(extract_times):.2f} s per image"
    )
    print("Per-embedding results:", csv_path)


def parse_args():
    parser = argparse.ArgumentParser(description="Evaluate the shipped GAN code (inference.py)")
    parser.add_argument("--split", choices=["train", "val", "test", "holdout"], default="holdout")
    parser.add_argument("--payloads", type=int, default=3)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--seed", type=int, default=0)
    return parser.parse_args()


if __name__ == "__main__":
    evaluate(parse_args())
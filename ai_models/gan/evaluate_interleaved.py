import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from ai_models.gan.dataset import IMAGE_SIZE, CoverImageDataset
from ai_models.gan.evaluate import (
    RESULTS_DIR,
    RS_TABLE,
    array_to_tensor,
    error_stats,
    load_models,
    png_round_trip,
    tensor_to_array,
    to_uint8,
)

CHECKPOINT = Path("ai_models/gan/checkpoints/v3/best.pt")
PERMUTATION_SEED = 1234
HARD_IMAGE = "000000058705.jpg"


def run_one(generator, decoder, cover, grid_bits, depth, height, width):
    payload = torch.from_numpy(grid_bits.astype(np.float32)).reshape(1, depth, height, width)
    stego_array = tensor_to_array(to_uint8(generator(cover, payload)))
    loaded = png_round_trip(stego_array)
    logits = decoder(array_to_tensor(loaded))
    return (logits > 0).flatten().numpy().astype(np.uint8)


def evaluate(args):
    torch.manual_seed(args.seed)
    rng = np.random.default_rng(args.seed)
    generator, decoder, config, epoch = load_models(args.checkpoint)
    depth = config["data_depth"]

    total_bits = depth * IMAGE_SIZE * IMAGE_SIZE
    permutation = np.random.default_rng(PERMUTATION_SEED).permutation(total_bits)

    dataset = CoverImageDataset(args.split)
    count = min(args.limit, len(dataset)) if args.limit else len(dataset)
    print(f"Run epoch {epoch} | {count} images x {args.payloads} payloads x 2 orders ...")

    rows = []
    with torch.no_grad():
        for index in range(count):
            cover = dataset[index].unsqueeze(0)
            height, width = cover.shape[2], cover.shape[3]

            for number in range(args.payloads):
                user_bits = rng.integers(0, 2, total_bits).astype(np.uint8)

                plain = run_one(generator, decoder, cover, user_bits, depth, height, width)

                grid = user_bits[permutation]
                received_grid = run_one(generator, decoder, cover, grid, depth, height, width)
                restored = np.empty(total_bits, dtype=np.uint8)
                restored[permutation] = received_grid

                for mode, received in (("plain", plain), ("interleaved", restored)):
                    bit_errors, byte_errors, blocks = error_stats(user_bits, received)
                    rows.append(
                        {
                            "image": dataset.names[index],
                            "payload": number,
                            "mode": mode,
                            "bit_errors": bit_errors,
                            "byte_errors": byte_errors,
                            "worst_block": max(blocks),
                        }
                    )

            if (index + 1) % 10 == 0 or index + 1 == count:
                print(f"  done {index + 1}/{count}")

    table = pd.DataFrame(rows)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = RESULTS_DIR / f"eval_{args.split}_interleave.csv"
    table.to_csv(csv_path, index=False)

    for mode in ("plain", "interleaved"):
        part = table[table["mode"] == mode]
        print(f"\n=== {mode.upper()} ({len(part)} embeddings) ===")
        print(f"  Wrong bits: mean {part.bit_errors.mean():.1f} | max {part.bit_errors.max()}")
        print(f"  Worst block (wrong bytes): mean {part.worst_block.mean():.1f} | max {part.worst_block.max()}")
        hard = part[part["image"] == HARD_IMAGE]
        if len(hard):
            print(f"  Hard image {HARD_IMAGE}: worst block {hard.worst_block.tolist()}")
        print("  fixable bytes per block -> failing embeddings")
        for t in RS_TABLE:
            failing = int((part.worst_block > t).sum())
            print(f"    {t:>3}: {failing} of {len(part)} ({100 * failing / len(part):.1f}%)")

    print("\nPer-embedding results:", csv_path)


def parse_args():
    parser = argparse.ArgumentParser(description="Compare plain and interleaved bit order")
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    parser.add_argument("--split", choices=["train", "val", "test"], default="test")
    parser.add_argument("--payloads", type=int, default=3)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--seed", type=int, default=0)
    return parser.parse_args()


if __name__ == "__main__":
    evaluate(parse_args())
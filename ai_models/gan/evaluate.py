import argparse
import csv
import io
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from skimage.metrics import peak_signal_noise_ratio, structural_similarity
from torchvision.utils import save_image

from ai_models.gan.dataset import DATA_DIR, CoverImageDataset
from ai_models.gan.decoder import Decoder
from ai_models.gan.generator import Generator

CHECKPOINT = Path("ai_models/gan/checkpoints/best.pt")
RESULTS_DIR = Path("ai_models/gan/results")
BLOCK_BYTES = 255
RS_CAPABILITY = 16
RS_TABLE = (8, 16, 24, 32, 40, 48, 64)
OVERHEAD_BYTES = 37
DIFF_GAIN = 30
PREVIEW_COUNT = 4


def default_tag(checkpoint):
    parent = Path(checkpoint).parent.name
    return "v1" if parent == "checkpoints" else parent


def load_models(checkpoint_path):
    state = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    config = state["config"]
    generator = Generator(config["data_depth"], config["hidden_size"])
    decoder = Decoder(
        config["data_depth"],
        config.get("decoder_hidden", config["hidden_size"]),
        config.get("decoder_blocks", 3),
    )
    generator.load_state_dict(state["generator"])
    decoder.load_state_dict(state["decoder"])
    generator.eval()
    decoder.eval()
    return generator, decoder, config, state["epoch"]


def to_uint8(images):
    levels = torch.round((images + 1) * 127.5).clamp(0, 255)
    return levels.to(torch.uint8)


def tensor_to_array(tensor):
    return np.ascontiguousarray(tensor[0].permute(1, 2, 0).numpy())


def array_to_tensor(array):
    tensor = torch.from_numpy(array).permute(2, 0, 1).float()
    return (tensor / 127.5 - 1).unsqueeze(0)


def png_round_trip(array, save_path=None):
    buffer = io.BytesIO()
    Image.fromarray(array).save(buffer, format="PNG")
    if save_path is not None:
        save_path.write_bytes(buffer.getvalue())
    buffer.seek(0)
    with Image.open(buffer) as image:
        return np.array(image.convert("RGB"))


def error_stats(sent_bits, received_bits):
    wrong_bits = sent_bits != received_bits
    bit_errors = int(wrong_bits.sum())
    wrong_bytes = wrong_bits.reshape(-1, 8).any(axis=1)
    byte_errors = int(wrong_bytes.sum())
    blocks = [
        int(wrong_bytes[start:start + BLOCK_BYTES].sum())
        for start in range(0, len(wrong_bytes), BLOCK_BYTES)
    ]
    return bit_errors, byte_errors, blocks


def preview_row(cover_array, stego_array):
    cover = torch.from_numpy(cover_array).permute(2, 0, 1).float() / 255
    stego = torch.from_numpy(stego_array).permute(2, 0, 1).float() / 255
    difference = ((cover - stego).abs() * DIFF_GAIN).clamp(0, 1)
    return [cover, stego, difference]


def print_rs_table(rows, bits):
    total = len(rows)
    print("\nREED-SOLOMON PLANNING (255-byte blocks, share of embeddings that would fail)")
    print("  fixable bytes/block | parity | usable message bytes | failing embeddings")
    for t in RS_TABLE:
        failing = sum(row["worst_block"] > t for row in rows)
        parity = 100 * 2 * t / BLOCK_BYTES
        usable = int(bits / 8 * (BLOCK_BYTES - 2 * t) / BLOCK_BYTES) - OVERHEAD_BYTES
        print(
            f"  {t:>19} | {parity:5.1f}% | {usable:>20} |"
            f" {failing} of {total} ({100 * failing / total:.1f}%)"
        )


def print_summary(rows, block_errors, effects, args, epoch, bits, tag):
    psnr = np.array([row["psnr"] for row in rows])
    ssim = np.array([row["ssim"] for row in rows])
    change = np.array([row["mean_abs_change"] for row in rows])
    max_change = max(row["max_abs_change"] for row in rows)
    bit_errors = np.array([row["bit_errors"] for row in rows])
    byte_errors = np.array([row["byte_errors"] for row in rows])
    blocks = np.array(block_errors)
    total = len(rows)

    over_limit = int((blocks > RS_CAPABILITY).sum())
    embeddings_over = sum(row["worst_block"] > RS_CAPABILITY for row in rows)
    ber = bit_errors / bits

    print(f"\nRun: {tag} | checkpoint epoch {epoch} | split: {args.split}")
    print(f"Embeddings: {total} ({total // args.payloads} images x {args.payloads} payloads)")
    print(f"Bits per embedding: {bits} ({bits // 8} bytes)")

    print("\nIMAGE QUALITY (cover vs stego, after real PNG save and reload)")
    print(f"  PSNR: mean {psnr.mean():.2f} | min {psnr.min():.2f} | max {psnr.max():.2f} dB")
    print(f"  SSIM: mean {ssim.mean():.4f} | min {ssim.min():.4f}")
    print(f"  Mean change per pixel value: {change.mean():.2f} levels (of 255)")
    print(f"  Largest single change: {max_change} levels")

    print("\nPAYLOAD RECOVERY (after real PNG save and reload)")
    print(f"  Bit accuracy: mean {(1 - ber).mean():.5f}")
    print(f"  BER: mean {ber.mean():.5f} | worst {ber.max():.5f}")
    print(f"  Embeddings with at least 1 wrong bit: {int((bit_errors > 0).sum())} of {total}")
    print(
        f"  Wrong bits per embedding: min {bit_errors.min()}"
        f" | median {int(np.median(bit_errors))} | max {bit_errors.max()}"
    )
    print(f"  Wrong bytes per embedding: mean {byte_errors.mean():.1f}")

    print(f"\nERROR CORRECTION PLANNING ({BLOCK_BYTES}-byte blocks)")
    print(f"  Wrong bytes per block: mean {blocks.mean():.2f} | worst block {blocks.max()}")
    print(
        f"  Blocks with more than {RS_CAPABILITY} wrong bytes:"
        f" {over_limit} of {len(blocks)} ({100 * over_limit / len(blocks):.2f}%)"
    )
    print(f"  Embeddings with at least one such block: {embeddings_over} of {total}")

    print_rs_table(rows, bits)

    if effects:
        print("\nPAYLOAD EFFECT (same cover, two different payloads)")
        print(f"  Mean difference between the two stego images: {np.mean(effects):.2f} levels")


def evaluate(args):
    torch.manual_seed(args.seed)
    generator, decoder, config, epoch = load_models(args.checkpoint)
    depth = config["data_depth"]
    tag = args.tag or default_tag(args.checkpoint)

    stego_dir = Path(DATA_DIR) / f"eval_stego_{tag}"
    preview_path = Path(DATA_DIR) / f"eval_preview_{tag}.png"
    csv_path = RESULTS_DIR / f"eval_{args.split}_{tag}.csv"

    dataset = CoverImageDataset(args.split)
    count = min(args.limit, len(dataset)) if args.limit else len(dataset)

    stego_dir.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    rows = []
    block_errors = []
    effects = []
    preview = []
    bits = 0

    print(f"Evaluating '{tag}' on {count} images x {args.payloads} payloads ...")

    with torch.no_grad():
        for index in range(count):
            cover = dataset[index].unsqueeze(0)
            cover_array = tensor_to_array(to_uint8(cover))
            height, width = cover.shape[2], cover.shape[3]
            first_stego = None

            for number in range(args.payloads):
                payload = torch.randint(0, 2, (1, depth, height, width)).float()
                stego_array = tensor_to_array(to_uint8(generator(cover, payload)))

                save_path = None
                if number == 0:
                    save_path = stego_dir / (Path(dataset.names[index]).stem + ".png")
                loaded = png_round_trip(stego_array, save_path)
                if not np.array_equal(loaded, stego_array):
                    raise RuntimeError("The PNG round trip changed pixel values!")

                logits = decoder(array_to_tensor(loaded))
                sent = payload.flatten().numpy().astype(np.uint8)
                received = (logits > 0).flatten().numpy().astype(np.uint8)
                bits = sent.size

                bit_errors, byte_errors, blocks = error_stats(sent, received)
                block_errors.extend(blocks)

                difference = np.abs(cover_array.astype(int) - loaded.astype(int))
                rows.append(
                    {
                        "image": dataset.names[index],
                        "payload": number,
                        "bit_errors": bit_errors,
                        "byte_errors": byte_errors,
                        "worst_block": max(blocks),
                        "ber": round(bit_errors / bits, 6),
                        "psnr": round(
                            float(peak_signal_noise_ratio(cover_array, loaded, data_range=255)), 3
                        ),
                        "ssim": round(
                            float(
                                structural_similarity(
                                    cover_array, loaded, channel_axis=2, data_range=255
                                )
                            ),
                            5,
                        ),
                        "mean_abs_change": round(float(difference.mean()), 3),
                        "max_abs_change": int(difference.max()),
                    }
                )

                if number == 0:
                    first_stego = loaded.astype(int)
                    if index < PREVIEW_COUNT:
                        preview.extend(preview_row(cover_array, loaded))
                elif number == 1:
                    effects.append(np.abs(first_stego - loaded.astype(int)).mean())

            if (index + 1) % 10 == 0 or index + 1 == count:
                print(f"  done {index + 1}/{count}")

    with open(csv_path, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    if preview:
        save_image(torch.stack(preview), preview_path, nrow=3)

    print_summary(rows, block_errors, effects, args, epoch, bits, tag)
    print("\nPer-embedding results:", csv_path)
    print("Stego PNG files:", stego_dir)
    print("Preview (cover | stego | difference x30):", preview_path)


def parse_args():
    parser = argparse.ArgumentParser(description="Evaluate the LexSecure steganography GAN")
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    parser.add_argument("--tag", default="", help="name for the output files (default: from the checkpoint folder)")
    parser.add_argument("--split", choices=["train", "val", "test"], default="test")
    parser.add_argument("--payloads", type=int, default=3, help="random payloads per image")
    parser.add_argument("--limit", type=int, default=0, help="only the first N images (0 = all)")
    parser.add_argument("--seed", type=int, default=0)
    return parser.parse_args()


if __name__ == "__main__":
    evaluate(parse_args())
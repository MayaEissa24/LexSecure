import argparse
from pathlib import Path

import torch

CHECKPOINT = Path("ai_models/gan/checkpoints/v3/best.pt")
OUTPUT = Path("ai_models/gan/export/lexsecure_gan.pt")
IMAGE_SIZE = 256


def main():
    parser = argparse.ArgumentParser(description="Export the trained Generator and Decoder")
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--version", default="v3")
    args = parser.parse_args()

    state = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    package = {
        "generator": state["generator"],
        "decoder": state["decoder"],
        "config": state["config"],
        "image_size": IMAGE_SIZE,
        "version": args.version,
        "source_epoch": state["epoch"],
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    torch.save(package, args.output)

    size_kb = args.output.stat().st_size / 1024
    print(f"Exported {args.version} (epoch {state['epoch']}) to {args.output}")
    print(f"File size: {size_kb:.0f} KB")
    print("Config:", state["config"])


if __name__ == "__main__":
    main()
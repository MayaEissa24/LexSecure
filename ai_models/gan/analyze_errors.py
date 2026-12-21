from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

RESULTS = Path("ai_models/gan/results/eval_test_v3.csv")
STEGO_DIR = Path("datasets/gan/COCO/eval_stego_v3")
HARD_IMAGE = "000000058705.jpg"
COLUMNS = ["bright_frac", "dark_frac", "texture"]


def image_features(path):
    pixels = np.array(Image.open(path).convert("RGB")).astype(float)
    bright = (pixels >= 250).mean()
    dark = (pixels <= 5).mean()
    gray = pixels.mean(axis=2)
    texture = (
        np.abs(np.diff(gray, axis=0)).mean() + np.abs(np.diff(gray, axis=1)).mean()
    ) / 2
    return bright, dark, texture


def main():
    table = pd.read_csv(RESULTS).groupby("image").agg(
        bit_errors=("bit_errors", "mean"),
        worst_block=("worst_block", "max"),
    )

    features = [
        image_features(STEGO_DIR / (Path(name).stem + ".png"))
        for name in table.index
    ]
    table = table.join(pd.DataFrame(features, index=table.index, columns=COLUMNS))

    print("The 8 images with the worst block:")
    print(table.sort_values("worst_block", ascending=False).head(8).round(3))

    print("\nAverage over all images:")
    print(table[COLUMNS].mean().round(3))

    print("\nSpearman correlation with the number of wrong bits (-1 to 1):")
    for column in COLUMNS:
        value = table[column].corr(table["bit_errors"], method="spearman")
        print(f"  {column}: {value:.2f}")

    if HARD_IMAGE in table.index:
        print(f"\nRank of {HARD_IMAGE} among {len(table)} images (1 = highest):")
        for column in COLUMNS:
            rank = int((table[column] > table.loc[HARD_IMAGE, column]).sum()) + 1
            print(f"  {column}: rank {rank}")


if __name__ == "__main__":
    main()
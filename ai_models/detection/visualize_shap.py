"""
Stage 2: draw the SHAP values saved by explain_shap.py.

Run from the project root, after stage 1 has passed:
    python -m ai_models.detection.visualize_shap

Red  = positive SHAP value = pushes towards Cover
Blue = negative SHAP value = pushes towards Stego
"""

import csv

import matplotlib

matplotlib.use("Agg")  # save to files, no window needed

import matplotlib.pyplot as plt
import numpy as np
import shap
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import MaxNLocator

from ai_models.detection.explain_shap import (
    SHAP_DIR,
    SUMMARY_PATH,
    VALUES_PATH,
)


REGION_SIZE = 32
DIVERGING = LinearSegmentedColormap.from_list(
    "stego_cover", ["#2a78d6", "#efefef", "#e34948"]
)


def load_results():
    if not VALUES_PATH.exists() or not SUMMARY_PATH.exists():
        raise FileNotFoundError("Run explain_shap.py first.")

    with np.load(VALUES_PATH) as data:
        values = data["shap_values"]
        pixels = data["pixels"]
    with open(SUMMARY_PATH, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    if not len(values) == len(pixels) == len(rows):
        raise ValueError("SHAP files do not match. Run explain_shap.py again.")
    return values, pixels, rows


def region_totals(values):
    """Add SHAP values over colour channels and square regions."""
    per_pixel = values.sum(axis=0, dtype=np.float64)
    height, width = per_pixel.shape
    blocks = per_pixel.reshape(
        height // REGION_SIZE, REGION_SIZE, width // REGION_SIZE, REGION_SIZE
    )
    return blocks.sum(axis=(1, 3))


def save_pixel_plot(values, pixels, rows, path):
    """SHAP's own image plot: one coloured dot per pixel."""
    shap.image_plot(
        values.transpose(0, 2, 3, 1),
        pixels.transpose(0, 2, 3, 1),
        labels=["SHAP values for P(Cover)"],
        true_labels=[
            f"True {row['true_class']}, predicted {row['predicted_class']}"
            for row in rows
        ],
        width=10,
        show=False,
    )
    # Tidy the colour bar: fewer numbers, and closer to the images.
    figure = plt.gcf()
    *image_axes, bar_axis = figure.axes
    bar_axis.xaxis.set_major_locator(MaxNLocator(5))
    bar_axis.set_xlabel(
        "SHAP value per pixel (blue: towards Stego | red: towards Cover)"
    )
    lowest = min(axis.get_position().y0 for axis in image_axes)
    box = bar_axis.get_position()
    bar_axis.set_position([box.x0, lowest - 0.03, box.width, 0.01])

    figure.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close("all")


def save_region_plot(values, pixels, rows, path):
    """Image next to the total SHAP value of each region."""
    totals = [region_totals(value) for value in values]
    limit = max(np.abs(total).max() for total in totals)

    figure, axes = plt.subplots(
        len(rows), 2, figsize=(7.5, 3.3 * len(rows)),
        layout="constrained", squeeze=False,
    )
    heatmap = None
    for (left, right), total, image, row in zip(axes, totals, pixels, rows):
        height, width = image.shape[1:]
        left.imshow(image.transpose(1, 2, 0))
        left.set_title(
            f"True {row['true_class']}, predicted {row['predicted_class']}",
            fontsize=10,
        )
        # The same colour limits for every image make them comparable.
        heatmap = right.imshow(
            total, cmap=DIVERGING, vmin=-limit, vmax=limit,
            extent=(0, width, height, 0),
        )
        right.set_title(
            f"P(Cover) = {float(row['base_value']):.3f} base "
            f"{float(row['shap_total']):+.3f} SHAP "
            f"= {float(row['cover_probability']):.3f}",
            fontsize=10,
        )
        left.set_axis_off()
        right.set_xticks([])
        right.set_yticks([])

    bar = figure.colorbar(
        heatmap, ax=axes, location="bottom", shrink=0.7,
        fraction=0.01, pad=0.01, aspect=40,
    )
    bar.set_label(
        f"Total SHAP value per {REGION_SIZE}x{REGION_SIZE} region\n"
        "blue: towards Stego   |   red: towards Cover"
    )
    figure.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def main():
    values, pixels, rows = load_results()

    pixel_path = SHAP_DIR / "shap_pixels.png"
    region_path = SHAP_DIR / "shap_regions.png"

    save_pixel_plot(values, pixels, rows, pixel_path)
    save_region_plot(values, pixels, rows, region_path)

    print("Pixel plot: ", pixel_path)
    print("Region plot:", region_path)


if __name__ == "__main__":
    main()

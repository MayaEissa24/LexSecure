"""
Stage 1: calculate and check SHAP values for the v3 Discriminator.

Run from the project root:
    python -m ai_models.detection.explain_shap

The explained output is the probability of Cover (Cover = 1, Stego = 0):
    positive SHAP value -> pushes the prediction towards Cover
    negative SHAP value -> pushes the prediction towards Stego

SHAP explains what the model did. It does not prove the model is right.
"""

import argparse
import csv
import random
from pathlib import Path

import numpy as np
import shap
import torch

from ai_models.detection.classifier import (
    CHECKPOINT_PATH,
    CLASS_NAMES,
    COVER_LABEL,
    STEGO_LABEL,
    CoverProbabilityModel,
    load_discriminator,
)
from ai_models.detection.evaluate import (
    COVER_DIR,
    RESULTS_DIR,
    file_sha256,
    find_pairs,
    read_split,
)
from ai_models.detection.preprocessing import preprocess_image


SHAP_DIR = RESULTS_DIR / "shap"
VALUES_PATH = SHAP_DIR / "shap_values.npz"
SUMMARY_PATH = SHAP_DIR / "shap_summary.csv"

# Largest accepted gap between the SHAP total and the real model output
# (the same limit SHAP uses in its own additivity check).
TOLERANCE = 0.01


def load_batch(paths, device):
    """Load only the listed images, using the evaluation preprocessing."""
    return torch.cat([preprocess_image(path) for path in paths]).to(device)


def choose_images(background_count, pair_count, seed):
    """Background from train, explained images from test: no overlap."""
    rng = random.Random(seed)

    background_paths = [
        COVER_DIR / name
        for name in rng.sample(sorted(read_split("train")), background_count)
    ]

    explained = []
    for cover_path, stego_path in rng.sample(find_pairs(), pair_count):
        explained.append((cover_path, COVER_LABEL))
        explained.append((stego_path, STEGO_LABEL))

    return background_paths, explained


def explain_image(explainer, image):
    """Return SHAP values with shape (3, height, width)."""
    values = np.asarray(explainer.shap_values(image, check_additivity=True))

    # SHAP 0.51 returns (images, channels, height, width, outputs).
    expected = tuple(image.shape) + (1,)
    if values.shape != expected:
        raise RuntimeError(
            f"Unexpected SHAP shape {values.shape}, expected {expected}. "
            f"Installed SHAP version: {shap.__version__}"
        )
    if not np.isfinite(values).all():
        raise RuntimeError("SHAP returned NaN or infinite values.")
    if not values.any():
        raise RuntimeError("SHAP returned only zeros.")

    return values[0, ..., 0]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Calculate SHAP values for the Cover / Stego detector"
    )
    parser.add_argument("--background", type=int, default=10,
                        help="number of train covers used as the reference")
    parser.add_argument("--pairs", type=int, default=3,
                        help="number of test cover/stego pairs to explain")
    parser.add_argument("--seed", type=int, default=0)
    return parser.parse_args()


def main():
    args = parse_args()
    background_paths, explained = choose_images(
        args.background, args.pairs, args.seed
    )

    checkpoint_hash = file_sha256(CHECKPOINT_PATH)
    discriminator, device = load_discriminator()

    model = CoverProbabilityModel(discriminator).to(device)
    model.eval()

    background = load_batch(background_paths, device)
    with torch.no_grad():
        base_value = model(background).mean().item()

    print(f"\nSHAP version: {shap.__version__}")
    print(f"Background: {len(background_paths)} train covers")
    print(f"Base value (average Cover probability): {base_value:.4f}\n")

    explainer = shap.DeepExplainer(model, background)

    all_values = []
    all_pixels = []
    rows = []

    for path, label in explained:
        image = load_batch([path], device)
        with torch.no_grad():
            probability = model(image).item()

        values = explain_image(explainer, image)

        # Additivity: base value + all SHAP values = model output.
        shap_total = float(values.sum(dtype=np.float64))
        error = abs(base_value + shap_total - probability)
        if error > TOLERANCE:
            raise RuntimeError(f"Additivity check failed for {path}: {error}")

        predicted = COVER_LABEL if probability >= 0.5 else STEGO_LABEL
        rows.append({
            "image": path.as_posix(),
            "true_class": CLASS_NAMES[label],
            "predicted_class": CLASS_NAMES[predicted],
            "cover_probability": round(probability, 6),
            "base_value": round(base_value, 6),
            "shap_total": round(shap_total, 6),
            "positive_total": round(float(values[values > 0].sum()), 6),
            "negative_total": round(float(values[values < 0].sum()), 6),
            "additivity_error": round(error, 8),
        })
        all_values.append(values.astype(np.float32))
        all_pixels.append(((image[0].cpu().numpy() + 1) / 2).astype(np.float32))

        print(
            f"{path.name} | true {CLASS_NAMES[label]:<5}"
            f" | predicted {CLASS_NAMES[predicted]:<5}"
            f" | P(Cover) {probability:.4f}"
            f" | SHAP total {shap_total:+.4f}"
            f" | error {error:.6f}"
        )

    if model.training or discriminator.training:
        raise RuntimeError("The model left evaluation mode!")
    if file_sha256(CHECKPOINT_PATH) != checkpoint_hash:
        raise RuntimeError("The checkpoint changed during the explanation!")

    SHAP_DIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        VALUES_PATH,
        shap_values=np.stack(all_values),
        pixels=np.stack(all_pixels),
    )
    with open(SUMMARY_PATH, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print("\nAll SHAP checks passed.")
    print("SHAP values:", VALUES_PATH)
    print("Summary:    ", SUMMARY_PATH)


if __name__ == "__main__":
    main()

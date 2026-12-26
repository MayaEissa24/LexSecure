"""
Evaluate the trained v3 Discriminator as a Cover / Stego detector.

Run from the project root:
    python -m ai_models.detection.evaluate

Labels (same as training): Cover = 1, Stego = 0.
Stego is the "positive" class for precision, recall and F1, because
finding stego images is the purpose of the detector.
"""

import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import sklearn
import torch
from PIL import Image
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)

from ai_models.detection.classifier import (
    CHECKPOINT_PATH,
    CLASS_NAMES,
    COVER_LABEL,
    STEGO_LABEL,
    load_discriminator,
)
from ai_models.detection.preprocessing import IMAGE_SIZE, preprocess_image


DATA_DIR = Path("datasets/gan/COCO")
COVER_DIR = DATA_DIR / "cover_images"
STEGO_DIR = DATA_DIR / "eval_stego_v3"
RESULTS_DIR = Path("ai_models/detection/results")

BATCH_SIZE = 10
MIN_PAIR_PSNR = 25.0
LABEL_ORDER = [STEGO_LABEL, COVER_LABEL]


def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def files_sha256(paths):
    """One fingerprint for a list of files (names and contents)."""
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.name.encode("utf-8"))
        digest.update(file_sha256(path).encode("ascii"))
    return digest.hexdigest()


def read_split(name):
    path = DATA_DIR / f"{name}.txt"
    return path.read_text(encoding="utf-8").split()


def find_pairs():
    """Match covers and stegos by name, and stop on any problem."""
    test_names = sorted(read_split("test"))
    test_stems = {Path(name).stem for name in test_names}
    stego_stems = {path.stem for path in STEGO_DIR.glob("*.png")}

    if len(test_stems) != len(test_names):
        raise ValueError("test.txt contains duplicate names.")

    if stego_stems != test_stems:
        raise ValueError(
            "Stego images do not match test.txt. "
            f"Missing stego: {sorted(test_stems - stego_stems)[:5]} | "
            f"Unexpected stego: {sorted(stego_stems - test_stems)[:5]}"
        )

    for split in ("train", "val"):
        overlap = set(test_names) & set(read_split(split))
        if overlap:
            raise ValueError(
                f"Data leakage: {len(overlap)} test images are in {split}.txt"
            )

    pairs = []
    for name in test_names:
        cover_path = COVER_DIR / name
        if not cover_path.exists():
            raise FileNotFoundError(f"Cover image not found: {cover_path}")
        pairs.append((cover_path, STEGO_DIR / f"{Path(name).stem}.png"))
    return pairs


def pair_psnr(cover, stego):
    """Similarity in dB. Tensors are in [-1, 1], so the range is 2."""
    mse = torch.mean((cover - stego) ** 2).item()
    if mse == 0:
        raise ValueError("Cover and stego are identical: nothing is hidden.")
    return 10 * float(np.log10(4.0 / mse))


def load_images(pairs):
    covers = []
    stegos = []
    psnr_values = []

    for cover_path, stego_path in pairs:
        with Image.open(stego_path) as image:
            if image.size != (IMAGE_SIZE, IMAGE_SIZE) or image.mode != "RGB":
                raise ValueError(
                    f"Unexpected stego format: {stego_path} "
                    f"{image.size} {image.mode}"
                )

        cover = preprocess_image(cover_path)
        stego = preprocess_image(stego_path)

        psnr = pair_psnr(cover, stego)
        if psnr < MIN_PAIR_PSNR:
            raise ValueError(
                f"{stego_path.name} does not look like its cover "
                f"(PSNR {psnr:.1f} dB)."
            )

        covers.append(cover)
        stegos.append(stego)
        psnr_values.append(psnr)

    return torch.cat(covers), torch.cat(stegos), psnr_values


@torch.inference_mode()
def get_logits(model, images, device):
    outputs = [
        model(batch.to(device)).squeeze(1).cpu()
        for batch in images.split(BATCH_SIZE)
    ]
    return torch.cat(outputs).double().numpy()


def compute_metrics(labels, logits):
    # logit >= 0 means cover probability >= 0.5 (same rule as classifier.py)
    predictions = np.where(logits >= 0, COVER_LABEL, STEGO_LABEL)

    precision, recall, f1, _ = precision_recall_fscore_support(
        labels,
        predictions,
        labels=LABEL_ORDER,
        pos_label=STEGO_LABEL,
        average="binary",
        zero_division=0,
    )
    matrix = confusion_matrix(labels, predictions, labels=LABEL_ORDER)

    metrics = {
        "accuracy": float(accuracy_score(labels, predictions)),
        "precision_stego": float(precision),
        "recall_stego": float(recall),
        "f1_stego": float(f1),
        # A lower logit means "more stego", so -logit is the stego score.
        "roc_auc": float(roc_auc_score(labels == STEGO_LABEL, -logits)),
        "confusion_matrix": {
            "stego_predicted_stego": int(matrix[0, 0]),
            "stego_predicted_cover": int(matrix[0, 1]),
            "cover_predicted_stego": int(matrix[1, 0]),
            "cover_predicted_cover": int(matrix[1, 1]),
        },
    }

    report_args = {
        "labels": LABEL_ORDER,
        "target_names": [CLASS_NAMES[label] for label in LABEL_ORDER],
        "zero_division": 0,
    }
    report_text = classification_report(
        labels, predictions, digits=4, **report_args
    )
    metrics["classification_report"] = classification_report(
        labels, predictions, output_dict=True, **report_args
    )
    return predictions, metrics, report_text


def save_predictions(path, image_paths, labels, predictions, logits):
    cover_probability = torch.sigmoid(torch.from_numpy(logits)).numpy()

    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "image", "true_class", "predicted_class", "correct",
            "logit", "cover_probability", "stego_probability",
        ])
        for image, label, prediction, logit, probability in zip(
            image_paths, labels, predictions, logits, cover_probability
        ):
            writer.writerow([
                image.as_posix(),
                CLASS_NAMES[int(label)],
                CLASS_NAMES[int(prediction)],
                int(label == prediction),
                f"{logit:.6f}",
                f"{probability:.6f}",
                f"{1 - probability:.6f}",
            ])


def main():
    pairs = find_pairs()
    cover_paths = [cover for cover, _ in pairs]
    stego_paths = [stego for _, stego in pairs]

    checkpoint_hash = file_sha256(CHECKPOINT_PATH)
    model, device = load_discriminator()

    print(f"\nLoading {len(pairs)} cover/stego pairs ...")
    covers, stegos, psnr_values = load_images(pairs)
    print(f"Pairs verified. Lowest PSNR: {min(psnr_values):.2f} dB")

    logits = np.concatenate([
        get_logits(model, covers, device),
        get_logits(model, stegos, device),
    ])
    labels = np.array(
        [COVER_LABEL] * len(covers) + [STEGO_LABEL] * len(stegos)
    )

    predictions, metrics, report_text = compute_metrics(labels, logits)

    if file_sha256(CHECKPOINT_PATH) != checkpoint_hash:
        raise RuntimeError("The checkpoint changed during evaluation!")

    results = {
        "checkpoint": CHECKPOINT_PATH.as_posix(),
        "checkpoint_sha256": checkpoint_hash,
        "split": "test",
        "cover_images": len(covers),
        "stego_images": len(stegos),
        "cover_files_sha256": files_sha256(cover_paths),
        "stego_files_sha256": files_sha256(stego_paths),
        "input_size": list(covers.shape[2:]),
        "decision_rule": "logit >= 0 -> Cover, otherwise Stego",
        "positive_class": CLASS_NAMES[STEGO_LABEL],
        "pair_psnr_min": min(psnr_values),
        "pair_psnr_mean": float(np.mean(psnr_values)),
        "device": str(device),
        "torch_version": torch.__version__,
        "sklearn_version": sklearn.__version__,
        **metrics,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    metrics_path = RESULTS_DIR / "evaluation_v3.json"
    predictions_path = RESULTS_DIR / "predictions_v3.csv"

    metrics_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    save_predictions(
        predictions_path, cover_paths + stego_paths,
        labels, predictions, logits,
    )

    counts = metrics["confusion_matrix"]
    print("\nRESULTS (positive class = Stego)")
    print(f"Accuracy:  {metrics['accuracy']:.4f}")
    print(f"Precision: {metrics['precision_stego']:.4f}")
    print(f"Recall:    {metrics['recall_stego']:.4f}")
    print(f"F1-score:  {metrics['f1_stego']:.4f}")
    print(f"ROC-AUC:   {metrics['roc_auc']:.4f}")

    print("\nCONFUSION MATRIX")
    print("              Predicted Stego   Predicted Cover")
    print(f"True Stego    {counts['stego_predicted_stego']:>15}   "
          f"{counts['stego_predicted_cover']:>15}")
    print(f"True Cover    {counts['cover_predicted_stego']:>15}   "
          f"{counts['cover_predicted_cover']:>15}")

    print("\nCLASSIFICATION REPORT")
    print(report_text)
    print("Metrics saved to:    ", metrics_path)
    print("Predictions saved to:", predictions_path)


if __name__ == "__main__":
    main()

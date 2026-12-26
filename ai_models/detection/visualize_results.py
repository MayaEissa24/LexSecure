"""
Draw the presentation figures for the Cover / Stego detector.

Run from the project root, after evaluate.py and explain_shap.py:
    python -m ai_models.detection.visualize_results

This script only reads saved results. It does not run or change the model.
Stego is the positive class, as in evaluate.py.
"""

import csv
import json

import matplotlib

matplotlib.use("Agg")  # save to files, no window needed

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from sklearn.metrics import (
    auc,
    average_precision_score,
    precision_recall_curve,
    roc_curve,
)

from ai_models.detection.classifier import CHECKPOINT_PATH
from ai_models.detection.evaluate import RESULTS_DIR, file_sha256
from ai_models.detection.preprocessing import preprocess_image
from ai_models.detection.visualize_shap import (
    DIVERGING,
    REGION_SIZE,
    load_results as load_shap_results,
    region_totals,
)


METRICS_PATH = RESULTS_DIR / "evaluation_v3.json"
PREDICTIONS_PATH = RESULTS_DIR / "predictions_v3.csv"
OUTPUT_DIR = RESULTS_DIR / "visualizations"

DPI = 300
EXAMPLES_PER_CLASS = 4

COLORS = {"Stego": "#2a78d6", "Cover": "#e34948"}
INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
BLUES = LinearSegmentedColormap.from_list("blues", ["#ffffff", "#2a78d6"])

plt.rcParams.update({
    "font.family": "DejaVu Sans",  # ships with matplotlib: same everywhere
    "font.size": 12,
    "text.color": INK,
    "axes.titlesize": 15,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 14,
    "axes.labelcolor": MUTED,
    "axes.edgecolor": AXIS,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "legend.frameon": False,
    "lines.linewidth": 2,
    "figure.facecolor": "white",
})


def load_evaluation():
    """Load the saved results and check that the files belong together."""
    for path in (METRICS_PATH, PREDICTIONS_PATH):
        if not path.exists():
            raise FileNotFoundError(f"{path} not found. Run evaluate.py first.")

    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    with open(PREDICTIONS_PATH, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        row["logit"] = float(row["logit"])
        row["cover_probability"] = float(row["cover_probability"])
        row["correct"] = row["true_class"] == row["predicted_class"]

    if metrics["checkpoint_sha256"] != file_sha256(CHECKPOINT_PATH):
        raise ValueError("Results are from another checkpoint. Run evaluate.py.")

    counts = metrics["confusion_matrix"]
    for true_class in COLORS:
        for predicted in COLORS:
            key = f"{true_class.lower()}_predicted_{predicted.lower()}"
            found = sum(
                row["true_class"] == true_class
                and row["predicted_class"] == predicted
                for row in rows
            )
            if found != counts[key]:
                raise ValueError(f"CSV and JSON disagree on {key}.")
    return metrics, rows


def stego_scores(rows):
    """True labels (Stego = 1) and scores (higher = more like stego)."""
    is_stego = np.array([row["true_class"] == "Stego" for row in rows])
    scores = np.array([-row["logit"] for row in rows])
    return is_stego, scores


def save(figure, name):
    path = OUTPUT_DIR / name
    figure.savefig(path, dpi=DPI, bbox_inches="tight", pad_inches=0.2)
    plt.close(figure)
    print("Saved:", path)


def plot_confusion_matrix(metrics):
    counts = metrics["confusion_matrix"]
    classes = ["Stego", "Cover"]
    matrix = np.array([
        [counts[f"{true.lower()}_predicted_{predicted.lower()}"]
         for predicted in classes]
        for true in classes
    ])
    shares = matrix / matrix.sum(axis=1, keepdims=True)

    figure, axis = plt.subplots(figsize=(7, 6), layout="constrained")
    image = axis.imshow(shares, cmap=BLUES, vmin=0, vmax=1)
    for row in range(2):
        for column in range(2):
            axis.text(
                column, row,
                f"{matrix[row, column]}\n({shares[row, column]:.1%})",
                ha="center", va="center", fontsize=18, color=INK,
            )
    axis.set_xticks([0, 1], classes)
    axis.set_yticks([0, 1], classes)
    axis.set_xlabel("Predicted class")
    axis.set_ylabel("True class")
    axis.set_title("Confusion matrix")
    axis.tick_params(length=0)
    axis.spines[:].set_visible(False)
    bar = figure.colorbar(image, ax=axis, shrink=0.8)
    bar.set_label("Share of the true class")
    bar.outline.set_visible(False)
    save(figure, "01_confusion_matrix.png")


def plot_roc(metrics, rows):
    is_stego, scores = stego_scores(rows)
    false_positive, true_positive, _ = roc_curve(is_stego, scores)
    area = auc(false_positive, true_positive)
    if abs(area - metrics["roc_auc"]) > 1e-3:
        raise ValueError("ROC-AUC does not match evaluation_v3.json.")

    counts = metrics["confusion_matrix"]
    current_fpr = counts["cover_predicted_stego"] / metrics["cover_images"]
    current_tpr = counts["stego_predicted_stego"] / metrics["stego_images"]

    figure, axis = plt.subplots(figsize=(7, 6.5), layout="constrained")
    axis.plot([0, 1], [0, 1], color=MUTED, linestyle="--", linewidth=1.5,
              label="Random guessing (AUC = 0.500)")
    axis.plot(false_positive, true_positive, color=COLORS["Stego"],
              label=f"Detector (AUC = {area:.3f})")
    axis.plot(current_fpr, current_tpr, "o", color=INK, markersize=9,
              markeredgecolor="white", markeredgewidth=2,
              label="Threshold used (0.5)")
    axis.set(xlim=(-0.01, 1.01), ylim=(-0.01, 1.01), aspect="equal",
             xlabel="False positive rate (covers wrongly flagged)",
             ylabel="True positive rate (stego images caught)",
             title="ROC curve for stego detection")
    axis.grid(True)
    axis.legend(loc="lower right")
    save(figure, "02_roc_curve.png")


def plot_precision_recall(metrics, rows):
    is_stego, scores = stego_scores(rows)
    precision, recall, _ = precision_recall_curve(is_stego, scores)
    average = average_precision_score(is_stego, scores)
    baseline = is_stego.mean()
    # Recall 0 means no stego was caught. sklearn also adds an artificial
    # (recall 0, precision 1) end point there, so leave recall 0 out.
    real = recall > 0

    figure, axis = plt.subplots(figsize=(8, 6), layout="constrained")
    axis.axhline(baseline, color=MUTED, linestyle="--", linewidth=1.5,
                 label=f"Random guessing (precision = {baseline:.3f})")
    axis.step(recall[real], precision[real], where="post", color=COLORS["Stego"],
              label=f"Detector (average precision = {average:.3f})")
    axis.plot(metrics["recall_stego"], metrics["precision_stego"], "o",
              color=INK, markersize=9, markeredgecolor="white",
              markeredgewidth=2, label="Threshold used (0.5)")
    axis.set(xlim=(-0.01, 1.01), ylim=(0, 1.03),
             xlabel="Recall (stego images caught)",
             ylabel="Precision (stego alarms that are right)",
             title="Precision-Recall curve for stego detection")
    axis.grid(True)
    axis.legend(loc="lower left")
    save(figure, "03_precision_recall_curve.png")


def plot_metrics(metrics):
    report = metrics["classification_report"]
    names = ["precision", "recall", "f1-score"]
    positions = np.arange(len(names))
    width = 0.34

    figure, axis = plt.subplots(figsize=(9, 5.5), layout="constrained")
    for offset, name in ((-0.18, "Stego"), (0.18, "Cover")):
        values = [report[name][metric] for metric in names]
        bars = axis.bar(positions + offset, values, width,
                        color=COLORS[name], label=name)
        axis.bar_label(bars, fmt="%.3f", padding=4, color=INK)
    axis.set_xticks(positions, ["Precision", "Recall", "F1-score"])
    axis.set(ylim=(0, 1), ylabel="Score (0 to 1)")
    axis.set_title(
        "Classification metrics by class\n"
        f"Accuracy {metrics['accuracy']:.3f}  |  "
        f"ROC-AUC {metrics['roc_auc']:.3f}"
    )
    axis.grid(True, axis="y")
    axis.tick_params(axis="x", length=0)
    axis.legend(title="Class", loc="upper right", ncols=2)
    save(figure, "04_metrics_comparison.png")


def plot_probabilities(rows):
    values = {
        name: [row["cover_probability"] for row in rows
               if row["true_class"] == name]
        for name in COLORS
    }
    everything = np.concatenate(list(values.values()))
    # Bin edges fall exactly on 0.5, so no bar mixes the two decisions.
    step = 0.02
    first = 0.5 - step * np.ceil((0.5 - everything.min()) / step)
    last = 0.5 + step * np.ceil((everything.max() - 0.5) / step)
    bins = np.linspace(first, last, round((last - first) / step) + 1)

    figure, axes = plt.subplots(
        2, 1, figsize=(9, 7), sharex=True, sharey=True, layout="constrained"
    )
    for axis, (name, probabilities) in zip(axes, values.items()):
        axis.hist(probabilities, bins=bins, color=COLORS[name],
                  edgecolor="white", linewidth=1.5)
        axis.axvline(0.5, color=INK, linestyle="--", linewidth=1.5)
        axis.set_title(
            f"True {name} images (median {np.median(probabilities):.3f})",
            fontsize=12, fontweight="normal", pad=8,
        )
        axis.set_ylabel("Number of images")
        axis.grid(True, axis="y")
    top = axes[0].get_ylim()[1]
    axes[0].set_ylim(0, top * 1.15)
    axes[0].text(0.497, top * 1.12, "predicted Stego", ha="right", va="top",
                 color=MUTED)
    axes[0].text(0.503, top * 1.12, "predicted Cover", ha="left", va="top",
                 color=MUTED)
    axes[1].set_xlabel("Predicted probability of Cover (axis is zoomed in)")
    figure.suptitle("Predicted probabilities: Cover versus Stego",
                    fontsize=15, fontweight="bold", x=0.01, ha="left")
    save(figure, "05_prediction_probabilities.png")


def display_image(path):
    """The exact 256x256 view the model receives, back in 0-1 range."""
    tensor = preprocess_image(path)[0]
    return ((tensor + 1) / 2).clamp(0, 1).permute(1, 2, 0).numpy()


def plot_shap():
    values, pixels, rows = load_shap_results()
    totals = [region_totals(value) for value in values]
    limit = max(np.abs(total).max() for total in totals)

    figure, axes = plt.subplots(
        2, len(rows), figsize=(2.7 * len(rows), 8.6), squeeze=False,
        layout="constrained",
    )
    heatmap = None
    for column, (row, image, total) in enumerate(zip(rows, pixels, totals)):
        height, width = image.shape[1:]
        axes[0, column].imshow(image.transpose(1, 2, 0))
        axes[0, column].set_title(
            f"True {row['true_class']}\nPredicted {row['predicted_class']}",
            fontsize=12, fontweight="normal", pad=6,
        )
        heatmap = axes[1, column].imshow(
            total, cmap=DIVERGING, vmin=-limit, vmax=limit,
            extent=(0, width, height, 0),
        )
        axes[1, column].set_title(
            f"P(Cover) = {float(row['cover_probability']):.3f}",
            fontsize=12, fontweight="normal", pad=6,
        )
        for axis in axes[:, column]:
            axis.set_xticks([])
            axis.set_yticks([])
    axes[0, 0].set_ylabel("Input image")
    axes[1, 0].set_ylabel("SHAP by region")
    bar = figure.colorbar(heatmap, ax=axes, location="bottom",
                          shrink=0.6, aspect=45, fraction=0.03, pad=0.03)
    bar.set_label(
        f"SHAP value per {REGION_SIZE}x{REGION_SIZE} region "
        "(blue: towards Stego  |  red: towards Cover)"
    )
    figure.suptitle("SHAP: which regions influenced each prediction",
                    fontsize=15, fontweight="bold", x=0.01, ha="left")
    save(figure, "06_shap_regions.png")


def plot_examples(rows, correct, title, name):
    """The most confident examples per class (a fixed rule, not hand-picked)."""
    selected = {
        true_class: sorted(
            (row for row in rows
             if row["true_class"] == true_class and row["correct"] == correct),
            key=lambda row: (-abs(row["logit"]), row["image"]),
        )[:EXAMPLES_PER_CLASS]
        for true_class in COLORS
    }
    if not any(selected.values()):
        print(f"No examples for {name}: figure skipped.")
        return

    figure, axes = plt.subplots(
        2, EXAMPLES_PER_CLASS, figsize=(3 * EXAMPLES_PER_CLASS, 7.4),
        layout="constrained", squeeze=False,
    )
    for axis_row, (true_class, examples) in zip(axes, selected.items()):
        for axis in axis_row:
            axis.set_axis_off()
        for axis, row in zip(axis_row, examples):
            predicted = row["predicted_class"]
            probability = row["cover_probability"]
            if predicted == "Stego":
                probability = 1 - probability
            axis.imshow(display_image(row["image"]))
            axis.set_title(
                f"True: {true_class}\n"
                f"Predicted: {predicted} ({probability:.1%})",
                fontsize=12, fontweight="normal", pad=6, loc="center",
            )
    figure.suptitle(title, fontsize=15, fontweight="bold", x=0.01, ha="left")
    save(figure, name)


def main():
    metrics, rows = load_evaluation()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    plot_confusion_matrix(metrics)
    plot_roc(metrics, rows)
    plot_precision_recall(metrics, rows)
    plot_metrics(metrics)
    plot_probabilities(rows)
    plot_shap()

    right = sum(row["correct"] for row in rows)
    plot_examples(
        rows, True,
        f"Correct predictions: most confident examples "
        f"({right} of {len(rows)} images correct)",
        "07_correct_examples.png",
    )
    plot_examples(
        rows, False,
        f"Misclassified: most confident mistakes "
        f"({len(rows) - right} of {len(rows)} images wrong)",
        "08_misclassified_examples.png",
    )
    print("\nAll figures saved in:", OUTPUT_DIR)


if __name__ == "__main__":
    main()

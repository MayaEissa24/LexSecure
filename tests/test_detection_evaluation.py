"""
Real dataset evaluation of the detector (150 covers + 150 stegos, ~1 minute).

This is the only detection test that measures real performance. It repeats the
full evaluation and compares it with the saved results. It checks that the
reported numbers are TRUE, not that they are good.

It is skipped, with a reason, when the dataset is not on this computer.
"""

import csv
import json

import pytest

from ai_models.detection import evaluate

SAVED_METRICS = evaluate.RESULTS_DIR / "evaluation_v3.json"

pytestmark = [
    pytest.mark.dataset,
    pytest.mark.skipif(
        not evaluate.STEGO_DIR.is_dir() or not evaluate.COVER_DIR.is_dir(),
        reason="the COCO evaluation images are not on this computer",
    ),
    pytest.mark.skipif(
        not SAVED_METRICS.exists(),
        reason="no saved results: run ai_models.detection.evaluate first",
    ),
]


@pytest.fixture(scope="module")
def fresh_run(tmp_path_factory):
    """Run the real evaluation once, saving to a temporary folder."""
    folder = tmp_path_factory.mktemp("evaluation")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(evaluate, "RESULTS_DIR", folder)
        evaluate.main()

    metrics = json.loads((folder / "evaluation_v3.json").read_text("utf-8"))
    with open(folder / "predictions_v3.csv", newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    return metrics, rows


def test_saved_results_can_be_reproduced(fresh_run):
    fresh, _ = fresh_run
    saved = json.loads(SAVED_METRICS.read_text("utf-8"))

    for key in ("checkpoint_sha256", "cover_files_sha256",
                "stego_files_sha256", "confusion_matrix"):
        assert fresh[key] == saved[key], key
    for key in ("accuracy", "precision_stego", "recall_stego",
                "f1_stego", "roc_auc"):
        assert fresh[key] == pytest.approx(saved[key], abs=1e-3), key


def test_metrics_match_a_manual_count_of_the_predictions(fresh_run):
    metrics, rows = fresh_run
    stego = [float(r["logit"]) for r in rows if r["true_class"] == "Stego"]
    cover = [float(r["logit"]) for r in rows if r["true_class"] == "Cover"]
    assert len(stego) == len(cover) == 150

    caught = sum(logit < 0 for logit in stego)
    false_alarms = sum(logit < 0 for logit in cover)
    precision = caught / (caught + false_alarms)
    recall = caught / len(stego)
    # ROC-AUC = how often a stego scores lower than a cover (ties count half).
    wins = sum((s < c) + 0.5 * (s == c) for s in stego for c in cover)

    assert metrics["accuracy"] == pytest.approx(
        (caught + len(cover) - false_alarms) / len(rows)
    )
    assert metrics["precision_stego"] == pytest.approx(precision)
    assert metrics["recall_stego"] == pytest.approx(recall)
    assert metrics["f1_stego"] == pytest.approx(
        2 * precision * recall / (precision + recall)
    )
    assert metrics["roc_auc"] == pytest.approx(
        wins / (len(stego) * len(cover)), abs=1e-4
    )

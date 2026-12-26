"""Connects the backend to the team's detector. SHAP is still a MOCK."""

from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

import torch

from ai_models.detection import classifier
from ai_models.detection.preprocessing import preprocess_image
from services import PROJECT_ROOT

_detector = None
_detector_lock = Lock()


class UnsupportedImageError(ValueError):
    """The detector cannot read this kind of image."""


def load_detector() -> tuple[torch.nn.Module, torch.device]:
    """Return the trained model. It is loaded only the first time."""
    global _detector
    with _detector_lock:
        if _detector is None:
            _detector = classifier.load_discriminator(PROJECT_ROOT / classifier.CHECKPOINT_PATH)
        return _detector


def _prepare(image_png: bytes) -> torch.Tensor:
    # The team's function reads a file, so save the image for a moment.
    with TemporaryDirectory(prefix="lexsecure-") as folder:
        path = Path(folder) / "image.png"
        path.write_bytes(image_png)
        try:
            return preprocess_image(path)
        except ValueError:
            raise UnsupportedImageError("Only 8-bit images are supported.") from None


def predict(image_png: bytes) -> dict:
    """Say whether the image looks like a normal photo (cover) or has a hidden message (stego)."""
    model, device = load_detector()
    result = classifier.predict(model, _prepare(image_png).to(device))[0]
    label = result["predicted_class"].lower()
    return {
        "label": label,
        "probability": result[f"{label}_probability"],
        "cover_probability": result["cover_probability"],
        "stego_probability": result["stego_probability"],
    }


def explain(image_png: bytes) -> dict:
    """MOCK: return a demo explanation with no heatmap."""
    return {
        "explanation": "[Demo result] SHAP is not connected yet.",
        "heatmap": None,
        "is_mock": True,
    }

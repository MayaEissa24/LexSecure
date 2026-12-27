"""Explains the detector's decision for one image, using the team's SHAP code.

SHAP compares the image with 10 normal reference photos. In the team's code a
positive value pushes towards Cover, and a negative value towards Stego. The
website shows Stego in red and Cover in blue (the team's own plots do the opposite).
"""

import base64
import io
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import shap
import torch
from PIL import Image

from ai_models.detection import classifier
from ai_models.detection.explain_shap import TOLERANCE, explain_image
from ai_models.detection.preprocessing import preprocess_image
from database.connection import get_settings
from services import PROJECT_ROOT, detection_service

REFERENCE_COUNT = 10
STEGO_RED = (229, 57, 60)
COVER_BLUE = (37, 99, 235)
HEATMAP_BLOCK = 32  # pixels; single pixels are too noisy to read
STRONGEST_COLOUR = 0.8  # how much of the photo the strongest area covers
REGION_NAMES = (
    ("Upper left", "Upper centre", "Upper right"),
    ("Middle left", "Centre", "Middle right"),
    ("Lower left", "Lower centre", "Lower right"),
)
NOTE = (
    "SHAP explains the detector's decision. It does not prove that the decision is right."
)

_explainer = None
# All SHAP work runs in this one thread, so one image at a time. Each image needs
# about 1.6 GB, and every other thread that runs SHAP would keep its own memory.
_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="shap")


class ReferencePhotosError(Exception):
    """The reference photos are missing or cannot be read."""


class ExplanationError(Exception):
    """SHAP could not explain this image."""


@dataclass(frozen=True)
class Explainer:
    model: torch.nn.Module
    device: torch.device
    base_value: float  # average cover probability of the reference photos
    shap_explainer: shap.DeepExplainer


@dataclass(frozen=True)
class ShapResult:
    values: np.ndarray  # (3, 256, 256), positive = towards Cover
    cover_probability: float
    base_value: float


def reference_photos() -> list[Path]:
    """Return the same 10 photos every time.

    With approved.json in the folder: the first 10 approved photos, by name.
    Without it: the folder must have exactly 10 photos.
    """
    folder = PROJECT_ROOT / get_settings().shap_reference_dir
    photo_list = folder / "approved.json"
    if photo_list.is_file():
        names = sorted(json.loads(photo_list.read_text(encoding="utf-8"))["approved"])
        photos = [folder / name for name in names[:REFERENCE_COUNT]]
    else:
        kinds = {".jpg", ".jpeg", ".png"}
        photos = sorted(path for path in folder.glob("*") if path.suffix.lower() in kinds)
    if len(photos) != REFERENCE_COUNT or not all(photo.is_file() for photo in photos):
        raise ReferencePhotosError(f"SHAP needs exactly {REFERENCE_COUNT} reference photos.")
    return photos


def _create_explainer() -> Explainer:
    try:
        photos = torch.cat([preprocess_image(photo) for photo in reference_photos()])
    except (OSError, ValueError, KeyError):
        raise ReferencePhotosError("A SHAP reference photo cannot be read.") from None
    # SHAP changes the model while it works, so it gets its own copy.
    discriminator, device = classifier.load_discriminator(
        PROJECT_ROOT / classifier.CHECKPOINT_PATH
    )
    model = classifier.CoverProbabilityModel(discriminator).to(device).eval()
    photos = photos.to(device)
    with torch.no_grad():
        base_value = model(photos).mean().item()
    return Explainer(model, device, base_value, shap.DeepExplainer(model, photos))


def _get_explainer() -> Explainer:
    """Call this only in the worker thread."""
    global _explainer
    if _explainer is None:
        _explainer = _create_explainer()
    return _explainer


def load_explainer() -> None:
    """Prepare SHAP once, when the server starts."""
    _worker.submit(_get_explainer).result()


def calculate(image_png: bytes) -> ShapResult:
    """Run SHAP and check that its values add up to the detector's result."""
    image = detection_service.prepare_image(image_png)
    return _worker.submit(_calculate, image).result()


def _calculate(image: torch.Tensor) -> ShapResult:
    explainer = _get_explainer()
    image = image.to(explainer.device)
    try:
        values = explain_image(explainer.shap_explainer, image)
    except (AssertionError, RuntimeError, MemoryError):
        raise ExplanationError("SHAP could not explain this image.") from None
    with torch.no_grad():
        cover_probability = explainer.model(image).item()
    total = float(values.sum(dtype=np.float64))
    if abs(explainer.base_value + total - cover_probability) > TOLERANCE:
        raise ExplanationError("The SHAP values do not add up to the detector's result.")
    return ShapResult(values, cover_probability, explainer.base_value)


def _push_to_stego(values: np.ndarray) -> np.ndarray:
    """Return one number per pixel: positive = towards Stego, negative = towards Cover."""
    return -values.sum(axis=0, dtype=np.float64)


def draw_heatmap(image_png: bytes, values: np.ndarray) -> bytes:
    """Draw red (towards Stego) and blue (towards Cover) over the image. Returns a PNG."""
    with Image.open(io.BytesIO(image_png)) as image:
        grey = image.convert("L").convert("RGB")  # so that red and blue are easy to see
    push = _push_to_stego(values)
    blocks = push.shape[0] // HEATMAP_BLOCK
    totals = push.reshape(blocks, HEATMAP_BLOCK, blocks, HEATMAP_BLOCK).sum(axis=(1, 3))
    smooth = Image.fromarray(totals.astype(np.float32)).resize(
        grey.size, Image.Resampling.BILINEAR
    )
    push = np.asarray(smooth)
    strength = np.abs(push) / (np.abs(totals).max() or 1) * STRONGEST_COLOUR
    colour = np.where(push[..., None] > 0, STEGO_RED, COVER_BLUE)
    pixels = np.asarray(grey) * (1 - strength[..., None]) + colour * strength[..., None]
    output = io.BytesIO()
    Image.fromarray(pixels.round().astype(np.uint8)).save(output, format="PNG")
    return output.getvalue()


def rank_regions(values: np.ndarray) -> list[dict]:
    """Return the 9 regions, most important first. The shares add up to 1."""
    push = _push_to_stego(values)
    rows = np.array_split(push, 3, axis=0)
    totals = {
        REGION_NAMES[i][j]: float(part.sum())
        for i, row in enumerate(rows)
        for j, part in enumerate(np.array_split(row, 3, axis=1))
    }
    everything = sum(abs(total) for total in totals.values()) or 1
    ranked = sorted(totals.items(), key=lambda item: abs(item[1]), reverse=True)
    return [
        {
            "name": name,
            "pushes_towards": "stego" if total > 0 else "cover",
            "share": abs(total) / everything,
        }
        for name, total in ranked
    ]


def describe(label: str, regions: list[dict]) -> str:
    """Say in one sentence what the detector leaned towards, and which area pushed most."""
    start = f"The detector leaned towards {label.capitalize()}"
    for region in regions:
        if region["pushes_towards"] == label and region["share"] > 0:
            area = region["name"].lower()
            return f"{start}, and the {area} area pushed most in that direction."
    return f"{start}, but no single area pushed clearly in that direction."


def explain(image_png: bytes) -> dict:
    """Explain the detector's decision with a heatmap, the top 3 regions and a sentence."""
    result = calculate(image_png)
    regions = rank_regions(result.values)
    label = "cover" if result.cover_probability >= 0.5 else "stego"
    return {
        "label": label,
        "explanation": describe(label, regions),
        "note": NOTE,
        "regions": regions[:3],
        "heatmap": base64.b64encode(draw_heatmap(image_png, result.values)).decode("ascii"),
    }

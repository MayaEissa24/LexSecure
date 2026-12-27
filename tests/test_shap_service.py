"""Real SHAP inside the backend. These tests do not prove that the detector is right."""

import base64
import io
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest
import shap
import torch
from PIL import Image
from test_flow import picture

from ai_models.detection import classifier
from ai_models.detection.explain_shap import explain_image
from ai_models.detection.preprocessing import preprocess_image
from database.connection import get_settings
from services import PROJECT_ROOT, detection_service, shap_service


@pytest.fixture(autouse=True)
def clean_state():
    """These tests do not use the database, so they do not need to empty it."""


def values_with(**places):
    """Made-up SHAP values: 0 everywhere, except in the named squares (row, column)."""
    values = np.zeros((3, 256, 256), dtype=np.float32)
    for amount, row, column in places.values():
        values[:, row : row + 32, column : column + 32] = amount
    return values


def colour_at(png, row, column):
    with Image.open(io.BytesIO(png)) as image:
        return image.convert("RGB").getpixel((column, row))


def test_values_add_up_and_match_the_team_code(reference_photos, tmp_path):
    result = shap_service.calculate(picture())
    detector = detection_service.predict(picture())
    assert result.values.shape == (3, 256, 256)
    assert result.cover_probability == pytest.approx(detector["cover_probability"], abs=1e-6)
    total = result.values.sum(dtype=np.float64)
    assert result.base_value + total == pytest.approx(result.cover_probability, abs=0.01)

    model = classifier.CoverProbabilityModel(classifier.load_discriminator()[0]).eval()
    background = torch.cat([preprocess_image(p) for p in sorted(reference_photos.iterdir())])
    (tmp_path / "image.png").write_bytes(picture())
    expected = explain_image(
        shap.DeepExplainer(model, background), preprocess_image(tmp_path / "image.png")
    )
    assert np.allclose(result.values, expected, atol=1e-6)


def test_always_the_same_ten_photos(reference_photos):
    names = [f"photo_{number}.png" for number in range(10)]
    assert [photo.name for photo in shap_service.reference_photos()] == names
    # With a list of approved photos, the first 10 are used, whatever the order in the list.
    (reference_photos / "extra.png").write_bytes(picture())
    approved = ["zz_not_needed.png", *reversed(names)]
    (reference_photos / "approved.json").write_text(json.dumps({"approved": approved}))
    assert [photo.name for photo in shap_service.reference_photos()] == names


@pytest.mark.skipif(
    not (PROJECT_ROOT / "assets/covers/approved.json").exists(),
    reason="approved cover images are not available on this machine",
)
def test_default_folder_has_ten_approved_photos(monkeypatch):
    monkeypatch.setattr(get_settings(), "shap_reference_dir", Path("assets/covers"))
    photos = shap_service.reference_photos()
    assert photos == shap_service.reference_photos()
    approved = json.loads((PROJECT_ROOT / "assets/covers/approved.json").read_text())["approved"]
    assert [photo.name for photo in photos] == sorted(approved)[:10]


def test_two_requests_at_once_wait_for_each_other(reference_photos, monkeypatch):
    working, most = [], []
    loads, threads = [], set()
    original, original_load = shap_service.explain_image, classifier.load_discriminator

    def watched(*args):
        working.append(1)
        most.append(len(working))
        threads.add(threading.current_thread().name)
        time.sleep(0.1)
        try:
            return original(*args)
        finally:
            working.pop()

    monkeypatch.setattr(shap_service, "explain_image", watched)
    monkeypatch.setattr(
        classifier, "load_discriminator", lambda path: loads.append(path) or original_load(path)
    )
    images = [picture(), picture("stripes")] * 2
    with ThreadPoolExecutor(5) as pool:
        answers = [pool.submit(shap_service.calculate, image) for image in images]
        # The detector gives normal answers while SHAP is working.
        during = [detection_service.predict(picture())["cover_probability"] for _ in range(20)]
        results = [answer.result() for answer in answers]
    assert max(most) == 1 and len(most) == 4
    assert len(threads) == 1  # more threads would each keep over 1 GB of memory
    assert len(loads) <= 2  # SHAP's own copy, and the detector if it was not loaded yet
    assert during == pytest.approx([during[0]] * 20)
    assert np.allclose(results[0].values, results[2].values, atol=1e-6)
    assert np.allclose(results[1].values, results[3].values, atol=1e-6)
    assert not np.allclose(results[0].values, results[1].values, atol=1e-6)


@pytest.mark.parametrize("problem", ["no folder", "nine photos", "eleven photos", "damaged photo"])
def test_wrong_reference_photos_give_a_clear_error(reference_photos, monkeypatch, problem):
    if problem == "no folder":
        monkeypatch.setattr(get_settings(), "shap_reference_dir", reference_photos / "missing")
    elif problem == "nine photos":
        (reference_photos / "photo_3.png").unlink()
    elif problem == "eleven photos":
        (reference_photos / "photo_11.png").write_bytes(picture())
    else:
        (reference_photos / "photo_3.png").write_bytes(b"not an image")
    with pytest.raises(shap_service.ReferencePhotosError):
        shap_service.calculate(picture())


def test_values_that_do_not_add_up_are_refused(reference_photos, monkeypatch):
    original = shap_service.explain_image
    monkeypatch.setattr(shap_service, "explain_image", lambda *args: original(*args) + 0.001)
    with pytest.raises(shap_service.ExplanationError):
        shap_service.calculate(picture())


def test_red_is_stego_and_blue_is_cover():
    # In the team's code, a negative value pushes towards Stego.
    values = values_with(stego=(-0.01, 32, 32), cover=(0.01, 192, 192))
    grey = io.BytesIO()
    Image.new("RGB", (256, 256), (128, 128, 128)).save(grey, format="PNG")
    heatmap = shap_service.draw_heatmap(grey.getvalue(), values)

    red, _, blue = colour_at(heatmap, 48, 48)
    assert red > blue + 80
    red, _, blue = colour_at(heatmap, 208, 208)
    assert blue > red + 80
    assert colour_at(heatmap, 48, 208) == (128, 128, 128)  # nothing pushes here

    regions = shap_service.rank_regions(values)
    assert {region["name"]: region["pushes_towards"] for region in regions[:2]} == {
        "Upper left": "stego",
        "Lower right": "cover",
    }


def test_direction_with_the_real_detector(reference_photos):
    """Covering the reddest area must make the detector lean more towards Cover."""
    image = picture("stripes")
    push = -shap_service.calculate(image).values.sum(axis=0)
    totals = push.reshape(4, 64, 4, 64).sum(axis=(1, 3))
    before = detection_service.predict(image)["cover_probability"]
    changes = {}
    for name, place in (("stego", totals.argmax()), ("cover", totals.argmin())):
        row, column = np.unravel_index(place, totals.shape)
        with Image.open(io.BytesIO(image)) as opened:
            pixels = np.array(opened.convert("RGB"))
        average = np.mean(
            [np.asarray(Image.open(photo)) for photo in sorted(reference_photos.iterdir())], axis=0
        )
        square = np.s_[row * 64 : row * 64 + 64, column * 64 : column * 64 + 64]
        pixels[square] = average[square]
        output = io.BytesIO()
        Image.fromarray(pixels).save(output, format="PNG")
        changes[name] = detection_service.predict(output.getvalue())["cover_probability"] - before
    assert changes["stego"] > changes["cover"]


@pytest.mark.parametrize(
    ("row", "column", "name"),
    [
        (10, 10, "Upper left"), (10, 110, "Upper centre"), (10, 220, "Upper right"),
        (110, 10, "Middle left"), (110, 110, "Centre"), (110, 220, "Middle right"),
        (220, 10, "Lower left"), (220, 110, "Lower centre"), (220, 220, "Lower right"),
    ],
)  # fmt: skip
def test_region_names_match_their_place(row, column, name):
    first = shap_service.rank_regions(values_with(only=(-0.01, row, column)))[0]
    assert (first["name"], first["share"]) == (name, pytest.approx(1))


def test_regions_are_ranked_and_shares_add_up():
    values = values_with(a=(-0.03, 10, 10), b=(0.05, 110, 110), c=(-0.02, 220, 220))
    regions = shap_service.rank_regions(values)
    assert [region["name"] for region in regions[:3]] == ["Centre", "Upper left", "Lower right"]
    assert [region["share"] for region in regions[:3]] == pytest.approx([0.5, 0.3, 0.2])
    assert len(regions) == 9 and sum(r["share"] for r in regions) == pytest.approx(1)


def test_sentence_names_an_area_that_agrees_with_the_result():
    regions = shap_service.rank_regions(values_with(a=(0.05, 110, 110), b=(-0.01, 10, 10)))
    assert shap_service.describe("stego", regions) == (
        "The detector leaned towards Stego, and the upper left area pushed most in that direction."
    )
    assert "Cover, and the centre area" in shap_service.describe("cover", regions)
    only_cover = shap_service.rank_regions(values_with(a=(0.05, 110, 110)))
    assert "no single area" in shap_service.describe("stego", only_cover)


def test_full_answer(reference_photos):
    answer = shap_service.explain(picture())
    assert answer["label"] == detection_service.predict(picture())["label"]
    assert len(answer["regions"]) == 3
    assert "does not prove" in answer["note"]
    with Image.open(io.BytesIO(base64.b64decode(answer["heatmap"]))) as heatmap:
        assert (heatmap.format, heatmap.size) == ("PNG", (256, 256))


def test_no_influence_at_all_does_not_break():
    nothing = values_with()
    assert shap_service.draw_heatmap(picture(), nothing).startswith(b"\x89PNG")
    assert sum(region["share"] for region in shap_service.rank_regions(nothing)) == 0

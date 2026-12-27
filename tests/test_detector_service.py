"""The real detector inside the backend. These tests do not measure how accurate it is."""

import io
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
from PIL import Image
from test_flow import deliver, inbox, photos, picture, prepare, saved_files, users  # noqa: F401

from ai_models.detection import classifier
from ai_models.detection.preprocessing import preprocess_image
from services import detection_service, shap_service


@pytest.fixture
def loads(monkeypatch):
    """Start without a loaded model and count how often it is loaded."""
    count = []
    original = classifier.load_discriminator
    monkeypatch.setattr(detection_service, "_detector", None)
    monkeypatch.setattr(
        classifier, "load_discriminator", lambda path: count.append(path) or original(path)
    )
    return count


@pytest.fixture
def fixed_answer(monkeypatch):
    """Make the detector give a chosen answer. Negative means Stego."""

    def choose(logit):
        model = lambda images: torch.tensor([[logit]])  # noqa: E731
        model.eval = lambda: None
        monkeypatch.setattr(detection_service, "_detector", (model, torch.device("cpu")))

    return choose


def test_same_answer_as_the_team_code(client, users, photos):  # noqa: F811
    number = prepare(client, users.a).json()["message_id"]
    answer = client.post(f"/api/detection/predict/{number}", headers=users.a).json()

    model, _ = classifier.load_discriminator()
    expected = classifier.predict(model, preprocess_image(saved_files()[0]))[0]
    assert answer["label"] == expected["predicted_class"].lower()
    assert answer["cover_probability"] == pytest.approx(expected["cover_probability"], abs=1e-6)
    assert answer["stego_probability"] == pytest.approx(expected["stego_probability"], abs=1e-6)
    assert answer["probability"] == max(answer["cover_probability"], answer["stego_probability"])
    assert "is_mock" not in answer


def test_the_answer_depends_on_the_image():
    flat = io.BytesIO()
    Image.new("RGB", (256, 256), (200, 30, 90)).save(flat, format="PNG")
    first = detection_service.predict(picture())["cover_probability"]
    assert first != detection_service.predict(flat.getvalue())["cover_probability"]


@pytest.mark.parametrize(("logit", "label"), [(1.5, "cover"), (0.0, "cover"), (-1.5, "stego")])
def test_label_and_percentages(fixed_answer, logit, label):
    fixed_answer(logit)
    answer = detection_service.predict(picture())
    assert answer["label"] == label
    assert answer["probability"] == answer[f"{label}_probability"] >= 0.5
    assert answer["cover_probability"] + answer["stego_probability"] == pytest.approx(1)


def test_model_is_loaded_only_once(loads):
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _: detection_service.predict(picture()), range(8)))
    assert len(loads) == 1
    first = answers[0]["cover_probability"]
    assert [answer["cover_probability"] for answer in answers] == pytest.approx([first] * 8)


def test_server_loads_the_models_when_it_starts(engine, loads, reference_photos):
    from main import app

    with TestClient(app) as running:
        assert len(loads) == 2  # the detector, and SHAP's own copy
        assert running.get("/health").status_code == 200
    assert len(loads) == 2


def test_without_reference_photos_only_shap_stops(
    engine, users, photos, reference_photos, monkeypatch  # noqa: F811
):
    from main import app

    (reference_photos / "photo_0.png").unlink()
    with TestClient(app) as running:
        number = prepare(running, users.a).json()["message_id"]
        answer = running.post(f"/api/explain/shap/{number}", headers=users.a)
        assert answer.status_code == 503
        assert "reference photos are not available" in answer.json()["detail"]
        detected = running.post(f"/api/detection/predict/{number}", headers=users.a)
        assert detected.status_code == 200
        assert deliver(running, users.a, number).status_code == 200


def test_message_can_be_sent_while_shap_is_working(client, users, photos, monkeypatch):  # noqa: F811
    number = prepare(client, users.a).json()["message_id"]
    codes = []

    def slow(png):
        codes.append(deliver(client, users.a, number).status_code)
        raise shap_service.ExplanationError

    monkeypatch.setattr(shap_service, "explain", slow)
    answer = client.post(f"/api/explain/shap/{number}", headers=users.a)
    assert codes == [200]
    assert (answer.status_code, "still send" in answer.json()["detail"]) == (503, True)


def test_stego_result_is_shown_and_can_still_be_sent_or_regenerated(
    client, users, photos, fixed_answer  # noqa: F811
):
    fixed_answer(-2.0)
    first = prepare(client, users.a).json()["message_id"]
    answer = client.post(f"/api/detection/predict/{first}", headers=users.a)
    assert (answer.status_code, answer.json()["label"]) == (200, "stego")
    second = prepare(client, users.a, replace_message_id=first)
    assert second.status_code == 201
    number = second.json()["message_id"]
    assert client.post(f"/api/detection/predict/{number}", headers=users.a).json()["label"] == "stego"
    assert deliver(client, users.a, number).status_code == 200
    assert [item["id"] for item in inbox(client, users.b)] == [number]


def test_16_bit_upload_is_refused_clearly(client, users):  # noqa: F811
    file = io.BytesIO()
    Image.fromarray(np.full((256, 256), 40000, dtype=np.uint16)).save(file, format="PNG")
    answer = client.post(
        "/api/detection/predict", files={"image": ("image.png", file.getvalue())}, headers=users.a
    )
    assert (answer.status_code, answer.json()["detail"]) == (422, "Only 8-bit images are supported.")

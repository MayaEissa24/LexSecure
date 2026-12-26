"""
Unit tests for the Detection module.

These tests use small dummy images made in the test itself. They check that
the code behaves correctly. They say NOTHING about how accurate the detector
is: see test_detection_evaluation.py for the real dataset.
"""

import math

import numpy as np
import pytest
import torch
from PIL import Image
from torch import nn

from ai_models.detection import evaluate
from ai_models.detection.classifier import (
    CHECKPOINT_PATH,
    CLASS_NAMES,
    COVER_LABEL,
    STEGO_LABEL,
    CoverProbabilityModel,
    load_discriminator,
    predict,
)
from ai_models.detection.preprocessing import IMAGE_SIZE, preprocess_image
from ai_models.gan.dataset import build_transform
from ai_models.gan.losses import discriminator_loss


class FixedLogits(nn.Module):
    """A stand-in model that returns logits chosen by the test."""

    def __init__(self, logits):
        super().__init__()
        self.logits = torch.tensor(logits).reshape(-1, 1)

    def forward(self, images):
        return self.logits


def dummy_batch(count, size=64):
    generator = torch.Generator().manual_seed(0)
    return torch.rand(count, 3, size, size, generator=generator) * 2 - 1


def dummy_photo(width=320, height=280):
    pixels = np.random.default_rng(0).integers(
        0, 256, (height, width, 3), dtype=np.uint8
    )
    return Image.fromarray(pixels)


@pytest.fixture(scope="module")
def detector():
    """The real trained model. Also proves no test changes the checkpoint."""
    before = evaluate.file_sha256(CHECKPOINT_PATH)
    model, device = load_discriminator()
    yield model, device
    assert evaluate.file_sha256(CHECKPOINT_PATH) == before


# 1. Checkpoint loading

def test_checkpoint_loads_exact_weights_in_eval_mode(detector):
    model, _ = detector
    saved = torch.load(CHECKPOINT_PATH, map_location="cpu", weights_only=True)

    assert not model.training
    loaded = model.state_dict()
    assert loaded.keys() == saved["discriminator"].keys()
    for name, weights in saved["discriminator"].items():
        assert torch.equal(loaded[name].cpu(), weights), name


def test_missing_checkpoint_is_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_discriminator(tmp_path / "missing.pt")


@pytest.mark.parametrize("missing_key", ["config", "discriminator"])
def test_incomplete_checkpoint_is_rejected(tmp_path, missing_key):
    content = {"config": {"hidden_size": 32}, "discriminator": {}}
    del content[missing_key]
    torch.save(content, tmp_path / "incomplete.pt")

    with pytest.raises(KeyError, match=missing_key):
        load_discriminator(tmp_path / "incomplete.pt")


def test_checkpoint_of_another_size_is_rejected(tmp_path, detector):
    content = {
        "config": {"hidden_size": 16},
        "discriminator": detector[0].state_dict(),
    }
    torch.save(content, tmp_path / "wrong_size.pt")

    with pytest.raises(RuntimeError, match="size mismatch"):
        load_discriminator(tmp_path / "wrong_size.pt")


# 2. Architecture

def test_architecture(detector):
    model, _ = detector
    convs = [m for m in model.modules() if isinstance(m, nn.Conv2d)]

    assert [(c.in_channels, c.out_channels, c.stride[0]) for c in convs] == [
        (3, 32, 1), (32, 64, 2), (64, 128, 2), (128, 128, 2),
    ]
    assert isinstance(model.pool, nn.AdaptiveAvgPool2d)
    assert model.pool.output_size == 1
    assert (model.classifier.in_features, model.classifier.out_features) == (128, 1)


# 3. Labels

def test_labels_match_the_training_loss():
    assert CLASS_NAMES == {1: "Cover", 0: "Stego"}

    high, low = torch.full((4, 1), 10.0), torch.full((4, 1), -10.0)
    # Training is happy when covers score high and stegos score low.
    assert discriminator_loss(high, low) < 0.001
    assert discriminator_loss(low, high) > 10


# 4-6. Dimensions, RGB conversion, normalization

@pytest.mark.parametrize("size", [(320, 280), (280, 320), (256, 256), (40, 30)])
def test_every_image_becomes_256x256(tmp_path, size):
    dummy_photo(*size).save(tmp_path / "image.png")
    tensor = preprocess_image(tmp_path / "image.png")

    assert tensor.shape == (1, 3, IMAGE_SIZE, IMAGE_SIZE)
    assert tensor.dtype == torch.float32


@pytest.mark.parametrize("mode", ["L", "RGBA", "P", "CMYK"])
def test_other_colour_modes_become_rgb(tmp_path, mode):
    path = tmp_path / ("image.tif" if mode == "CMYK" else "image.png")
    dummy_photo().convert(mode).save(path)

    assert preprocess_image(path).shape == (1, 3, IMAGE_SIZE, IMAGE_SIZE)


def test_channel_order_and_normalization(tmp_path):
    Image.new("RGB", (256, 256), (255, 0, 51)).save(tmp_path / "color.png")
    tensor = preprocess_image(tmp_path / "color.png")[0]

    # 255 -> 1, 0 -> -1, 51 -> -0.6 (value / 255 * 2 - 1), in R, G, B order.
    for channel, expected in enumerate([1.0, -1.0, -0.6]):
        assert torch.allclose(
            tensor[channel], torch.tensor(expected), atol=1e-6
        )


def test_preprocessing_matches_the_gan_evaluation_pipeline(tmp_path):
    photo = dummy_photo()
    photo.save(tmp_path / "image.png")

    expected = build_transform(train=False)(photo)
    assert torch.equal(preprocess_image(tmp_path / "image.png")[0], expected)


# 7-8. Batch and single-image inference

def test_batch_gives_the_same_answers_as_single_images(detector):
    model, device = detector
    images = dummy_batch(5).to(device)

    batch = predict(model, images)
    singles = [predict(model, image.unsqueeze(0))[0] for image in images]

    assert len(batch) == 5
    for together, alone in zip(batch, singles):
        assert together["predicted_label"] == alone["predicted_label"]
        assert together["cover_probability"] == pytest.approx(
            alone["cover_probability"], abs=1e-5
        )


def test_single_image_from_file_to_prediction(tmp_path, detector):
    model, device = detector
    dummy_photo().save(tmp_path / "image.png")

    results = predict(model, preprocess_image(tmp_path / "image.png").to(device))

    assert len(results) == 1
    assert set(results[0]) == {
        "predicted_class", "predicted_label",
        "cover_probability", "stego_probability",
    }


# 9-10. CPU and GPU

def test_works_on_cpu_when_there_is_no_gpu(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    model, device = load_discriminator()

    assert device.type == "cpu"
    assert len(predict(model, dummy_batch(1))) == 1


@pytest.mark.skipif(not torch.cuda.is_available(), reason="no GPU on this computer")
def test_gpu_gives_the_same_answers_as_cpu(monkeypatch):
    images = dummy_batch(2)
    gpu_model, device = load_discriminator()
    assert device.type == "cuda"
    gpu = predict(gpu_model, images.to(device))

    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    cpu = predict(load_discriminator()[0], images)

    for on_gpu, on_cpu in zip(gpu, cpu):
        assert on_gpu["cover_probability"] == pytest.approx(
            on_cpu["cover_probability"], abs=1e-4
        )


# 11. Probabilities

def test_probabilities_and_decision_rule():
    logits = [2.0, -2.0, 0.0]
    results = predict(FixedLogits(logits), dummy_batch(3))

    # A logit of exactly 0 is a probability of 0.5, which counts as Cover.
    assert [r["predicted_class"] for r in results] == ["Cover", "Stego", "Cover"]
    for logit, result in zip(logits, results):
        expected = 1 / (1 + math.exp(-logit))
        assert result["cover_probability"] == pytest.approx(expected, abs=1e-6)
        assert result["stego_probability"] == pytest.approx(1 - expected, abs=1e-6)


def test_shap_wrapper_returns_the_same_probability_as_predict(detector):
    model, device = detector
    images = dummy_batch(3).to(device)

    with torch.no_grad():
        wrapped = CoverProbabilityModel(model)(images).squeeze(1).tolist()

    expected = [r["cover_probability"] for r in predict(model, images)]
    assert wrapped == pytest.approx(expected, abs=1e-6)


# 12. SHAP

def test_shap_values_add_up_to_the_prediction(detector):
    shap = pytest.importorskip("shap")
    from ai_models.detection.explain_shap import explain_image

    discriminator, device = detector
    model = CoverProbabilityModel(discriminator).eval()
    images = dummy_batch(4).to(device)
    background, image = images[:3], images[3:]

    values = explain_image(shap.DeepExplainer(model, background), image)

    with torch.no_grad():
        change = (model(image) - model(background).mean()).item()
    assert values.shape == (3, 64, 64)
    assert values.sum() == pytest.approx(change, abs=0.01)


# 13. Metrics, compared with an example worked out by hand

def test_metrics_match_a_hand_calculated_example():
    # 4 stegos: 3 caught, 1 missed. 4 covers: 2 right, 2 wrongly flagged.
    labels = np.array([STEGO_LABEL] * 4 + [COVER_LABEL] * 4)
    logits = np.array([-4.0, -3.0, -1.0, 2.0, -2.0, -0.5, 1.0, 3.0])

    _, metrics, _ = evaluate.compute_metrics(labels, logits)

    assert metrics["confusion_matrix"] == {
        "stego_predicted_stego": 3, "stego_predicted_cover": 1,
        "cover_predicted_stego": 2, "cover_predicted_cover": 2,
    }
    assert metrics["accuracy"] == pytest.approx(5 / 8)
    assert metrics["precision_stego"] == pytest.approx(3 / 5)
    assert metrics["recall_stego"] == pytest.approx(3 / 4)
    assert metrics["f1_stego"] == pytest.approx(2 / 3)
    # In 12 of the 16 stego/cover pairs the stego has the lower logit.
    assert metrics["roc_auc"] == pytest.approx(12 / 16)


# 14. Missing or corrupted images

def test_missing_image_is_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        preprocess_image(tmp_path / "missing.png")


def test_folder_instead_of_image_is_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        preprocess_image(tmp_path)


@pytest.mark.parametrize("kind", ["empty", "text", "truncated"])
def test_corrupted_image_is_rejected(tmp_path, kind):
    path = tmp_path / "image.jpg"
    dummy_photo().save(path)
    data = path.read_bytes()
    path.write_bytes({
        "empty": b"", "text": b"not an image", "truncated": data[:len(data) // 2],
    }[kind])

    with pytest.raises(OSError):
        preprocess_image(path)


# 15. Invalid input

def test_16_bit_image_is_rejected(tmp_path):
    # Converting 16-bit to RGB turns almost every pixel white.
    pixels = np.full((300, 300), 40000, dtype=np.uint16)
    Image.fromarray(pixels).save(tmp_path / "image.png")

    with pytest.raises(ValueError, match="8-bit"):
        preprocess_image(tmp_path / "image.png")


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf")])
def test_nan_and_infinite_pixels_are_rejected(detector, bad_value):
    model, device = detector
    images = dummy_batch(1).to(device)
    images[0, 0, 0, 0] = bad_value

    with pytest.raises(ValueError, match="NaN or infinite"):
        predict(model, images)


def test_unnormalized_image_is_rejected(detector):
    model, device = detector
    images = (dummy_batch(1) + 1) * 127.5  # still 0-255

    with pytest.raises(ValueError, match="normalized"):
        predict(model, images.to(device))


@pytest.mark.parametrize("shape", [(3, 64, 64), (1, 1, 64, 64), (1, 4, 64, 64)])
def test_wrong_tensor_shape_is_rejected(detector, shape):
    model, device = detector

    with pytest.raises(ValueError, match="shape"):
        predict(model, torch.zeros(shape, device=device))


# Safety checks inside evaluate.py, using a tiny made-up dataset

@pytest.fixture
def tiny_dataset(tmp_path, monkeypatch):
    covers, stegos = tmp_path / "cover_images", tmp_path / "eval_stego_v3"
    covers.mkdir()
    stegos.mkdir()
    for name in ("a", "b"):
        dummy_photo(256, 256).save(covers / f"{name}.png")
        dummy_photo(256, 256).save(stegos / f"{name}.png")
    (tmp_path / "test.txt").write_text("a.png\nb.png")
    (tmp_path / "train.txt").write_text("c.png")
    (tmp_path / "val.txt").write_text("d.png")

    monkeypatch.setattr(evaluate, "DATA_DIR", tmp_path)
    monkeypatch.setattr(evaluate, "COVER_DIR", covers)
    monkeypatch.setattr(evaluate, "STEGO_DIR", stegos)
    return tmp_path


def test_pairs_are_matched_by_name(tiny_dataset):
    pairs = evaluate.find_pairs()
    assert [(c.name, s.name) for c, s in pairs] == [
        ("a.png", "a.png"), ("b.png", "b.png"),
    ]


def test_missing_stego_stops_the_evaluation(tiny_dataset):
    (tiny_dataset / "eval_stego_v3" / "b.png").unlink()
    with pytest.raises(ValueError, match="Missing stego"):
        evaluate.find_pairs()


def test_missing_cover_stops_the_evaluation(tiny_dataset):
    (tiny_dataset / "cover_images" / "b.png").unlink()
    with pytest.raises(FileNotFoundError):
        evaluate.find_pairs()


@pytest.mark.parametrize("split", ["train", "val"])
def test_data_leakage_stops_the_evaluation(tiny_dataset, split):
    (tiny_dataset / f"{split}.txt").write_text("a.png")
    with pytest.raises(ValueError, match="leakage"):
        evaluate.find_pairs()


def test_stego_identical_to_its_cover_is_rejected(tiny_dataset):
    with pytest.raises(ValueError, match="identical"):
        evaluate.load_images(evaluate.find_pairs())


def test_stego_of_another_image_is_rejected(tiny_dataset):
    Image.new("RGB", (256, 256)).save(tiny_dataset / "eval_stego_v3" / "a.png")
    with pytest.raises(ValueError, match="does not look like its cover"):
        evaluate.load_images(evaluate.find_pairs())


def test_stego_of_the_wrong_size_is_rejected(tiny_dataset):
    dummy_photo(300, 300).save(tiny_dataset / "eval_stego_v3" / "a.png")
    with pytest.raises(ValueError, match="Unexpected stego format"):
        evaluate.load_images(evaluate.find_pairs())

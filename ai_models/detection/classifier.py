
from pathlib import Path

import torch
from torch import nn

from ai_models.gan.discriminator import Discriminator


CHECKPOINT_PATH = Path(
    "ai_models/gan/checkpoints/v3/best.pt"
)

IMAGE_SIZE = 128

COVER_LABEL = 1
STEGO_LABEL = 0

CLASS_NAMES = {
    COVER_LABEL: "Cover",
    STEGO_LABEL: "Stego",
}


def get_device():
    return torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )


def load_discriminator(checkpoint_path=CHECKPOINT_PATH):
    checkpoint_path = Path(checkpoint_path)

    if not checkpoint_path.exists():
        raise FileNotFoundError(
            f"Checkpoint not found: {checkpoint_path}"
        )

    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=True
    )

    if "config" not in checkpoint:
        raise KeyError("Checkpoint is missing 'config'.")

    if "discriminator" not in checkpoint:
        raise KeyError("Checkpoint is missing 'discriminator'.")

    config = checkpoint["config"]

    hidden_size = config["hidden_size"]

    model = Discriminator(hidden_size=hidden_size)

    model.load_state_dict(checkpoint["discriminator"])

    device = get_device()

    model = model.to(device)
    model.eval()

    epoch = checkpoint.get("epoch", None)

    print("Discriminator loaded successfully.")
    print(f"Checkpoint: {checkpoint_path}")
    print(f"Hidden size: {hidden_size}")
    print(f"Training epoch: {epoch}")
    print(f"Device: {device}")

    return model, device


class CoverProbabilityModel(nn.Module):
    """
    Returns the probability that an image is Cover.

    Cover = 1
    Stego = 0
    """

    def __init__(self, discriminator):
        super().__init__()
        self.discriminator = discriminator

    def forward(self, images):
        logits = self.discriminator(images)

        cover_probability = torch.sigmoid(logits)

        return cover_probability


def check_images(images):
    """Reject input that would give an error or a meaningless prediction."""
    if images.ndim != 4 or images.shape[1] != 3:
        raise ValueError(
            "Expected shape (batch, 3, height, width), "
            f"got {tuple(images.shape)}."
        )

    if not torch.isfinite(images).all():
        raise ValueError("Images contain NaN or infinite values.")

    if (images.abs() > 1.001).any():
        raise ValueError(
            "Images must be normalized to [-1, 1]. Use preprocess_image()."
        )


def predict(model, images):
    check_images(images)
    model.eval()

    with torch.no_grad():
        logits = model(images)

        cover_probability = torch.sigmoid(logits)
        stego_probability = 1.0 - cover_probability

        predictions = (
            logits >= 0
        ).long().squeeze(1)

    results = []

    for index in range(len(predictions)):
        predicted_label = predictions[index].item()

        results.append({
            "predicted_class": CLASS_NAMES[predicted_label],
            "predicted_label": predicted_label,
            "cover_probability": cover_probability[index].item(),
            "stego_probability": stego_probability[index].item()
        })

    return results


def self_test():
    discriminator, device = load_discriminator()

    shap_model = CoverProbabilityModel(discriminator)

    dummy_images = torch.randn(
        2, 3, IMAGE_SIZE, IMAGE_SIZE,
        device=device
    ).clamp(-1, 1)

    probabilities = shap_model(dummy_images)

    assert probabilities.shape == (2, 1)

    assert torch.all(probabilities >= 0)
    assert torch.all(probabilities <= 1)

    results = predict(discriminator, dummy_images)

    print("\nSelf-test passed!")
    print("Output shape:", tuple(probabilities.shape))
    print("Predictions:", results)


if __name__ == "__main__":
    self_test()

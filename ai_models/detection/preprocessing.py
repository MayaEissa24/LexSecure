
from pathlib import Path

import torch
from PIL import Image
from torchvision import transforms


IMAGE_SIZE = 256

def build_preprocessing():
    return transforms.Compose([
        transforms.Resize(IMAGE_SIZE),
        transforms.CenterCrop(IMAGE_SIZE),
        transforms.ToTensor(),
        transforms.Normalize(
            (0.5, 0.5, 0.5),
            (0.5, 0.5, 0.5)
        ),
    ])


def preprocess_image(image_path):
    image_path = Path(image_path)

    if not image_path.is_file():
        raise FileNotFoundError(f"Image not found: {image_path}")

    with Image.open(image_path) as source:
        # Converting 16-bit or 32-bit pixels to RGB would silently clip them.
        if source.mode.startswith(("I", "F")):
            raise ValueError(
                f"Only 8-bit images are supported, got mode {source.mode}: "
                f"{image_path}"
            )
        image = source.convert("RGB")

    transform = build_preprocessing()
    image_tensor = transform(image)

    return image_tensor.unsqueeze(0)


if __name__ == "__main__":

    test_image = "datasets/gan/COCO/cover_images/000000000139.jpg"

    tensor = preprocess_image(test_image)

    print("\nPreprocessing test passed!")
    print("Image:", test_image)
    print("Shape:", tuple(tensor.shape))
    print("Minimum:", tensor.min().item())
    print("Maximum:", tensor.max().item())

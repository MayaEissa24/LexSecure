from pathlib import Path

import torch
from torchvision.utils import save_image

from ai_models.gan.dataset import DATA_DIR, IMAGE_SIZE, get_dataloaders


def test_dataset():
    print("Loading dataset...")

    train_loader, val_loader, test_loader = get_dataloaders(
        batch_size=8,
        num_workers=0
    )

    print("\nDataset sizes:")
    print("Train:", len(train_loader.dataset))
    print("Validation:", len(val_loader.dataset))
    print("Test:", len(test_loader.dataset))

    images = next(iter(train_loader))

    print("\nBatch information:")
    print("Shape:", images.shape)
    print("Data type:", images.dtype)
    print("Minimum value:", images.min().item())
    print("Maximum value:", images.max().item())

    assert images.shape == (8, 3, IMAGE_SIZE, IMAGE_SIZE), "Incorrect image shape!"
    assert images.dtype == torch.float32, "Incorrect data type!"
    assert images.min() >= -1.0, "Values below -1!"
    assert images.max() <= 1.0, "Values above 1!"

    print("\nAll dataset checks passed!")

    preview_path = Path(DATA_DIR) / "dataset_preview.png"

    # Convert from [-1, 1] back to [0, 1] so the picture looks normal
    preview_images = (images + 1) / 2

    save_image(preview_images, preview_path, nrow=4)

    print("\nPreview saved at:", preview_path)


if __name__ == "__main__":
    test_dataset()
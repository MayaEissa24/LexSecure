
from pathlib import Path

from PIL import Image
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

DATA_DIR = Path("datasets/gan/COCO")
IMAGE_SIZE = 128


def build_transform(train):
    steps = [transforms.Resize(IMAGE_SIZE)]

    if train:
        steps += [
            transforms.RandomCrop(IMAGE_SIZE),
            transforms.RandomHorizontalFlip()
        ]
    else:
        steps += [transforms.CenterCrop(IMAGE_SIZE)]

    steps += [
        transforms.ToTensor(),
        transforms.Normalize(
            (0.5, 0.5, 0.5),
            (0.5, 0.5, 0.5)
        ),
    ]

    return transforms.Compose(steps)


class CoverImageDataset(Dataset):

    def __init__(self, split, data_dir=DATA_DIR):
        self.image_dir = Path(data_dir) / "cover_images"

        list_file = Path(data_dir) / f"{split}.txt"

        self.names = list_file.read_text(
            encoding="utf-8"
        ).split()

        self.transform = build_transform(
            train=(split == "train")
        )

    def __len__(self):
        return len(self.names)

    def __getitem__(self, index):
        path = self.image_dir / self.names[index]

        image = Image.open(path).convert("RGB")

        return self.transform(image)


# This function must be outside the class
def get_dataloaders(batch_size=8, num_workers=0):

    train_set = CoverImageDataset("train")
    val_set = CoverImageDataset("val")
    test_set = CoverImageDataset("test")

    train_loader = DataLoader(
        train_set,
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers
    )

    val_loader = DataLoader(
        val_set,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers
    )

    test_loader = DataLoader(
        test_set,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers
    )

    return train_loader, val_loader, test_loader

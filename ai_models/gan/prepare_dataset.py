import random
import zipfile
from pathlib import Path

from PIL import Image

ZIP_PATH = Path("datasets/gan/COCO/val2017.zip")
COVER_DIR = Path("datasets/gan/COCO/cover_images")
NUM_IMAGES = 500
MIN_SIZE = 256
SEED = 42
TRAIN_FRAC = 0.70
VAL_FRAC = 0.15


def is_good_cover(image_file):
    with Image.open(image_file) as img:
        width, height = img.size
        return img.mode == "RGB" and min(width, height) >= MIN_SIZE


def select_images(zip_file):
    names = [n for n in zip_file.namelist() if n.lower().endswith(".jpg")]
    names.sort()
    random.seed(SEED)
    random.shuffle(names)

    selected = []
    skipped = 0
    for name in names:
        with zip_file.open(name) as f:
            if is_good_cover(f):
                selected.append(name)
            else:
                skipped += 1
        if len(selected) == NUM_IMAGES:
            break
    return selected, skipped


def extract_images(zip_file, names):
    COVER_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    for name in names:
        target = COVER_DIR / Path(name).name
        with zip_file.open(name) as src, open(target, "wb") as dst:
            dst.write(src.read())
        files.append(target.name)
    return files


def split_files(files):
    files = sorted(files)
    random.seed(SEED)
    random.shuffle(files)
    n_train = int(len(files) * TRAIN_FRAC)
    n_val = int(len(files) * VAL_FRAC)
    train = files[:n_train]
    val = files[n_train:n_train + n_val]
    test = files[n_train + n_val:]
    return train, val, test


def save_list(names, filename):
    path = COVER_DIR.parent / filename
    path.write_text("\n".join(names), encoding="utf-8")


if __name__ == "__main__":
    with zipfile.ZipFile(ZIP_PATH) as zf:
        selected, skipped = select_images(zf)
        print("Selected:", len(selected), "| skipped:", skipped)
        files = extract_images(zf, selected)

    train, val, test = split_files(files)
    save_list(train, "train.txt")
    save_list(val, "val.txt")
    save_list(test, "test.txt")
    print("Extracted images:", len(files))
    print("Train / val / test:", len(train), len(val), len(test))
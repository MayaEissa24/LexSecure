import argparse
import random
import zipfile
from pathlib import Path

from PIL import Image

ZIP_PATH = Path("datasets/gan/COCO/val2017.zip")
COVER_DIR = Path("datasets/gan/COCO/cover_images")
LIST_DIR = COVER_DIR.parent
MIN_SIZE = 256
SEED = 42
TRAIN_FRAC = 0.70
VAL_FRAC = 0.15


def is_good_cover(image_file):
    with Image.open(image_file) as img:
        width, height = img.size
        return img.mode == "RGB" and min(width, height) >= MIN_SIZE


def read_list(filename):
    path = LIST_DIR / filename
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").split()


def save_list(names, filename):
    path = LIST_DIR / filename
    path.write_text("\n".join(names), encoding="utf-8")


def select_images(zip_file, count, exclude):
    names = [n for n in zip_file.namelist() if n.lower().endswith(".jpg")]
    names.sort()
    random.seed(SEED)
    random.shuffle(names)

    selected = []
    skipped = 0
    for name in names:
        if Path(name).name in exclude:
            continue
        with zip_file.open(name) as f:
            if is_good_cover(f):
                selected.append(name)
            else:
                skipped += 1
        if len(selected) == count:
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


def add_holdout(count):
    if (LIST_DIR / "holdout.txt").exists():
        print("holdout.txt already exists. Not changing it.")
        return

    existing = read_list("train.txt") + read_list("val.txt") + read_list("test.txt")
    with zipfile.ZipFile(ZIP_PATH) as zf:
        selected, skipped = select_images(zf, count, set(existing))
        files = extract_images(zf, selected)

    assert not set(files) & set(existing), "A holdout image is also in train/val/test!"
    save_list(files, "holdout.txt")
    print(f"Holdout: {len(files)} new images | skipped (not RGB or too small): {skipped}")


def parse_args():
    parser = argparse.ArgumentParser(description="Prepare or extend the COCO cover image set")
    parser.add_argument("--total", type=int, default=500, help="total number of train/val/test images wanted")
    parser.add_argument("--holdout", type=int, default=0, help="create holdout.txt with this many new images")
    return parser.parse_args()


def main():
    args = parse_args()

    if args.holdout:
        add_holdout(args.holdout)
        return

    train = read_list("train.txt")
    val = read_list("val.txt")
    test = read_list("test.txt")
    existing = train + val + test
    need = args.total - len(existing)

    print(f"Existing images: {len(existing)} | wanted: {args.total}")
    if need <= 0:
        print("Nothing to add.")
        return

    with zipfile.ZipFile(ZIP_PATH) as zf:
        selected, skipped = select_images(zf, need, set(existing))
        files = extract_images(zf, selected)

    new_train, new_val, new_test = split_files(files)
    train += new_train
    val += new_val
    test += new_test

    everything = train + val + test
    assert len(everything) == len(set(everything)), "An image is in two lists!"

    save_list(train, "train.txt")
    save_list(val, "val.txt")
    save_list(test, "test.txt")

    print(f"Added: {len(files)} | skipped (not RGB or too small): {skipped}")
    print("Train / val / test:", len(train), len(val), len(test))


if __name__ == "__main__":
    main()
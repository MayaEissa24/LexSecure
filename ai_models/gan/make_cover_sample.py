import argparse
import math
import random
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

from ai_models.gan.dataset import DATA_DIR

OUTPUT_DIR = Path.home() / "Desktop" / "covers40"
SHEET_PATH = Path.home() / "Desktop" / "covers40_contact_sheet.png"
SEED = 7
THUMB = 160
LABEL_HEIGHT = 16
COLUMNS = 8


def pick_names(count, skip_ids):
    names = (Path(DATA_DIR) / "holdout.txt").read_text(encoding="utf-8").split()
    random.Random(SEED).shuffle(names)
    skip_names = {f"{image_id}.jpg" for image_id in skip_ids}
    missing = skip_names - set(names)
    if missing:
        print("Warning: not in holdout.txt, ignored:", ", ".join(sorted(missing)))
    return [name for name in names if name not in skip_names][:count]


def copy_originals(names):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for old_file in OUTPUT_DIR.glob("*.jpg"):
        old_file.unlink()
    for name in names:
        shutil.copy2(Path(DATA_DIR) / "cover_images" / name, OUTPUT_DIR / name)


def make_sheet(names):
    rows = math.ceil(len(names) / COLUMNS)
    cell_width = THUMB + 8
    cell_height = THUMB + LABEL_HEIGHT + 8
    sheet = Image.new("RGB", (COLUMNS * cell_width, rows * cell_height), "white")
    draw = ImageDraw.Draw(sheet)

    for index, name in enumerate(names):
        row, column = divmod(index, COLUMNS)
        x = column * cell_width + 4
        y = row * cell_height + 4
        with Image.open(Path(DATA_DIR) / "cover_images" / name) as raw:
            thumb = raw.convert("RGB")
            thumb.thumbnail((THUMB, THUMB))
            sheet.paste(thumb, (x, y))
        draw.text((x, y + THUMB + 2), Path(name).stem, fill="black")

    sheet.save(SHEET_PATH)


def main():
    parser = argparse.ArgumentParser(description="Pick random holdout photos for the app covers")
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--skip", nargs="*", default=[], help="image ids (the 12 digits) to leave out")
    args = parser.parse_args()

    names = pick_names(args.count, args.skip)
    copy_originals(names)
    make_sheet(names)

    print(f"Copied {len(names)} original photos to {OUTPUT_DIR}")
    print(f"Contact sheet: {SHEET_PATH}")
    if len(names) < args.count:
        print("Warning: not enough photos left in holdout.txt!")


if __name__ == "__main__":
    main()
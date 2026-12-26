"""
import_covers.py - Resize photos from a folder into assets/covers/.

Usage (from the repo root):
    python -m examples.import_covers ~/Downloads/maya_covers

Photos are shrunk to at most 1024 px, saved as JPG with neutral names
(cover_000.jpg, ...). Existing files in assets/covers/ are kept; numbering
continues after the highest existing cover_NNN.jpg.
"""

import sys
from pathlib import Path

from PIL import Image, ImageOps

DEST = Path("assets/covers")
EXTENSIONS = {".jpg", ".jpeg", ".png"}


def next_index():
    numbers = [int(p.stem.split("_")[1]) for p in DEST.glob("cover_*.jpg")
               if p.stem.split("_")[1].isdigit()]
    return max(numbers) + 1 if numbers else 0


def main(source):
    source = Path(source).expanduser()
    if not source.is_dir():
        print("Folder not found:", source)
        return
    DEST.mkdir(parents=True, exist_ok=True)

    index = next_index()
    copied = 0
    for f in sorted(source.rglob("*")):
        if f.suffix.lower() not in EXTENSIONS:
            continue
        try:
            img = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
            img.thumbnail((1024, 1024))
            img.save(DEST / f"cover_{index:03d}.jpg", quality=90)
            index += 1
            copied += 1
        except Exception as exc:
            print("skipped", f.name, type(exc).__name__)
    print(f"{copied} photos added to {DEST}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m examples.import_covers FOLDER")
    else:
        main(sys.argv[1])
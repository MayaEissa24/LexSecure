
from pathlib import Path
from collections import Counter
from PIL import Image

DATA_DIR = Path("datasets/gan/COCO")
IMAGE_DIR = DATA_DIR / "cover_images"

formats = Counter()
dimensions = Counter()
rgb_count = 0
errors = []

for path in IMAGE_DIR.rglob("*"):
    if not path.is_file():
        continue

    try:
        with Image.open(path) as img:
            formats[img.format] += 1
            dimensions[img.size] += 1

            if img.mode == "RGB":
                rgb_count += 1

    except Exception as e:
        errors.append((str(path), str(e)))

print("Dataset folder:", DATA_DIR)
print("Cover images:", sum(formats.values()))
print("RGB images:", rgb_count)

print("\nImage formats:")
for fmt, count in formats.items():
    print(fmt, ":", count)

print("\nImage dimensions:")
for size, count in dimensions.items():
    print(size, ":", count)

print("\nUnreadable files:", len(errors))

import io
import zipfile
from pathlib import Path

from PIL import Image

from ai_models.gan.dataset import DATA_DIR
from ai_models.gan.inference import prepare_cover

OUTPUT = Path.home() / "Desktop" / "approved_covers_holdout.zip"


def main():
    data_dir = Path(DATA_DIR)
    names = (data_dir / "holdout.txt").read_text(encoding="utf-8").split()

    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            with Image.open(data_dir / "cover_images" / name) as raw:
                cover = prepare_cover(raw)
            buffer = io.BytesIO()
            cover.save(buffer, format="PNG")
            archive.writestr(Path(name).stem + ".png", buffer.getvalue())

    size_mb = OUTPUT.stat().st_size / 1024 / 1024
    print(f"Wrote {len(names)} PNG files (256x256) to {OUTPUT}")
    print(f"ZIP size: {size_mb:.1f} MB")


if __name__ == "__main__":
    main()
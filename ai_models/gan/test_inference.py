import io
from pathlib import Path

import numpy as np
from PIL import Image

from ai_models.gan.dataset import DATA_DIR
from ai_models.gan.inference import (
    extract_bits,
    generate_stego_image,
    get_capacity_bits,
    get_image_size,
    get_model_info,
    prepare_cover,
)


def expect_error(function, *args):
    try:
        function(*args)
    except ValueError as error:
        print("  refused:", str(error)[:90])
        return
    raise AssertionError("Expected a ValueError!")


def test_inference():
    print("Model:", get_model_info())
    assert get_image_size() == (256, 256)
    capacity = get_capacity_bits()
    assert capacity % 8 == 0
    print("Image size:", get_image_size(), "| capacity:", capacity, "bits =", capacity // 8, "bytes")

    data_dir = Path(DATA_DIR)
    name = (data_dir / "test.txt").read_text(encoding="utf-8").split()[0]
    cover = prepare_cover(Image.open(data_dir / "cover_images" / name))
    assert cover.size == (256, 256) and cover.mode == "RGB"

    # Simulate the security module: bytes -> bits -> stego PNG -> bits -> bytes
    message = np.random.default_rng(0).integers(0, 256, capacity // 8, dtype=np.uint8)
    bits = np.unpackbits(message)
    stego, self_errors = generate_stego_image(cover, bits, return_bit_errors=True)

    buffer = io.BytesIO()
    stego.save(buffer, format="PNG")
    buffer.seek(0)
    reloaded = Image.open(buffer).convert("RGB")
    assert np.array_equal(np.array(reloaded), np.array(stego)), "PNG changed pixels!"

    received = extract_bits(reloaded)
    wrong_bits = int((received != bits).sum())
    wrong_bytes = int((np.packbits(received) != message).sum())
    print(f"Wrong bits after PNG round trip: {wrong_bits} (self-check said {self_errors})")
    print(f"Wrong bytes: {wrong_bytes} of {capacity // 8}")

    assert received.shape == (capacity,) and received.dtype == np.uint8
    assert wrong_bits == self_errors, "Self-check and real round trip disagree!"
    assert wrong_bits < capacity * 0.01, "More than 1% wrong bits!"

    # Determinism
    again = generate_stego_image(cover, bits)
    assert np.array_equal(np.array(again), np.array(stego)), "Output is not deterministic!"
    assert np.array_equal(extract_bits(reloaded), received), "Extraction is not deterministic!"

    # Bad inputs must be refused, never silently fixed
    print("Bad inputs:")
    expect_error(generate_stego_image, cover.resize((128, 128)), bits)
    expect_error(generate_stego_image, cover.convert("L"), bits)
    expect_error(generate_stego_image, cover, bits[:-1])
    expect_error(generate_stego_image, cover, bits * 2)
    expect_error(extract_bits, cover.resize((128, 128)))

    print("\nAll inference checks passed!")


if __name__ == "__main__":
    test_inference()
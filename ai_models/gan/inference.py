import os
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torchvision import transforms

from ai_models.gan.decoder import Decoder
from ai_models.gan.generator import Generator

IMAGE_SIZE = 256
PERMUTATION_SEED = 1234
WEIGHTS_ENV = "LEXSECURE_GAN_WEIGHTS"
DEFAULT_WEIGHTS = Path(__file__).resolve().parent / "export" / "lexsecure_gan.pt"
MASK64 = 0xFFFFFFFFFFFFFFFF

_cache = {}
_cover_transform = transforms.Compose(
    [transforms.Resize(IMAGE_SIZE), transforms.CenterCrop(IMAGE_SIZE)]
)


def make_permutation(size, seed):
    # Pure-Python shuffle (splitmix64 + Fisher-Yates): the same result on every
    # machine and every NumPy version. Both sender and receiver must get the
    # identical order, so we do not rely on a library's random generator.
    state = seed & MASK64
    order = list(range(size))
    for i in range(size - 1, 0, -1):
        state = (state + 0x9E3779B97F4A7C15) & MASK64
        z = state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        z = z ^ (z >> 31)
        j = z % (i + 1)
        order[i], order[j] = order[j], order[i]
    return np.array(order, dtype=np.int64)


def _load():
    if "models" in _cache:
        return _cache["models"]

    path = Path(os.environ.get(WEIGHTS_ENV, DEFAULT_WEIGHTS))
    if not path.exists():
        raise FileNotFoundError(
            f"GAN weights not found: {path}. Run export_model.py or set {WEIGHTS_ENV}."
        )

    state = torch.load(path, map_location="cpu", weights_only=True)
    config = state["config"]

    generator = Generator(config["data_depth"], config["hidden_size"])
    decoder = Decoder(
        config["data_depth"], config["decoder_hidden"], config["decoder_blocks"]
    )
    generator.load_state_dict(state["generator"])
    decoder.load_state_dict(state["decoder"])
    generator.eval()
    decoder.eval()

    capacity = config["data_depth"] * IMAGE_SIZE * IMAGE_SIZE
    permutation = make_permutation(capacity, PERMUTATION_SEED)
    info = {
        "version": state["version"],
        "source_epoch": state["source_epoch"],
        "capacity_bits": capacity,
    }
    _cache["models"] = (generator, decoder, config, permutation, info)
    return _cache["models"]


def get_image_size():
    return (IMAGE_SIZE, IMAGE_SIZE)


def get_capacity_bits():
    return _load()[4]["capacity_bits"]


def get_model_info():
    return dict(_load()[4])


def prepare_cover(image):
    if not isinstance(image, Image.Image):
        image = Image.fromarray(np.asarray(image))
    return _cover_transform(image.convert("RGB"))


def _to_pixels(image):
    if isinstance(image, Image.Image):
        if image.mode != "RGB":
            raise ValueError(f"image mode must be RGB, got {image.mode}; use prepare_cover()")
        pixels = np.array(image)
    else:
        pixels = np.asarray(image)
        if pixels.dtype != np.uint8:
            raise ValueError("image array must have dtype uint8")
        pixels = np.array(pixels, copy=True)

    if pixels.shape != (IMAGE_SIZE, IMAGE_SIZE, 3):
        raise ValueError(
            f"image must be {IMAGE_SIZE}x{IMAGE_SIZE} RGB, got array shape {pixels.shape}; "
            "use prepare_cover()"
        )
    return pixels


def _check_bits(payload_bits, capacity):
    bits = np.asarray(payload_bits)
    if bits.ndim != 1 or bits.size != capacity:
        raise ValueError(
            f"payload_bits must be a 1-D array of exactly {capacity} bits, got shape {bits.shape}"
        )
    if not np.isin(bits, (0, 1)).all():
        raise ValueError("payload_bits must contain only 0 and 1")
    return bits.astype(np.uint8)


@torch.no_grad()
def _decode(pixels):
    _, decoder, _, permutation, _ = _load()
    tensor = torch.from_numpy(pixels).permute(2, 0, 1).float() / 127.5 - 1
    logits = decoder(tensor.unsqueeze(0))
    grid_bits = (logits > 0).flatten().numpy().astype(np.uint8)
    bits = np.empty_like(grid_bits)
    bits[permutation] = grid_bits
    return bits


@torch.no_grad()
def generate_stego_image(cover, payload_bits, return_bit_errors=False):
    generator, _, config, permutation, info = _load()
    pixels = _to_pixels(cover)
    bits = _check_bits(payload_bits, info["capacity_bits"])

    grid = bits[permutation].astype(np.float32)
    payload = torch.from_numpy(grid).reshape(1, config["data_depth"], IMAGE_SIZE, IMAGE_SIZE)
    cover_tensor = (torch.from_numpy(pixels).permute(2, 0, 1).float() / 127.5 - 1).unsqueeze(0)

    stego_tensor = generator(cover_tensor, payload)
    levels = torch.round((stego_tensor + 1) * 127.5).clamp(0, 255).to(torch.uint8)
    stego_pixels = levels[0].permute(1, 2, 0).numpy().copy()
    image = Image.fromarray(stego_pixels)

    if not return_bit_errors:
        return image

    recovered = _decode(stego_pixels)
    return image, int((recovered != bits).sum())


def extract_bits(stego_image):
    return _decode(_to_pixels(stego_image))
import numpy as np
import torch
from torch import nn

from ai_models.gan.generator import conv_block


class Decoder(nn.Module):
    def __init__(self, data_depth=1, hidden_size=32, num_blocks=3):
        super().__init__()
        self.data_depth = data_depth

        blocks = [conv_block(3, hidden_size)]
        for _ in range(num_blocks - 1):
            blocks.append(conv_block(hidden_size, hidden_size))

        self.layers = nn.Sequential(
            *blocks,
            nn.Conv2d(hidden_size, data_depth, kernel_size=3, padding=1),
        )

    def forward(self, stego):
        return self.layers(stego)


def frame_size_bytes(data_depth, height, width):
    return data_depth * height * width // 8


def bytes_to_bits(data):
    array = np.unpackbits(np.frombuffer(data, dtype=np.uint8))
    return torch.from_numpy(array).float()


def bits_to_bytes(bits):
    array = bits.cpu().numpy().astype(np.uint8)
    return np.packbits(array).tobytes()


def bytes_to_payload(data, data_depth, height, width):
    expected = frame_size_bytes(data_depth, height, width)
    if len(data) != expected:
        raise ValueError(f"payload must be exactly {expected} bytes, got {len(data)}")
    return bytes_to_bits(data).reshape(1, data_depth, height, width)


def logits_to_bytes(logits):
    if logits.shape[0] != 1:
        raise ValueError("logits_to_bytes expects a single image (batch size 1)")
    bits = (logits > 0).flatten()
    return bits_to_bytes(bits)
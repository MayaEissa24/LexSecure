import torch
from torch import nn


def conv_block(in_channels, out_channels):
    return nn.Sequential(
        nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1),
        nn.LeakyReLU(0.2),
        nn.BatchNorm2d(out_channels),
    )


class Generator(nn.Module):
    def __init__(self, data_depth=1, hidden_size=32):
        super().__init__()
        self.data_depth = data_depth
        self.features = conv_block(3, hidden_size)
        self.mix = conv_block(hidden_size + data_depth, hidden_size)
        self.refine = conv_block(hidden_size, hidden_size)
        self.to_change = nn.Conv2d(hidden_size, 3, kernel_size=3, padding=1)

    def forward(self, cover, payload):
        expected = (cover.shape[0], self.data_depth, cover.shape[2], cover.shape[3])
        if tuple(payload.shape) != expected:
            raise ValueError(
                f"payload shape {tuple(payload.shape)} must be {expected}"
            )

        x = self.features(cover)
        x = torch.cat([x, payload], dim=1)
        x = self.mix(x)
        x = self.refine(x)
        change = self.to_change(x)
        stego = torch.clamp(cover + change, -1.0, 1.0)
        return stego
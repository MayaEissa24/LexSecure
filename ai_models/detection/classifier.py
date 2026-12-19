"""
ai_models/detection/classifier.py

LexSecure - Binary CNN classifier for image steganalysis.

Task
----
Decide whether an image is:
    0 -> Clean / Cover image   (no hidden data)
    1 -> Stego image           (contains hidden information)

Input
-----
A float tensor of shape (B, C, H, W):
    B    : batch size
    C    : 3 (RGB) -- default
    H, W : 256 x 256 during training (random crops).
           At inference any size >= 16 x 16 works (e.g. a full
           640 x 480 image), because the model uses global pooling.
Pixel values must be scaled to the range [0, 1].
Do NOT resize images before feeding them in (resizing destroys the
hidden signal); use cropping or padding instead.

Output
------
A float tensor of shape (B, 2) containing raw logits:
    output[:, 0] -> score for "Clean"
    output[:, 1] -> score for "Stego"
Apply softmax to turn logits into probabilities
(see StegoClassifier.predict_proba). Softmax is deliberately NOT
applied inside forward().

Notes
-----
- This file defines the model ONLY. Training lives elsewhere.
- Activations are non-inplace modules and every layer is a module,
  so gradient-based SHAP explainers can attach to the model.
"""

from typing import Optional, Tuple

import torch
import torch.nn as nn

# ----------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------
NUM_CLASSES: int = 2                              # Clean (0) vs Stego (1)
DEFAULT_IN_CHANNELS: int = 3                      # RGB images
DEFAULT_IMAGE_SIZE: Tuple[int, int] = (256, 256)  # training crop size
DEFAULT_DROPOUT: float = 0.5

CLASS_NAMES = {0: "clean", 1: "stego"}


# ----------------------------------------------------------------------
# Section 2: Building block
# ----------------------------------------------------------------------
class ConvBlock(nn.Module):
    """
    One reusable convolutional unit:

        Conv2d -> BatchNorm2d -> ReLU -> (optional) Pooling

    Parameters
    ----------
    in_channels : int
        Number of channels coming into the block.
    out_channels : int
        Number of feature maps the block produces.
    kernel_size : int
        Size of the convolution window (e.g. 3 means 3x3).
    pool : str or None
        "avg"    -> AvgPool2d(2): halves height and width.
        "global" -> AdaptiveAvgPool2d(1): squeezes each map to 1x1.
        None     -> no pooling (keeps full resolution).

    Shape
    -----
    Input  : (B, in_channels, H, W)
    Output : (B, out_channels, H, W)      if pool is None
             (B, out_channels, H/2, W/2)  if pool == "avg"
             (B, out_channels, 1, 1)      if pool == "global"
    """

    def __init__(
        self,
        in_channels: int,
        out_channels: int,
        kernel_size: int = 3,
        pool: Optional[str] = "avg",
    ) -> None:
        super().__init__()

        if pool not in (None, "avg", "global"):
            raise ValueError(f"pool must be None, 'avg' or 'global', got {pool!r}")

        # padding = kernel_size // 2 keeps height/width unchanged ("same" padding)
        self.conv = nn.Conv2d(
            in_channels,
            out_channels,
            kernel_size=kernel_size,
            padding=kernel_size // 2,
            bias=False,  # BatchNorm has its own bias, so this one is redundant
        )
        self.bn = nn.BatchNorm2d(out_channels)
        self.act = nn.ReLU(inplace=False)  # inplace=False -> SHAP-safe

        if pool == "avg":
            self.pool = nn.AvgPool2d(kernel_size=2, stride=2)
        elif pool == "global":
            self.pool = nn.AdaptiveAvgPool2d(1)
        else:
            self.pool = nn.Identity()  # "do nothing" layer

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.conv(x)
        x = self.bn(x)
        x = self.act(x)
        x = self.pool(x)
        return x


# ----------------------------------------------------------------------
# Section 3: Fixed high-pass filter
# ----------------------------------------------------------------------
class HighPassFilter(nn.Module):
    """
    Fixed (non-trainable) 5x5 high-pass filter applied to each colour
    channel separately.

    It removes smooth picture content and keeps the pixel-level "noise
    residual", which is where steganography leaves its traces. The
    kernel is the well-known "KV" kernel from steganalysis research.

    The output is multiplied by `scale` (default 255) so the residual is
    expressed in 8-bit pixel units. Without this, the values for a +/-1
    change would be around 0.004 and get lost against BatchNorm's epsilon.

    Shape
    -----
    Input  : (B, C, H, W)
    Output : (B, C, H, W)   (same size, thanks to padding=2)
    """

    KV_KERNEL = [
        [-1.0,  2.0,  -2.0,  2.0, -1.0],
        [ 2.0, -6.0,   8.0, -6.0,  2.0],
        [-2.0,  8.0, -12.0,  8.0, -2.0],
        [ 2.0, -6.0,   8.0, -6.0,  2.0],
        [-1.0,  2.0,  -2.0,  2.0, -1.0],
    ]

    def __init__(self, in_channels: int = DEFAULT_IN_CHANNELS, scale: float = 255.0) -> None:
        super().__init__()
        self.scale = scale

        # groups=in_channels -> each colour channel is filtered on its own
        self.conv = nn.Conv2d(
            in_channels,
            in_channels,
            kernel_size=5,
            padding=2,
            groups=in_channels,
            bias=False,
        )

        kernel = torch.tensor(self.KV_KERNEL) / 12.0           # (5, 5)
        kernel = kernel.view(1, 1, 5, 5).repeat(in_channels, 1, 1, 1)
        with torch.no_grad():
            self.conv.weight.copy_(kernel)

        # Freeze: this layer is never trained
        self.conv.weight.requires_grad_(False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.conv(x) * self.scale


# ----------------------------------------------------------------------
# Section 4 + 5: The classifier
# ----------------------------------------------------------------------
class StegoClassifier(nn.Module):
    """
    CNN that classifies an image as Clean (0) or Stego (1).

    Architecture
    ------------
        HighPassFilter                       (B, 3, H, W)
        ConvBlock 1  3->8,    5x5, no pool   (B, 8, H, W)
        ConvBlock 2  8->16,   3x3, avgpool   (B, 16, H/2, W/2)
        ConvBlock 3  16->32,  3x3, avgpool   (B, 32, H/4, W/4)
        ConvBlock 4  32->64,  3x3, avgpool   (B, 64, H/8, W/8)
        ConvBlock 5  64->128, 3x3, global    (B, 128, 1, 1)
        Flatten                              (B, 128)
        Linear 128->64, ReLU, Dropout        (B, 64)
        Linear 64->2                         (B, 2)  <- logits

    Parameters
    ----------
    in_channels : int
        Number of image channels (3 for RGB).
    num_classes : int
        Number of output classes (2: clean / stego).
    dropout : float
        Dropout probability in the classification head.

    Shape
    -----
    Input  : (B, in_channels, H, W), values in [0, 1]. Train on 256x256;
             any size >= 16x16 works at inference.
    Output : (B, num_classes) raw logits.
    """

    def __init__(
        self,
        in_channels: int = DEFAULT_IN_CHANNELS,
        num_classes: int = NUM_CLASSES,
        dropout: float = DEFAULT_DROPOUT,
    ) -> None:
        super().__init__()
        self.in_channels = in_channels
        self.num_classes = num_classes

        # --- Feature extractor ------------------------------------------
        self.high_pass = HighPassFilter(in_channels)
        self.features = nn.Sequential(
            ConvBlock(in_channels, 8, kernel_size=5, pool=None),
            ConvBlock(8, 16, kernel_size=3, pool="avg"),
            ConvBlock(16, 32, kernel_size=3, pool="avg"),
            ConvBlock(32, 64, kernel_size=3, pool="avg"),
            ConvBlock(64, 128, kernel_size=3, pool="global"),
        )

        # --- Classification head ----------------------------------------
        self.flatten = nn.Flatten()
        self.classifier = nn.Sequential(
            nn.Linear(128, 64),
            nn.ReLU(inplace=False),
            nn.Dropout(p=dropout),
            nn.Linear(64, num_classes),
        )

        self._init_weights()

    # ------------------------------------------------------------------
    def _init_weights(self) -> None:
        """Initialise trainable layers (the fixed high-pass filter is skipped)."""
        for module in self.modules():
            if module is self.high_pass.conv:
                continue
            if isinstance(module, nn.Conv2d):
                nn.init.kaiming_normal_(module.weight, mode="fan_out", nonlinearity="relu")
            elif isinstance(module, nn.BatchNorm2d):
                nn.init.ones_(module.weight)
                nn.init.zeros_(module.bias)
            elif isinstance(module, nn.Linear):
                nn.init.kaiming_normal_(module.weight, nonlinearity="relu")
                nn.init.zeros_(module.bias)

    # ------------------------------------------------------------------
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Return raw logits of shape (B, num_classes)."""
        x = self.high_pass(x)
        x = self.features(x)
        x = self.flatten(x)
        return self.classifier(x)

    # ------------------------------------------------------------------
    @torch.no_grad()
    def predict_proba(self, x: torch.Tensor) -> torch.Tensor:
        """
        Class probabilities, shape (B, num_classes). Rows sum to 1.
        Temporarily switches to eval mode (dropout off, BN uses running stats).
        """
        was_training = self.training
        self.eval()
        probs = torch.softmax(self(x), dim=1)
        if was_training:
            self.train()
        return probs

    @torch.no_grad()
    def predict(self, x: torch.Tensor) -> torch.Tensor:
        """Predicted class index per image, shape (B,): 0 = clean, 1 = stego."""
        return self.predict_proba(x).argmax(dim=1)


# ----------------------------------------------------------------------
# Section 6: Self-test
# ----------------------------------------------------------------------
def _self_test() -> None:
    torch.manual_seed(0)
    model = StegoClassifier()
    model.eval()

    # 1. Training-size input
    x = torch.rand(4, 3, 256, 256)
    out = model(x)
    assert out.shape == (4, 2), out.shape
    print("[OK] 256x256 input  ->", tuple(out.shape))

    # 2. Full 640x480 image (H=480, W=640)
    out = model(torch.rand(1, 3, 480, 640))
    assert out.shape == (1, 2), out.shape
    print("[OK] 480x640 input  ->", tuple(out.shape))

    # 3. High-pass filter is frozen
    assert not model.high_pass.conv.weight.requires_grad
    print("[OK] High-pass filter is frozen")

    # 4. Probabilities sum to 1 and predictions are valid classes
    probs = model.predict_proba(x)
    assert torch.allclose(probs.sum(dim=1), torch.ones(4), atol=1e-5)
    assert set(model.predict(x).tolist()) <= {0, 1}
    print("[OK] predict_proba / predict work")

    # 5. Gradients flow back to the input pixels (needed for SHAP)
    xg = torch.rand(2, 3, 256, 256, requires_grad=True)
    model(xg)[:, 1].sum().backward()
    assert xg.grad is not None and xg.grad.abs().sum() > 0
    print("[OK] Gradients reach input pixels (SHAP-compatible)")

    # 6. No in-place ReLUs
    for m in model.modules():
        if isinstance(m, nn.ReLU):
            assert m.inplace is False
    print("[OK] No in-place activations")

    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"\nTrainable parameters: {trainable:,}")
    print("All tests passed.")


if __name__ == "__main__":
    _self_test()
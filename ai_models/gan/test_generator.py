import torch

from ai_models.gan.dataset import get_dataloaders
from ai_models.gan.generator import Generator

DATA_DEPTH = 1


def test_generator():
    torch.manual_seed(0)

    train_loader, _, _ = get_dataloaders(batch_size=8)
    cover = next(iter(train_loader))
    batch, _, height, width = cover.shape

    generator = Generator(data_depth=DATA_DEPTH)
    generator.eval()

    payload_a = torch.randint(0, 2, (batch, DATA_DEPTH, height, width)).float()
    payload_b = torch.randint(0, 2, (batch, DATA_DEPTH, height, width)).float()

    with torch.no_grad():
        stego_a = generator(cover, payload_a)
        stego_b = generator(cover, payload_b)

    n_params = sum(p.numel() for p in generator.parameters())
    bits_per_image = DATA_DEPTH * height * width

    print("Cover shape:", tuple(cover.shape))
    print("Payload shape:", tuple(payload_a.shape))
    print("Stego shape:", tuple(stego_a.shape))
    print("Parameters:", n_params)
    print("Bits per image:", bits_per_image, "=", bits_per_image // 8, "bytes")
    print("Stego range:", stego_a.min().item(), "to", stego_a.max().item())
    print("Mean change (untrained):", (stego_a - cover).abs().mean().item())

    assert stego_a.shape == cover.shape, "Stego shape is wrong!"
    assert stego_a.min() >= -1.0 and stego_a.max() <= 1.0, "Stego out of range!"
    assert (stego_a - stego_b).abs().max() > 0, "Payload has no effect!"

    print("\nAll generator checks passed!")


if __name__ == "__main__":
    test_generator()
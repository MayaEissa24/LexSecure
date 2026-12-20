import time

import torch
from torch import nn

from ai_models.gan.dataset import get_dataloaders
from ai_models.gan.discriminator import Discriminator
from ai_models.gan.generator import Generator

BATCH_SIZE = 4
STEPS = 20


def make_stegos(generator, covers):
    batch, _, height, width = covers.shape
    payload = torch.randint(0, 2, (batch, 1, height, width)).float()
    with torch.no_grad():
        return generator(covers, payload)


def test_discriminator():
    torch.manual_seed(0)

    train_loader, val_loader, _ = get_dataloaders(batch_size=BATCH_SIZE)
    covers = next(iter(train_loader))
    val_covers = next(iter(val_loader))

    generator = Generator(data_depth=1)
    generator.eval()
    stegos = make_stegos(generator, covers)
    val_stegos = make_stegos(generator, val_covers)

    discriminator = Discriminator()
    n_params = sum(p.numel() for p in discriminator.parameters())

    with torch.no_grad():
        scores = discriminator(covers)

    print("Image shape:", tuple(covers.shape))
    print("Score shape:", tuple(scores.shape))
    print("Parameters:", n_params)
    print("Untrained scores on covers:", [round(s, 3) for s in scores.flatten().tolist()])

    assert scores.shape == (covers.shape[0], 1), "Score shape is wrong!"

    # Mini training: cover = real (label 1), stego = fake (label 0)
    loss_fn = nn.BCEWithLogitsLoss()
    optimizer = torch.optim.Adam(discriminator.parameters(), lr=1e-3)
    real_labels = torch.ones(BATCH_SIZE, 1)
    fake_labels = torch.zeros(BATCH_SIZE, 1)

    print("\nMini training:")
    losses = []
    start = time.time()
    for step in range(STEPS):
        loss = loss_fn(discriminator(covers), real_labels) + loss_fn(
            discriminator(stegos), fake_labels
        )
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        losses.append(loss.item())
        if step % 5 == 0 or step == STEPS - 1:
            print(f"  step {step:2d}  loss {loss.item():.4f}")
    seconds = (time.time() - start) / STEPS
    print(f"Seconds per step (batch {BATCH_SIZE}): {seconds:.2f}")

    # Held-out check on images the Discriminator never trained on
    with torch.no_grad():
        cover_ok = (discriminator(val_covers) > 0).float().mean().item()
        stego_ok = (discriminator(val_stegos) < 0).float().mean().item()
    print("\nHeld-out accuracy on covers:", cover_ok)
    print("Held-out accuracy on stegos:", stego_ok)

    assert losses[-1] < losses[0], "Loss did not go down: the Discriminator is not learning!"

    print("\nAll discriminator checks passed!")


if __name__ == "__main__":
    test_discriminator()
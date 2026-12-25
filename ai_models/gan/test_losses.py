import math

import torch
from torch import nn

from ai_models.gan.discriminator import Discriminator
from ai_models.gan.generator import Generator
from ai_models.gan.losses import (
    LAMBDA_ADV,
    LAMBDA_IMAGE,
    LAMBDA_PAYLOAD,
    adversarial_loss,
    bit_accuracy,
    discriminator_loss,
    generator_loss,
    image_loss,
    payload_loss,
)


def test_losses():
    torch.manual_seed(0)

    # 1) Discriminator loss
    good = torch.full((4, 1), 10.0)
    d_right = discriminator_loss(good, -good).item()
    d_wrong = discriminator_loss(-good, good).item()
    print(f"Discriminator loss, D correct: {d_right:.4f}")
    print(f"Discriminator loss, D wrong:   {d_wrong:.4f}")
    assert d_right < 1e-3, "Correct D should have almost zero loss"
    assert abs(d_wrong - 20.0) < 1e-3, "Wrong D should have a large loss"

    # 2) Adversarial loss
    fooled = adversarial_loss(good).item()
    caught = adversarial_loss(-good).item()
    print(f"Adversarial loss, D fooled:    {fooled:.4f}")
    print(f"Adversarial loss, D not fooled:{caught:.4f}")
    assert fooled < 1e-3 and abs(caught - 10.0) < 1e-3

    # 3) Image loss
    cover = torch.rand(4, 3, 32, 32) * 2 - 1
    same = image_loss(cover, cover).item()
    shifted = image_loss(cover + 0.1, cover).item()
    print(f"Image loss, identical:         {same:.4f}")
    print(f"Image loss, shifted by 0.1:    {shifted:.4f}")
    assert same == 0.0 and abs(shifted - 0.01) < 1e-6

    # 4) Payload loss and bit accuracy
    bits = torch.randint(0, 2, (4, 1, 32, 32)).float()
    unsure = payload_loss(torch.zeros_like(bits), bits).item()
    sure_logits = bits * 20 - 10
    sure = payload_loss(sure_logits, bits).item()
    random_logits = torch.randn_like(bits)
    print(f"Payload loss, decoder unsure:  {unsure:.4f}  (ln 2 = {math.log(2):.4f})")
    print(f"Payload loss, decoder correct: {sure:.4f}")
    print(f"Bit accuracy, correct:         {bit_accuracy(sure_logits, bits):.3f}")
    print(f"Bit accuracy, inverted:        {bit_accuracy(-sure_logits, bits):.3f}")
    print(f"Bit accuracy, random guesses:  {bit_accuracy(random_logits, bits):.3f}")
    assert abs(unsure - math.log(2)) < 1e-3 and sure < 1e-3
    assert bit_accuracy(sure_logits, bits) == 1.0
    assert bit_accuracy(-sure_logits, bits) == 0.0

    # 5) Combined Generator loss with known numbers
    stego = cover + 0.1
    scores = torch.zeros(4, 1)
    logits = torch.zeros(4, 1, 32, 32)
    payload = torch.randint(0, 2, (4, 1, 32, 32)).float()
    total, parts = generator_loss(stego, cover, scores, logits, payload)
    expected = (
        LAMBDA_PAYLOAD * math.log(2)
        + LAMBDA_IMAGE * 0.01
        + LAMBDA_ADV * math.log(2)
    )
    print(f"\nGenerator loss total:          {total.item():.4f}  (expected {expected:.4f})")
    print("Parts:", {k: round(v, 4) for k, v in parts.items()})
    assert abs(total.item() - expected) < 1e-3

    # 6) Gradients reach the Generator
    generator = Generator(data_depth=1)
    discriminator = Discriminator()
    fake_decoder = nn.Conv2d(3, 1, kernel_size=3, padding=1)  # placeholder for Phase 6

    cover = torch.rand(2, 3, 256, 256) * 2 - 1
    payload = torch.randint(0, 2, (2, 1, 256, 256)).float()
    stego = generator(cover, payload)
    total, _ = generator_loss(
        stego, cover, discriminator(stego), fake_decoder(stego), payload
    )
    total.backward()
    has_gradient = any(
        p.grad is not None and p.grad.abs().sum() > 0
        for p in generator.parameters()
    )
    print("Gradients reach the Generator:", has_gradient)
    assert has_gradient, "No gradient reached the Generator!"

    print("\nAll loss checks passed!")


if __name__ == "__main__":
    test_losses()
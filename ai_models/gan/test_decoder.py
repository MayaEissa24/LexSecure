import os

import torch

from ai_models.gan.dataset import IMAGE_SIZE, get_dataloaders
from ai_models.gan.decoder import (
    Decoder,
    bytes_to_payload,
    frame_size_bytes,
    logits_to_bytes,
)
from ai_models.gan.generator import Generator
from ai_models.gan.losses import (
    LAMBDA_IMAGE,
    bit_accuracy,
    image_loss,
    payload_loss,
)

DATA_DEPTH = 1
STEPS = 100


def test_decoder():
    torch.manual_seed(0)

    train_loader, _, _ = get_dataloaders(batch_size=4)
    covers = next(iter(train_loader))

    # 1) Shapes
    decoder = Decoder(data_depth=DATA_DEPTH)
    n_params = sum(p.numel() for p in decoder.parameters())
    with torch.no_grad():
        logits = decoder(covers)
    print("Decoder parameters:", n_params)
    print("Logits shape:", tuple(logits.shape))
    assert logits.shape == (4, DATA_DEPTH, IMAGE_SIZE, IMAGE_SIZE)

    # 2) Bytes -> payload tensor -> bytes round trip
    size = frame_size_bytes(DATA_DEPTH, IMAGE_SIZE, IMAGE_SIZE)
    data = os.urandom(size)
    payload = bytes_to_payload(data, DATA_DEPTH, IMAGE_SIZE, IMAGE_SIZE)
    perfect_logits = payload * 20 - 10
    recovered = logits_to_bytes(perfect_logits)
    print("Frame size:", size, "bytes")
    print("Payload tensor shape:", tuple(payload.shape))
    print("Round trip bytes -> bits -> bytes OK:", recovered == data)
    assert payload.shape == (1, DATA_DEPTH, IMAGE_SIZE, IMAGE_SIZE)
    assert recovered == data

    # 3) A frame of the wrong size is refused
    try:
        bytes_to_payload(data[:-1], DATA_DEPTH, IMAGE_SIZE, IMAGE_SIZE)
        raise AssertionError("A wrong-size frame was accepted!")
    except ValueError as error:
        print("Wrong-size frame refused:", error)

    # 4) Mini training on a small crop (plumbing check, not a real measurement)
    crop = covers[:, :, :64, :64]
    generator = Generator(data_depth=DATA_DEPTH)
    decoder = Decoder(data_depth=DATA_DEPTH)
    parameters = list(generator.parameters()) + list(decoder.parameters())
    optimizer = torch.optim.Adam(parameters, lr=1e-3)
    bits = torch.randint(0, 2, (4, DATA_DEPTH, 64, 64)).float()

    print("\nMini training (Generator + Decoder, fixed batch):")
    first_loss = None
    for step in range(STEPS):
        stego = generator(crop, bits)
        decoded = decoder(stego)
        loss_payload = payload_loss(decoded, bits)
        loss = loss_payload + LAMBDA_IMAGE * image_loss(stego, crop)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        if first_loss is None:
            first_loss = loss_payload.item()
        if step % 20 == 0 or step == STEPS - 1:
            accuracy = bit_accuracy(decoded, bits)
            print(
                f"  step {step:3d}  payload loss {loss_payload.item():.4f}"
                f"  bit accuracy {accuracy:.3f}"
            )

    assert loss_payload.item() < first_loss, "Payload loss did not go down!"
    print("\nAll decoder checks passed!")


if __name__ == "__main__":
    test_decoder()
import torch
import torch.nn.functional as F
from torch import nn

LAMBDA_PAYLOAD = 1.0
LAMBDA_IMAGE = 5.0
LAMBDA_ADV = 0.1

bce = nn.BCEWithLogitsLoss()


def discriminator_loss(cover_scores, stego_scores):
    real_loss = bce(cover_scores, torch.ones_like(cover_scores))
    fake_loss = bce(stego_scores, torch.zeros_like(stego_scores))
    return real_loss + fake_loss


def adversarial_loss(stego_scores):
    return bce(stego_scores, torch.ones_like(stego_scores))


def image_loss(stego, cover):
    return F.mse_loss(stego, cover)


def payload_loss(decoded_logits, payload):
    return bce(decoded_logits, payload)


def bit_accuracy(decoded_logits, payload):
    predicted_bits = (decoded_logits > 0).float()
    return (predicted_bits == payload).float().mean().item()


def generator_loss(stego, cover, stego_scores, decoded_logits, payload):
    l_payload = payload_loss(decoded_logits, payload)
    l_image = image_loss(stego, cover)
    l_adv = adversarial_loss(stego_scores)

    total = (
        LAMBDA_PAYLOAD * l_payload
        + LAMBDA_IMAGE * l_image
        + LAMBDA_ADV * l_adv
    )
    parts = {
        "payload": l_payload.item(),
        "image": l_image.item(),
        "adversarial": l_adv.item(),
    }
    return total, parts
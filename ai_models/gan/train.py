import argparse
import csv
import math
import time
from pathlib import Path

import torch

from ai_models.gan.dataset import get_dataloaders
from ai_models.gan.decoder import Decoder
from ai_models.gan.discriminator import Discriminator
from ai_models.gan.generator import Generator
from ai_models.gan.losses import (
    LAMBDA_IMAGE,
    bit_accuracy,
    discriminator_loss,
    generator_loss,
    image_loss,
    payload_loss,
)

DATA_DEPTH = 1
HIDDEN_SIZE = 32
LR_GENERATOR = 1e-3
LR_DISCRIMINATOR = 1e-4
CHECKPOINT_ROOT = Path("ai_models/gan/checkpoints")
LOG_EVERY = 10


def quantize_to_8bit(images):
    levels = torch.round((images + 1) * 127.5)
    quantized = levels / 127.5 - 1
    return images + (quantized - images).detach()


def random_payload(batch_size, height, width):
    return torch.randint(0, 2, (batch_size, DATA_DEPTH, height, width)).float()


def random_crop(images, size):
    height, width = images.shape[2], images.shape[3]
    if size >= height or size >= width:
        return images
    top = int(torch.randint(0, height - size + 1, (1,)))
    left = int(torch.randint(0, width - size + 1, (1,)))
    return images[:, :, top:top + size, left:left + size]


def count_parameters(model):
    return sum(p.numel() for p in model.parameters())


def train_one_epoch(generator, decoder, discriminator, opt_g, opt_d, loader, args, epoch):
    generator.train()
    decoder.train()
    discriminator.train()

    total_steps = min(len(loader), args.max_batches) if args.max_batches else len(loader)
    sums = {"d_loss": 0.0, "payload": 0.0, "image": 0.0, "adversarial": 0.0, "bit_acc": 0.0}
    start = time.time()

    for step, covers in enumerate(loader, start=1):
        if step > total_steps:
            break

        covers = random_crop(covers, args.crop_size)
        payload = random_payload(covers.shape[0], covers.shape[2], covers.shape[3])

        stego = quantize_to_8bit(generator(covers, payload))

        d_loss = discriminator_loss(
            discriminator(covers), discriminator(stego.detach())
        )
        opt_d.zero_grad()
        d_loss.backward()
        opt_d.step()

        decoded = decoder(stego)
        g_loss, parts = generator_loss(
            stego, covers, discriminator(stego), decoded, payload
        )
        opt_g.zero_grad()
        g_loss.backward()
        opt_g.step()

        accuracy = bit_accuracy(decoded.detach(), payload)
        sums["d_loss"] += d_loss.item()
        sums["payload"] += parts["payload"]
        sums["image"] += parts["image"]
        sums["adversarial"] += parts["adversarial"]
        sums["bit_acc"] += accuracy

        if step == 1 or step % LOG_EVERY == 0:
            seconds_per_step = (time.time() - start) / step
            print(
                f"  epoch {epoch} step {step}/{total_steps}"
                f" | D {d_loss.item():.3f}"
                f" | payload {parts['payload']:.3f}"
                f" | image {parts['image']:.5f}"
                f" | adv {parts['adversarial']:.3f}"
                f" | acc {accuracy:.3f}"
                f" | {seconds_per_step:.2f} s/step"
            )

    return {key: value / total_steps for key, value in sums.items()}


@torch.no_grad()
def validate(generator, decoder, loader, max_batches):
    generator.eval()
    decoder.eval()

    images = 0
    acc_sum = 0.0
    mse_sum = 0.0
    payload_sum = 0.0

    for index, covers in enumerate(loader):
        if max_batches and index >= max_batches:
            break
        batch = covers.shape[0]
        payload = random_payload(batch, covers.shape[2], covers.shape[3])
        stego = quantize_to_8bit(generator(covers, payload))
        decoded = decoder(stego)

        acc_sum += bit_accuracy(decoded, payload) * batch
        mse_sum += image_loss(stego, covers).item() * batch
        payload_sum += payload_loss(decoded, payload).item() * batch
        images += batch

    mse = mse_sum / images
    payload_value = payload_sum / images
    return {
        "bit_acc": acc_sum / images,
        "mse": mse,
        "psnr": 10 * math.log10(4.0 / max(mse, 1e-12)),
        "score": payload_value + LAMBDA_IMAGE * mse,
    }


def build_state(epoch, generator, decoder, discriminator, opt_g, opt_d,
                sched_g, sched_d, best_score, config):
    return {
        "epoch": epoch,
        "generator": generator.state_dict(),
        "decoder": decoder.state_dict(),
        "discriminator": discriminator.state_dict(),
        "opt_g": opt_g.state_dict(),
        "opt_d": opt_d.state_dict(),
        "sched_g": sched_g.state_dict(),
        "sched_d": sched_d.state_dict(),
        "best_score": best_score,
        "config": config,
    }


def save_checkpoint(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(state, path)


def log_history(run_dir, row, epoch):
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / "history.csv"
    fresh = epoch == 1 or not path.exists()
    with open(path, "w" if fresh else "a", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(row.keys()))
        if fresh:
            writer.writeheader()
        writer.writerow(row)


def parse_args():
    parser = argparse.ArgumentParser(description="Train the LexSecure steganography GAN")
    parser.add_argument("--run-name", default="v2", help="folder name inside checkpoints/")
    parser.add_argument("--epochs", type=int, default=40, help="total number of epochs")
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--crop-size", type=int, default=128)
    parser.add_argument("--decoder-hidden", type=int, default=48)
    parser.add_argument("--decoder-blocks", type=int, default=5)
    parser.add_argument("--min-lr-factor", type=float, default=0.05,
                        help="final learning rate as a fraction of the start (1.0 = no decay)")
    parser.add_argument("--max-batches", type=int, default=0, help="limit steps per epoch (0 = all)")
    parser.add_argument("--max-val-batches", type=int, default=0, help="limit validation batches (0 = all)")
    parser.add_argument("--resume", action="store_true", help="continue from last.pt of this run")
    return parser.parse_args()


def main():
    args = parse_args()
    torch.manual_seed(0)

    run_dir = CHECKPOINT_ROOT / args.run_name
    last_path = run_dir / "last.pt"
    best_path = run_dir / "best.pt"

    config = {
        "data_depth": DATA_DEPTH,
        "hidden_size": HIDDEN_SIZE,
        "decoder_hidden": args.decoder_hidden,
        "decoder_blocks": args.decoder_blocks,
    }

    state = None
    if args.resume and last_path.exists():
        state = torch.load(last_path, map_location="cpu", weights_only=True)
        config = state["config"]

    train_loader, val_loader, _ = get_dataloaders(batch_size=args.batch_size)

    generator = Generator(config["data_depth"], config["hidden_size"])
    decoder = Decoder(
        config["data_depth"], config["decoder_hidden"], config["decoder_blocks"]
    )
    discriminator = Discriminator(config["hidden_size"])

    opt_g = torch.optim.Adam(
        list(generator.parameters()) + list(decoder.parameters()),
        lr=LR_GENERATOR,
        betas=(0.5, 0.999),
    )
    opt_d = torch.optim.Adam(
        discriminator.parameters(), lr=LR_DISCRIMINATOR, betas=(0.5, 0.999)
    )
    sched_g = torch.optim.lr_scheduler.CosineAnnealingLR(
        opt_g, T_max=args.epochs, eta_min=LR_GENERATOR * args.min_lr_factor
    )
    sched_d = torch.optim.lr_scheduler.CosineAnnealingLR(
        opt_d, T_max=args.epochs, eta_min=LR_DISCRIMINATOR * args.min_lr_factor
    )

    start_epoch = 1
    best_score = float("inf")

    if state is not None:
        generator.load_state_dict(state["generator"])
        decoder.load_state_dict(state["decoder"])
        discriminator.load_state_dict(state["discriminator"])
        opt_g.load_state_dict(state["opt_g"])
        opt_d.load_state_dict(state["opt_d"])
        sched_g.load_state_dict(state["sched_g"])
        sched_d.load_state_dict(state["sched_d"])
        start_epoch = state["epoch"] + 1
        best_score = state["best_score"]
        print(f"Resumed from epoch {state['epoch']}")

    print(
        f"Run '{args.run_name}' | epochs {start_epoch} to {args.epochs}"
        f" | batch {args.batch_size} | crop {args.crop_size}"
    )
    print(
        f"Parameters: generator {count_parameters(generator):,}"
        f" | decoder {count_parameters(decoder):,}"
        f" | discriminator {count_parameters(discriminator):,}"
    )

    for epoch in range(start_epoch, args.epochs + 1):
        epoch_start = time.time()
        current_lr = opt_g.param_groups[0]["lr"]

        train_stats = train_one_epoch(
            generator, decoder, discriminator, opt_g, opt_d, train_loader, args, epoch
        )
        val_stats = validate(generator, decoder, val_loader, args.max_val_batches)

        sched_g.step()
        sched_d.step()
        seconds = time.time() - epoch_start

        is_best = val_stats["score"] < best_score
        if is_best:
            best_score = val_stats["score"]

        state_now = build_state(
            epoch, generator, decoder, discriminator, opt_g, opt_d,
            sched_g, sched_d, best_score, config,
        )
        save_checkpoint(last_path, state_now)
        if is_best:
            save_checkpoint(best_path, state_now)

        print(
            f"Epoch {epoch}/{args.epochs}"
            f" | lr {current_lr:.1e}"
            f" | train: D {train_stats['d_loss']:.3f}"
            f" payload {train_stats['payload']:.3f}"
            f" image {train_stats['image']:.5f}"
            f" acc {train_stats['bit_acc']:.3f}"
            f" | val: acc {val_stats['bit_acc']:.4f}"
            f" psnr {val_stats['psnr']:.1f} dB"
            f" | {seconds:.0f} s" + (" | best" if is_best else "")
        )

        log_history(
            run_dir,
            {
                "epoch": epoch,
                "lr": round(current_lr, 8),
                "train_d_loss": round(train_stats["d_loss"], 5),
                "train_payload": round(train_stats["payload"], 5),
                "train_image": round(train_stats["image"], 6),
                "train_adversarial": round(train_stats["adversarial"], 5),
                "train_bit_acc": round(train_stats["bit_acc"], 5),
                "val_bit_acc": round(val_stats["bit_acc"], 5),
                "val_mse": round(val_stats["mse"], 7),
                "val_psnr": round(val_stats["psnr"], 3),
                "val_score": round(val_stats["score"], 6),
                "seconds": round(seconds, 1),
            },
            epoch,
        )

    print("\nDone. Best validation score:", round(best_score, 6))
    print("Checkpoints saved in:", run_dir)


if __name__ == "__main__":
    main()
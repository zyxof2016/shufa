"""
Training Script for Font GAN

Optimized for GTX 1060 6GB:
- Batch size: 4 (can try 8 if memory allows)
- Image size: 128x128
- Mixed precision (optional)
- Gradient accumulation
- Checkpointing every N epochs

Usage:
    python pipeline/train.py --data-dir pipeline_data/dataset --epochs 100
"""

import os
import json
import time
import argparse
from pathlib import Path
from datetime import datetime

import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader
from torch.utils.tensorboard import SummaryWriter
from PIL import Image
from torchvision import transforms
from torchvision.utils import make_grid

from model import FontGAN


def set_seed(seed):
    """设置随机种子保证可复现性"""
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False


class PairDataset(Dataset):
    """Dataset of (source, target) character image pairs."""

    def __init__(self, data_dir, img_size=128, augment=True):
        """
        Args:
            data_dir: Directory containing 'pairs/' or separate 'source/' and 'target/'
            img_size: Image size (square)
            augment: Whether to apply data augmentation
        """
        self.img_size = img_size
        self.augment = augment
        self.pairs = []

        pairs_dir = Path(data_dir) / "pairs"
        source_dir = Path(data_dir) / "source"
        target_dir = Path(data_dir) / "target"

        if pairs_dir.exists():
            # Side-by-side format (zi2zi style)
            for f in sorted(pairs_dir.glob("*.png")):
                self.pairs.append({"type": "pair", "path": str(f)})
        elif source_dir.exists() and target_dir.exists():
            # Separate dirs, match by filename
            for f in sorted(source_dir.glob("*.png")):
                t = target_dir / f.name
                if t.exists():
                    self.pairs.append({
                        "type": "separate",
                        "source": str(f),
                        "target": str(t),
                    })

        if not self.pairs:
            raise FileNotFoundError(
                f"No training pairs found in {data_dir}. "
                f"Expected 'pairs/' or 'source/'+'target/' subdirs."
            )

        print(f"[DATA] Loaded {len(self.pairs)} pairs from {data_dir}")

        # Transform: normalize to [-1, 1]
        self.transform = transforms.Compose([
            transforms.Resize((img_size, img_size)),
            transforms.ToTensor(),
            transforms.Normalize([0.5], [0.5]),  # [0,1] -> [-1,1]
        ])

    def __len__(self):
        return len(self.pairs)

    def __getitem__(self, idx):
        pair = self.pairs[idx]

        if pair["type"] == "pair":
            # Side-by-side image
            img = Image.open(pair["path"]).convert("L")
            w = img.width // 2
            source = img.crop((0, 0, w, img.height))
            target = img.crop((w, 0, w * 2, img.height))
        else:
            source = Image.open(pair["source"]).convert("L")
            target = Image.open(pair["target"]).convert("L")

        # Data augmentation
        if self.augment:
            # Random rotation (±3 degrees)
            angle = np.random.uniform(-3, 3)
            source = source.rotate(angle, resample=Image.BILINEAR, fillcolor=0)
            target = target.rotate(angle, resample=Image.BILINEAR, fillcolor=0)

            # Random brightness (simulate ink variation)
            if np.random.random() < 0.3:
                factor = np.random.uniform(0.8, 1.2)
                source = transforms.functional.adjust_brightness(source, factor)
                target = transforms.functional.adjust_brightness(target, factor)

        source = self.transform(source)
        target = self.transform(target)
        return source, target


def train(args):
    """Main training loop."""
    # 设置随机种子
    set_seed(args.seed)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"\n{'='*60}")
    print(f"  Font GAN Training")
    print(f"  Device: {device}")
    print(f"  Seed: {args.seed}")
    if torch.cuda.is_available():
        print(f"  GPU: {torch.cuda.get_device_name(0)}")
        print(f"  VRAM: {torch.cuda.get_device_properties(0).total_mem / 1024**3:.1f} GB")
    print(f"{'='*60}\n")

    # Dataset
    dataset = PairDataset(args.data_dir, img_size=args.img_size, augment=not args.no_augment)
    dataloader = DataLoader(
        dataset,
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=args.workers,
        pin_memory=True,
        drop_last=True,
    )

    # Model
    gan = FontGAN(device=device, base_channels=args.base_channels)
    gan.setup_optimizers(lr=args.lr)
    print(f"[MODEL] {gan.estimate_vram()}")
    print(f"[MODEL] {gan.count_parameters()['total']:,} total parameters\n")

    # 学习率调度器：余弦退火，帮助收敛
    scheduler_g = torch.optim.lr_scheduler.CosineAnnealingLR(gan.opt_g, T_max=args.epochs)
    scheduler_d = torch.optim.lr_scheduler.CosineAnnealingLR(gan.opt_d, T_max=args.epochs)

    # 固定样本批次（保证每个 epoch可视化对比的是同一批字）
    sample_source = None
    sample_target = None

    # Resume from checkpoint
    start_epoch = 0
    if args.resume:
        gan.load_checkpoint(args.resume)
        ckpt = torch.load(args.resume, map_location=device)
        start_epoch = ckpt.get("epoch", 0) + 1
        print(f"[RESUME] Starting from epoch {start_epoch}")

    # Output directory
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    # TensorBoard writer
    writer = None
    if args.tensorboard:
        log_dir = out_dir / "tensorboard"
        writer = SummaryWriter(str(log_dir))
        print(f"[TENSORBOARD] Logging to: {log_dir}")
        print(f"[TENSORBOARD] Launch with: tensorboard --logdir {log_dir} --port 6006")
        print(f"[TENSORBOARD] Then open: http://localhost:6006\n")

    # Training loop
    print(f"\n[TRAIN] Starting training for {args.epochs} epochs...")
    print(f"[TRAIN] Batch size: {args.batch_size}, LR: {args.lr}, L1 weight: {args.lambda_l1}")
    print(f"[TRAIN] Total batches per epoch: {len(dataloader)}\n")

    best_l1 = float("inf")
    patience_counter = 0  # 早停计数器

    for epoch in range(start_epoch, args.epochs):
        epoch_start = time.time()
        losses = {"g_loss": 0, "g_adv": 0, "g_l1": 0, "d_loss": 0}
        n_batches = 0

        for batch_idx, (source, target) in enumerate(dataloader):
            source = source.to(device)
            target = target.to(device)

            # 第一个 epoch缓存一批固定样本用于可视化对比
            if sample_source is None and batch_idx == 0:
                sample_source = source[:4].clone()
                sample_target = target[:4].clone()

            batch_losses = gan.train_step(source, target, lambda_l1=args.lambda_l1,
                                          grad_clip=args.grad_clip)

            for k in losses:
                losses[k] += batch_losses[k]
            n_batches += 1

            # TensorBoard: log batch-level losses
            if writer:
                global_step = epoch * len(dataloader) + batch_idx
                writer.add_scalar("Loss/Generator_batch", batch_losses["g_loss"], global_step)
                writer.add_scalar("Loss/Discriminator_batch", batch_losses["d_loss"], global_step)
                writer.add_scalar("Loss/L1_batch", batch_losses["g_l1"], global_step)
                writer.add_scalar("Loss/G_Adversarial_batch", batch_losses["g_adv"], global_step)

            # Progress
            if (batch_idx + 1) % args.log_interval == 0 or batch_idx + 1 == len(dataloader):
                avg = {k: v / n_batches for k, v in losses.items()}
                print(
                    f"  Epoch [{epoch+1}/{args.epochs}] "
                    f"Batch [{batch_idx+1}/{len(dataloader)}] "
                    f"G:{avg['g_loss']:.4f} D:{avg['d_loss']:.4f} "
                    f"L1:{avg['g_l1']:.4f}"
                )

        # Epoch stats
        epoch_time = time.time() - epoch_start
        avg = {k: v / n_batches for k, v in losses.items()}
        print(
            f"\n[EPOCH {epoch+1}/{args.epochs}] "
            f"Time: {epoch_time:.1f}s | "
            f"G_loss: {avg['g_loss']:.4f} | "
            f"D_loss: {avg['d_loss']:.4f} | "
            f"L1: {avg['g_l1']:.4f}"
        )

        # 更新学习率
        scheduler_g.step()
        scheduler_d.step()

        # TensorBoard: epoch-level summary
        if writer:
            writer.add_scalar("Epoch/Generator_loss", avg["g_loss"], epoch)
            writer.add_scalar("Epoch/Discriminator_loss", avg["d_loss"], epoch)
            writer.add_scalar("Epoch/L1_loss", avg["g_l1"], epoch)
            writer.add_scalar("Epoch/G_Adversarial", avg["g_adv"], epoch)
            writer.add_scalar("Epoch/Time_seconds", epoch_time, epoch)
            writer.add_scalar("Hyperparams/Learning_rate", scheduler_g.get_last_lr()[0], epoch)
            writer.add_scalar("Hyperparams/Grad_clip", args.grad_clip, epoch)

        # Save checkpoint
        if (epoch + 1) % args.save_interval == 0 or epoch + 1 == args.epochs:
            ckpt_path = out_dir / f"checkpoint_epoch{epoch+1:04d}.pth"
            gan.save_checkpoint(str(ckpt_path), epoch=epoch)

            # Also save as "latest"
            latest_path = out_dir / "latest.pth"
            gan.save_checkpoint(str(latest_path), epoch=epoch)

        # Save best model
        if avg["g_l1"] < best_l1:
            best_l1 = avg["g_l1"]
            best_path = out_dir / "best.pth"
            gan.save_checkpoint(str(best_path), epoch=epoch)
            print(f"  [BEST] New best L1: {best_l1:.4f}")
            patience_counter = 0
        else:
            patience_counter += 1

        # Generate sample (用缓存的固定批次)
        if (epoch + 1) % args.sample_interval == 0:
            _generate_sample_fixed(gan, sample_source, sample_target,
                                   out_dir / "samples", epoch + 1, device, writer)

        # 早停检查
        if args.patience > 0 and patience_counter >= args.patience:
            print(f"\n[EARLY STOP] No improvement for {args.patience} epochs. Stopping.")
            break

    # Close TensorBoard writer
    if writer:
        writer.close()

    print(f"\n[DONE] Training complete! Best L1: {best_l1:.4f}")
    print(f"[DONE] Checkpoints saved to: {out_dir}")


def _generate_sample_fixed(gan, sample_source, sample_target, sample_dir, epoch, device, writer=None):
    """用固定的样本批次生成可视化对比图，保证跨 epoch的一致性。"""
    sample_dir = Path(sample_dir)
    sample_dir.mkdir(parents=True, exist_ok=True)

    if sample_source is None or sample_target is None:
        return

    gan.generator.eval()
    source = sample_source.to(device)
    target = sample_target.to(device)

    with torch.no_grad():
        fake = gan.generate(source)

    # Save comparison grid: source | target | generated
    for i in range(min(4, source.size(0))):
        s = ((source[i].cpu().squeeze() + 1) / 2 * 255).numpy().astype(np.uint8)
        t = ((target[i].cpu().squeeze() + 1) / 2 * 255).numpy().astype(np.uint8)
        f_img = ((fake[i].cpu().squeeze() + 1) / 2 * 255).numpy().astype(np.uint8)

        # Side by side
        combined = np.concatenate([s, t, f_img], axis=1)
        img = Image.fromarray(combined, mode="L")
        img.save(str(sample_dir / f"sample_e{epoch:04d}_{i}.png"))

    # TensorBoard: log image grid (source | target | generated)
    if writer:
        # Denormalize from [-1,1] to [0,1] for TensorBoard
        src_grid = make_grid(source[:4], nrow=4, normalize=True, value_range=(-1, 1))
        tgt_grid = make_grid(target[:4], nrow=4, normalize=True, value_range=(-1, 1))
        fake_grid = make_grid(fake[:4], nrow=4, normalize=True, value_range=(-1, 1))

        # Stack vertically: source row, target row, generated row
        comparison = torch.cat([src_grid, tgt_grid, fake_grid], dim=1)
        writer.add_image("Samples/source_target_generated", comparison, epoch)

        # Log individual fake images at higher resolution
        for i in range(min(4, fake.size(0))):
            writer.add_image(
                f"Generated/char_{i}",
                fake[i],
                epoch,
                dataformats="CHW"
            )

    print(f"  [SAMPLE] Saved samples for epoch {epoch}")


def main():
    parser = argparse.ArgumentParser(description="Train Font GAN")
    parser.add_argument("--data-dir", required=True, help="Training data directory")
    parser.add_argument("--output", default="pipeline_data/checkpoints", help="Output dir")
    parser.add_argument("--epochs", type=int, default=100, help="Number of epochs")
    parser.add_argument("--batch-size", type=int, default=4, help="Batch size (4 for 6GB VRAM)")
    parser.add_argument("--lr", type=float, default=0.0002, help="Learning rate")
    parser.add_argument("--lambda-l1", type=float, default=100, help="L1 loss weight")
    parser.add_argument("--base-channels", type=int, default=32, help="Base channels (32 for 6GB)")
    parser.add_argument("--img-size", type=int, default=128, help="Image size")
    parser.add_argument("--workers", type=int, default=2, help="DataLoader workers")
    parser.add_argument("--resume", help="Resume from checkpoint")
    parser.add_argument("--log-interval", type=int, default=5, help="Log every N batches")
    parser.add_argument("--save-interval", type=int, default=10, help="Save every N epochs")
    parser.add_argument("--sample-interval", type=int, default=5, help="Sample every N epochs")
    parser.add_argument("--no-augment", action="store_true", help="Disable augmentation")
    parser.add_argument("--tensorboard", action="store_true", default=True,
                        help="Enable TensorBoard logging (default: on)")
    parser.add_argument("--no-tensorboard", dest="tensorboard", action="store_false",
                        help="Disable TensorBoard logging")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    parser.add_argument("--grad-clip", type=float, default=1.0,
                        help="Gradient clipping value (0 to disable)")
    parser.add_argument("--patience", type=int, default=0,
                        help="Early stopping patience (0 to disable)")

    args = parser.parse_args()
    train(args)


if __name__ == "__main__":
    main()

"""
GAN Model for zi2zi-style Font Generation

Architecture:
- Generator: U-Net (encoder-decoder with skip connections)
- Discriminator: PatchGAN (70x70 receptive field)

Optimized for 6GB VRAM (GTX 1060):
- Base channels: 32 (instead of 64)
- Batch size: 4-8
- Image size: 128x128
"""

import torch
import torch.nn as nn
import torch.nn.functional as F


class UNetBlock(nn.Module):
    """U-Net building block with skip connections."""

    def __init__(self, in_ch, out_ch, down=True, use_bn=True, dropout=False):
        super().__init__()
        self.down = down
        if down:
            self.conv = nn.Sequential(
                nn.LeakyReLU(0.2),
                nn.Conv2d(in_ch, out_ch, 4, stride=2, padding=1, bias=not use_bn),
            )
        else:
            self.conv = nn.Sequential(
                nn.ReLU(),
                nn.ConvTranspose2d(in_ch, out_ch, 4, stride=2, padding=1, bias=not use_bn),
            )

        self.bn = nn.InstanceNorm2d(out_ch) if use_bn else nn.Identity()
        self.dropout = nn.Dropout(0.5) if dropout else nn.Identity()

    def forward(self, x):
        x = self.conv(x)
        x = self.bn(x)
        x = self.dropout(x)
        return x


class Generator(nn.Module):
    """U-Net Generator for style transfer.

    Input: 128x128 grayscale source character image
    Output: 128x128 grayscale target style image
    """

    def __init__(self, in_channels=1, out_channels=1, base_channels=32):
        super().__init__()
        ngf = base_channels

        # Encoder (downsampling path)
        self.down1 = nn.Conv2d(in_channels, ngf, 4, stride=2, padding=1)  # 64x64
        self.down2 = UNetBlock(ngf, ngf * 2, down=True)  # 32x32
        self.down3 = UNetBlock(ngf * 2, ngf * 4, down=True)  # 16x16
        self.down4 = UNetBlock(ngf * 4, ngf * 8, down=True)  # 8x8
        self.down5 = UNetBlock(ngf * 8, ngf * 8, down=True, use_bn=False)  # 4x4 (bottleneck)

        # Decoder (upsampling path with skip connections)
        self.up4 = UNetBlock(ngf * 8, ngf * 8, down=False, dropout=True)  # 8x8
        self.up3 = UNetBlock(ngf * 16, ngf * 4, down=False, dropout=True)  # 16x16
        self.up2 = UNetBlock(ngf * 8, ngf * 2, down=False)  # 32x32
        self.up1 = UNetBlock(ngf * 4, ngf, down=False)  # 64x64

        # Final output
        self.final = nn.Sequential(
            nn.ReLU(),
            nn.ConvTranspose2d(ngf * 2, out_channels, 4, stride=2, padding=1),
            nn.Tanh(),  # Output range [-1, 1]
        )

    def forward(self, x):
        # Encoder
        d1 = self.down1(x)
        d2 = self.down2(d1)
        d3 = self.down3(d2)
        d4 = self.down4(d3)
        d5 = self.down5(d4)

        # Decoder with skip connections
        u4 = self.up4(d5)
        u4 = torch.cat([u4, d4], dim=1)  # skip connection

        u3 = self.up3(u4)
        u3 = torch.cat([u3, d3], dim=1)

        u2 = self.up2(u3)
        u2 = torch.cat([u2, d2], dim=1)

        u1 = self.up1(u2)
        u1 = torch.cat([u1, d1], dim=1)

        return self.final(u1)


class Discriminator(nn.Module):
    """PatchGAN Discriminator (70x70 receptive field).

    Classifies whether 70x70 patches are real or fake.
    """

    def __init__(self, in_channels=2, base_channels=32):
        """
        Args:
            in_channels: 2 for paired (source + target), concatenated
        """
        super().__init__()
        ndf = base_channels

        self.model = nn.Sequential(
            # Layer 1 (no BN)
            nn.Conv2d(in_channels, ndf, 4, stride=2, padding=1),
            nn.LeakyReLU(0.2, inplace=True),

            # Layer 2
            nn.Conv2d(ndf, ndf * 2, 4, stride=2, padding=1),
            nn.InstanceNorm2d(ndf * 2),
            nn.LeakyReLU(0.2, inplace=True),

            # Layer 3
            nn.Conv2d(ndf * 2, ndf * 4, 4, stride=2, padding=1),
            nn.InstanceNorm2d(ndf * 4),
            nn.LeakyReLU(0.2, inplace=True),

            # Layer 4
            nn.Conv2d(ndf * 4, ndf * 8, 4, stride=1, padding=1),
            nn.InstanceNorm2d(ndf * 8),
            nn.LeakyReLU(0.2, inplace=True),

            # Output layer
            nn.Conv2d(ndf * 8, 1, 4, stride=1, padding=1),
        )

    def forward(self, x):
        return self.model(x)


class FontGAN:
    """Complete Font GAN model wrapper with training utilities."""

    def __init__(self, device="cuda", base_channels=32):
        self.device = device
        self.generator = Generator(base_channels=base_channels).to(device)
        self.discriminator = Discriminator(base_channels=base_channels).to(device)

        # Optimizers (lazy init)
        self.opt_g = None
        self.opt_d = None

        # Losses
        self.l1_loss = nn.L1Loss()
        self.bce_loss = nn.BCEWithLogitsLoss()

    def setup_optimizers(self, lr=0.0002, beta1=0.5):
        self.opt_g = torch.optim.Adam(
            self.generator.parameters(), lr=lr, betas=(beta1, 0.999)
        )
        self.opt_d = torch.optim.Adam(
            self.discriminator.parameters(), lr=lr, betas=(beta1, 0.999)
        )

    def train_step(self, source, target, lambda_l1=100, grad_clip=1.0):
        """Single training step.

        Args:
            source: Batch of source images [B,1,128,128] (range [-1,1])
            target: Batch of target images [B,1,128,128] (range [-1,1])
            lambda_l1: Weight for L1 reconstruction loss
            grad_clip: Gradient clipping value (0 to disable)

        Returns:
            dict with loss values
        """
        # --- Train Generator ---
        self.generator.train()
        fake = self.generator(source)

        # Discriminator judges fake
        disc_fake = self.discriminator(torch.cat([source, fake], dim=1))
        real_labels = torch.ones_like(disc_fake, device=self.device)

        # Generator loss = adversarial + L1 reconstruction
        g_adv_loss = self.bce_loss(disc_fake, real_labels)
        g_l1_loss = self.l1_loss(fake, target) * lambda_l1
        g_loss = g_adv_loss + g_l1_loss

        self.opt_g.zero_grad()
        g_loss.backward()
        if grad_clip > 0:
            torch.nn.utils.clip_grad_norm_(self.generator.parameters(), grad_clip)
        self.opt_g.step()

        # --- Train Discriminator ---
        # 复用上面已生成的 fake，避免重复运行生成器（节省约50% GPU计算）
        self.discriminator.train()
        fake_detached = fake.detach()

        disc_real = self.discriminator(torch.cat([source, target], dim=1))
        disc_fake = self.discriminator(torch.cat([source, fake_detached], dim=1))

        real_labels_d = torch.ones_like(disc_real, device=self.device)
        fake_labels_d = torch.zeros_like(disc_fake, device=self.device)

        d_loss = (self.bce_loss(disc_real, real_labels_d) +
                  self.bce_loss(disc_fake, fake_labels_d)) * 0.5

        self.opt_d.zero_grad()
        d_loss.backward()
        if grad_clip > 0:
            torch.nn.utils.clip_grad_norm_(self.discriminator.parameters(), grad_clip)
        self.opt_d.step()

        return {
            "g_loss": g_loss.item(),
            "g_adv": g_adv_loss.item(),
            "g_l1": g_l1_loss.item(),
            "d_loss": d_loss.item(),
        }

    def generate(self, source):
        """Generate target style image from source."""
        self.generator.eval()
        with torch.no_grad():
            return self.generator(source)

    def save_checkpoint(self, path, epoch=None):
        """Save model checkpoint."""
        torch.save({
            "epoch": epoch,
            "generator": self.generator.state_dict(),
            "discriminator": self.discriminator.state_dict(),
            "opt_g": self.opt_g.state_dict() if self.opt_g else None,
            "opt_d": self.opt_d.state_dict() if self.opt_d else None,
        }, path)
        print(f"[OK] Saved checkpoint: {path}")

    def load_checkpoint(self, path):
        """Load model checkpoint."""
        ckpt = torch.load(path, map_location=self.device)
        self.generator.load_state_dict(ckpt["generator"])
        self.discriminator.load_state_dict(ckpt["discriminator"])
        if self.opt_g and ckpt.get("opt_g"):
            self.opt_g.load_state_dict(ckpt["opt_g"])
        if self.opt_d and ckpt.get("opt_d"):
            self.opt_d.load_state_dict(ckpt["opt_d"])
        print(f"[OK] Loaded checkpoint: {path} (epoch {ckpt.get('epoch', '?')})")

    def count_parameters(self):
        """Count trainable parameters."""
        g_params = sum(p.numel() for p in self.generator.parameters() if p.requires_grad)
        d_params = sum(p.numel() for p in self.discriminator.parameters() if p.requires_grad)
        return {"generator": g_params, "discriminator": d_params, "total": g_params + d_params}

    def estimate_vram(self):
        """Estimate VRAM usage in MB."""
        params = self.count_parameters()["total"]
        # Rough estimate: params * 4 bytes (float32) * 3 (model + optimizer + gradients)
        param_mb = params * 4 * 3 / (1024 ** 2)
        return f"{param_mb:.1f} MB (params only, add ~500MB for activations)"


def test_model():
    """Quick test of model architecture."""
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Device: {device}")

    gan = FontGAN(device=device, base_channels=32)
    gan.setup_optimizers()

    params = gan.count_parameters()
    print(f"Generator: {params['generator']:,} params")
    print(f"Discriminator: {params['discriminator']:,} params")
    print(f"Total: {params['total']:,} params")
    print(f"Est. VRAM: {gan.estimate_vram()}")

    # Forward pass test
    x = torch.randn(4, 1, 128, 128, device=device)
    y = gan.generate(x)
    print(f"Input: {x.shape} -> Output: {y.shape}")
    print("[OK] Model test passed!")


if __name__ == "__main__":
    test_model()

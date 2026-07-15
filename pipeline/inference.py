"""
Inference Script - Batch Generate Characters

Uses trained model to generate all 6763 GB2312 characters in target style.

Usage:
    python pipeline/inference.py --checkpoint pipeline_data/checkpoints/best.pth \
        --source-font "C:/Windows/Fonts/simsun.ttc" --output pipeline_data/generated
"""

import os
import json
import argparse
from pathlib import Path

import numpy as np
import torch
from torchvision import transforms
from PIL import Image
from tqdm import tqdm

from model import FontGAN, Generator
from data_prep import SourceRenderer, get_gb2312_chars


class BatchGenerator:
    """Batch generate characters using trained model."""

    def __init__(self, checkpoint_path, source_font, device="cuda", img_size=128):
        self.device = device
        self.img_size = img_size

        # 预创建 transform，避免每个字符重复创建
        self.transform = transforms.Compose([
            transforms.ToTensor(),
            transforms.Normalize([0.5], [0.5]),
        ])

        # Load model
        self.gan = FontGAN(device=device)
        self.gan.load_checkpoint(checkpoint_path)
        self.gan.generator.eval()

        # Source renderer
        self.renderer = SourceRenderer(source_font, img_size=img_size)

    def generate_char(self, char):
        """Generate single character image."""
        source_img = self.renderer.render(char)
        source_tensor = self.transform(source_img).unsqueeze(0).to(self.device)

        with torch.no_grad():
            output = self.gan.generate(source_tensor)

        output_img = output.squeeze(0).cpu()
        output_img = ((output_img + 1) / 2 * 255).clamp(0, 255)
        output_img = output_img.squeeze(0).numpy().astype(np.uint8)

        return Image.fromarray(output_img, mode="L")

    def generate_batch(self, chars, output_dir, batch_size=16):
        """Generate multiple characters in batches."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        generated = []
        failed = []

        # Process in batches
        for i in tqdm(range(0, len(chars), batch_size), desc="Generating"):
            batch_chars = chars[i:i + batch_size]
            batch_tensors = []

            # Prepare batch
            for char in batch_chars:
                try:
                    source_img = self.renderer.render(char)
                    tensor = self.transform(source_img)
                    batch_tensors.append(tensor)
                except Exception as e:
                    failed.append((char, str(e)))

            if not batch_tensors:
                continue

            # Stack and generate
            batch_input = torch.stack(batch_tensors).to(self.device)
            with torch.no_grad():
                batch_output = self.gan.generate(batch_input)

            # Save results
            for j, char in enumerate(batch_chars):
                if j >= batch_output.size(0):
                    break

                try:
                    # Convert to PIL
                    output_tensor = batch_output[j].cpu()
                    output_img = ((output_tensor + 1) / 2 * 255).clamp(0, 255)
                    output_img = output_img.squeeze(0).numpy().astype(np.uint8)
                    pil_img = Image.fromarray(output_img, mode="L")

                    # Save with Unicode hex filename
                    safe_name = f"U{ord(char):04X}"
                    out_path = output_dir / f"{safe_name}.png"
                    pil_img.save(str(out_path))

                    generated.append({
                        "char": char,
                        "unicode": f"U{ord(char):04X}",
                        "path": str(out_path)
                    })
                except Exception as e:
                    failed.append((char, str(e)))

        # Save manifest
        manifest = {
            "total_generated": len(generated),
            "total_failed": len(failed),
            "characters": generated,
            "failed": [{"char": c, "error": e} for c, e in failed]
        }

        manifest_path = output_dir / "manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)

        print(f"\n[OK] Generated {len(generated)} characters")
        if failed:
            print(f"[WARN] Failed: {len(failed)} characters")

        return generated, failed


def main():
    parser = argparse.ArgumentParser(description="Batch generate characters")
    parser.add_argument("--checkpoint", required=True, help="Path to trained model checkpoint")
    parser.add_argument("--source-font", required=True, help="Path to source font")
    parser.add_argument("--output", default="pipeline_data/generated", help="Output directory")
    parser.add_argument("--batch-size", type=int, default=16, help="Batch size for inference")
    parser.add_argument("--full", action="store_true", help="Generate full GB2312 (6763 chars)")
    parser.add_argument("--count", type=int, default=100, help="Number of chars if not --full")
    parser.add_argument("--device", default="cuda", help="Device (cuda/cpu)")

    args = parser.parse_args()

    # Get character list
    if args.full:
        chars = get_gb2312_chars()
        print(f"[INFO] Generating full GB2312: {len(chars)} characters")
    else:
        chars = get_gb2312_chars()[:args.count]
        print(f"[INFO] Generating {len(chars)} characters")

    # Initialize generator
    generator = BatchGenerator(
        checkpoint_path=args.checkpoint,
        source_font=args.source_font,
        device=args.device,
        img_size=128
    )

    # Generate
    generator.generate_batch(chars, args.output, batch_size=args.batch_size)


if __name__ == "__main__":
    main()

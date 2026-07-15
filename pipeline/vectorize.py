"""
Vectorization Module - Bitmap to SVG using Potrace

Converts generated character bitmaps to smooth vector paths suitable for fonts.

Optimized Potrace parameters for calligraphy:
- turdsize: 2-5 (remove small noise)
- alphamax: 1.0-1.2 (curve smoothness)
- opt_tolerance: 0.1-0.2 (curve optimization)

Usage:
    python pipeline/vectorize.py --input pipeline_data/generated --output pipeline_data/svg
"""

import os
import re
import json
import argparse
import subprocess
from pathlib import Path
from io import BytesIO

import numpy as np
from PIL import Image, ImageFilter
import cv2
from tqdm import tqdm


# Try to import pypotrace, fallback to subprocess
try:
    import potrace as pypotrace
    HAS_PYPOTRACE = True
except ImportError:
    HAS_PYPOTRACE = False
    print("[INFO] pypotrace not available, will use subprocess potrace")


class BitmapVectorizer:
    """Convert bitmap character images to SVG paths."""

    def __init__(self, img_size=128, svg_size=1000,
                 turdsize=3, alphamax=1.0, opt_tolerance=0.2):
        """
        Args:
            img_size: Input image size
            svg_size: Output SVG canvas size (em units in font)
            turdsize: Remove components smaller than this (pixels)
            alphamax: Corner threshold (lower = smoother curves)
            opt_tolerance: Curve optimization tolerance
        """
        self.img_size = img_size
        self.svg_size = svg_size
        self.turdsize = turdsize
        self.alphamax = alphamax
        self.opt_tolerance = opt_tolerance

    def preprocess_bitmap(self, img_path):
        """Preprocess bitmap for better vectorization.

        Steps:
            1. Load and binarize
            2. Apply slight Gaussian blur (smooths edges)
            3. Re-threshold for clean binary
            4. Invert if needed (potrace expects black-on-white)
        """
        img = cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE)
        if img is None:
            return None

        # Ensure binary
        _, binary = cv2.threshold(img, 128, 255, cv2.THRESH_BINARY)

        # Apply slight Gaussian blur to smooth jagged edges
        binary = cv2.GaussianBlur(binary, (3, 3), sigmaX=0.5)

        # Re-threshold for clean binary
        _, binary = cv2.threshold(binary, 128, 255, cv2.THRESH_BINARY)

        # Potrace expects black shapes on white background
        # Our generated images are white-on-black, so invert
        binary = 255 - binary

        return binary

    def vectorize_with_potrace(self, bitmap):
        """Convert bitmap to SVG path using potrace subprocess."""
        # 用numpy高效打包PBM格式（比纯Python循环快100倍+）
        h, w = bitmap.shape
        pbm_header = f"P4\n{w} {h}\n".encode()

        # PBM: 黑色像素 = 1, 白色像素 = 0
        # bitmap中 0=黑, 255=白
        bits = (bitmap == 0).astype(np.uint8)  # 1=黑, 0=白

        # 补齐到8的倍数
        pad_w = (8 - w % 8) % 8
        if pad_w > 0:
            bits = np.pad(bits, ((0, 0), (0, pad_w)), mode='constant')

        # 将每8个bit打包成1个字节
        packed_w = bits.shape[1] // 8
        packed = np.zeros((h, packed_w), dtype=np.uint8)
        for bit_idx in range(8):
            packed |= (bits[:, bit_idx::8] << (7 - bit_idx)).astype(np.uint8)

        pbm_data = pbm_header + packed.tobytes()

        # Run potrace
        try:
            result = subprocess.run(
                [
                    "potrace",
                    "--svg",
                    "--tight",
                    f"--turdsize={self.turdsize}",
                    f"--alphamax={self.alphamax}",
                    f"--opttolerance={self.opt_tolerance}",
                    f"--height={self.svg_size}",
                    "-",
                ],
                input=pbm_data,
                capture_output=True,
                timeout=30,
            )
            if result.returncode != 0:
                return None, result.stderr.decode()
            return result.stdout.decode("utf-8"), None
        except FileNotFoundError:
            return None, "potrace not found in PATH"
        except subprocess.TimeoutExpired:
            return None, "potrace timeout"

    def vectorize_with_pypotrace(self, bitmap):
        """Convert bitmap to SVG path using pypotrace library."""
        if not HAS_PYPOTRACE:
            return None, "pypotrace not available"

        try:
            # Create bitmap (potrace expects 1 for black, 0 for white)
            bm = pypotrace.Bitmap(bitmap == 0)
            path = bm.trace(
                turdsize=self.turdsize,
                alphamax=self.alphamax,
                opttolerance=self.opt_tolerance,
            )

            # Convert to SVG path data
            svg_path = self._path_to_svg(path, bitmap.shape)
            return svg_path, None
        except Exception as e:
            return None, str(e)

    def _path_to_svg(self, path, shape):
        """Convert potrace path to SVG path string."""
        # This is a simplified version; full implementation depends on pypotrace API
        return path.to_svg() if hasattr(path, "to_svg") else str(path)

    def extract_path_from_svg(self, svg_content):
        """Extract path 'd' attribute from SVG output."""
        # Find all path d attributes
        paths = re.findall(r'<path[^>]*d="([^"]*)"[^>]*', svg_content)
        return " ".join(paths) if paths else None

    def create_svg_file(self, path_data, output_path, char=None):
        """Create a clean SVG file from path data."""
        if not path_data:
            return False

        svg_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg"
     viewBox="0 0 {self.svg_size} {self.svg_size}"
     width="{self.svg_size}" height="{self.svg_size}">
  <!-- Character: {char or 'unknown'} -->
  <path d="{path_data}" fill="black"/>
</svg>"""
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(svg_content)
        return True

    def vectorize_file(self, img_path, output_path, char=None):
        """Vectorize a single image file."""
        # Preprocess
        bitmap = self.preprocess_bitmap(img_path)
        if bitmap is None:
            return False, "Cannot read image"

        # Try pypotrace first, then subprocess
        if HAS_PYPOTRACE:
            svg_content, err = self.vectorize_with_pypotrace(bitmap)
        else:
            svg_content, err = self.vectorize_with_potrace(bitmap)

        if err:
            return False, err

        # Extract path data
        path_data = self.extract_path_from_svg(svg_content)
        if not path_data:
            return False, "No path data in SVG output"

        # Create clean SVG
        success = self.create_svg_file(path_data, output_path, char)
        return success, None if success else "Failed to create SVG"

    def batch_vectorize(self, input_dir, output_dir, manifest_path=None):
        """Batch vectorize all character images in a directory.

        Args:
            input_dir: Directory with PNG character images
            output_dir: Directory for SVG output
            manifest_path: Optional path to manifest.json for char mapping
        """
        input_dir = Path(input_dir)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Load manifest if available
        char_map = {}
        if manifest_path and Path(manifest_path).exists():
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
                for item in manifest.get("characters", []):
                    char_map[item.get("unicode", "")] = item.get("char", "")

        # Process all PNGs
        image_files = sorted(input_dir.glob("*.png"))
        print(f"[INFO] Found {len(image_files)} images to vectorize")

        results = []
        failed = []

        for img_path in tqdm(image_files, desc="Vectorizing"):
            stem = img_path.stem  # e.g., U4E00
            char = char_map.get(stem, "")
            svg_path = output_dir / f"{stem}.svg"

            success, err = self.vectorize_file(str(img_path), str(svg_path), char)

            if success:
                results.append({
                    "unicode": stem,
                    "char": char,
                    "svg_path": str(svg_path)
                })
            else:
                failed.append({"unicode": stem, "error": err})

        # Save results manifest
        out_manifest = {
            "total_vectorized": len(results),
            "total_failed": len(failed),
            "characters": results,
            "failed": failed
        }
        manifest_out = output_dir / "vector_manifest.json"
        with open(manifest_out, "w", encoding="utf-8") as f:
            json.dump(out_manifest, f, ensure_ascii=False, indent=2)

        print(f"\n[OK] Vectorized {len(results)} characters")
        if failed:
            print(f"[WARN] Failed: {len(failed)} characters")

        return results, failed


def main():
    parser = argparse.ArgumentParser(description="Vectorize character bitmaps to SVG")
    parser.add_argument("--input", required=True, help="Input directory with PNG images")
    parser.add_argument("--output", default="pipeline_data/svg", help="Output SVG directory")
    parser.add_argument("--manifest", help="Manifest JSON for char mapping")
    parser.add_argument("--turdsize", type=int, default=3, help="Remove small components")
    parser.add_argument("--alphamax", type=float, default=1.0, help="Corner threshold")
    parser.add_argument("--svg-size", type=int, default=1000, help="SVG canvas size")

    args = parser.parse_args()

    vectorizer = BitmapVectorizer(
        svg_size=args.svg_size,
        turdsize=args.turdsize,
        alphamax=args.alphamax,
    )

    vectorizer.batch_vectorize(args.input, args.output, args.manifest)


if __name__ == "__main__":
    main()

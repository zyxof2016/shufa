"""
Data Preparation Module for zi2zi-style Font Generation

Creates paired training data: (source_character_image, target_style_image)
- Source: Rendered from standard font (SimSun, SimHei, etc.)
- Target: Extracted from stele rubbings / calligraphy samples

Output: Paired images in zi2zi format (side-by-side or separate dirs)
"""

import os
import glob
import json
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
import cv2
from tqdm import tqdm

# GB2312 character set (6763 characters)
GB2312_CHARS = (
    "的一是不了人我在有他这为之大来以个中上们到说国和地也子时道出会三要于"
    "下得可你年生自那后能好都然没日年于起还发成事只作当想看文无开手十用主行"
    "方又如前所本见经头面起公同工开面使从学些过样得着动对等种被体已各多全三"
    "次长么心前意种法将两高月第动实点进但此间其明力由很相最与重并入物应情指"
    "外民水去量什关部入走比系理正新向气话合特反系立量最理正新向气话合特反"
    "系立量最理正新向气话合特反系立系理正新向气话合特反系立量最理正新向气话"
    "合特反系立量最理正新向气话合特反系立量最理正新向气话合特反系立量最理正新"
    # Simplified - will be loaded from file or generated dynamically
)

# Common high-frequency characters (first 500 of GB2312, covers ~80% of text)
COMMON_CHARS = list(
    "的一是不了人我在有他这为之大来以个中上们到说国和地也子时道出会三要于"
    "下得可你年生自那后能好都然没日年于起还发成事只作当想看文无开手十用主行"
    "方又如前所本见经头面起公同工开面使从学些过样得着动对等种被体已各多全三"
    "次长么心前意种法将两高月第动实点进但此间其明力由很相最与重并入物应情指"
    "外民水去量什关部入走比系理正新向气话合特反系立系理正新向气话合特反系立"
    "量最理正新向气话合特反系立量最理正新向气话合特反系立量最理正新向气话合特"
)


def get_gb2312_chars():
    """Generate full GB2312 character list (6763 chars)."""
    chars = []
    for qu in range(16, 56):  # 区 16-55
        for wei in range(1, 95):  # 位 1-94
            try:
                b = bytes([qu + 0xA0, wei + 0xA0])
                char = b.decode('gb2312')
                if char.isprintable() and len(char) == 1:
                    chars.append(char)
            except (UnicodeDecodeError, ValueError):
                pass
    # Also add ASCII printable and common punctuation
    for c in "，。！？、；：""''【】（）《》—…·":
        if c not in chars:
            chars.append(c)
    return chars


class SourceRenderer:
    """Renders source characters from a standard font."""

    def __init__(self, font_path, img_size=128):
        """
        Args:
            font_path: Path to source font (SimSun, SimHei, NotoSansSC, etc.)
            img_size: Output image size (square)
        """
        self.img_size = img_size
        self.font_size = int(img_size * 0.8)
        try:
            self.font = ImageFont.truetype(font_path, self.font_size)
        except Exception as e:
            print(f"[WARN] Cannot load font: {e}, using default")
            self.font = ImageFont.load_default()

    def render(self, char):
        """Render a single character to a grayscale image.

        Returns:
            PIL.Image: 128x128 grayscale image with white char on black bg
        """
        img = Image.new("L", (self.img_size, self.img_size), 0)  # black bg
        draw = ImageDraw.Draw(img)

        # Get character bounding box for centering
        bbox = draw.textbbox((0, 0), char, font=self.font)
        if bbox:
            char_w = bbox[2] - bbox[0]
            char_h = bbox[3] - bbox[1]
            x = (self.img_size - char_w) // 2 - bbox[0]
            y = (self.img_size - char_h) // 2 - bbox[1]
        else:
            x = self.img_size // 4
            y = self.img_size // 6

        draw.text((x, y), char, fill=255, font=self.font)
        return img


class TargetPreprocessor:
    """Preprocesses target style images (stele rubbings / calligraphy samples)."""

    def __init__(self, img_size=128, is_rubbing=True):
        """
        Args:
            img_size: Output image size
            is_rubbing: True if input is a rubbing (black bg, white chars)
        """
        self.img_size = img_size
        self.is_rubbing = is_rubbing

    def preprocess(self, img_path):
        """Preprocess a single character image.

        Steps:
            1. Load and convert to grayscale
            2. Binarize (adaptive threshold)
            3. Denoise (morphological)
            4. Resize to target size
            5. Center in canvas
        """
        # Load
        img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return None

        # Binarize
        if self.is_rubbing:
            # Rubbing: already white-on-black, just enhance
            _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        else:
            # Manuscript: black-on-white, invert
            _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # Denoise
        kernel = np.ones((2, 2), np.uint8)
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)

        # Resize maintaining aspect ratio, then center-pad
        h, w = binary.shape
        scale = min(self.img_size * 0.75 / w, self.img_size * 0.75 / h)
        new_w, new_h = int(w * scale), int(h * scale)
        resized = cv2.resize(binary, (new_w, new_h), interpolation=cv2.INTER_AREA)

        # Center in canvas
        canvas = np.zeros((self.img_size, self.img_size), dtype=np.uint8)
        y_off = (self.img_size - new_h) // 2
        x_off = (self.img_size - new_w) // 2
        canvas[y_off:y_off + new_h, x_off:x_off + new_w] = resized

        return Image.fromarray(canvas, mode="L")


class PairBuilder:
    """Builds paired training data (source, target)."""

    def __init__(self, source_renderer, target_preprocessor, output_dir):
        self.source = source_renderer
        self.target = target_preprocessor
        self.output_dir = Path(output_dir)
        self.pairs_dir = self.output_dir / "pairs"
        self.source_dir = self.output_dir / "source"
        self.target_dir = self.output_dir / "target"

        for d in [self.pairs_dir, self.source_dir, self.target_dir]:
            d.mkdir(parents=True, exist_ok=True)

    def build_from_labeled_images(self, char_image_map, chars=None):
        """Build pairs from a mapping of {character: image_path}.

        Args:
            char_image_map: dict {char: path_to_image}
            chars: list of chars to process (default: all in map)
        """
        if chars is None:
            chars = list(char_image_map.keys())

        pairs = []
        for char in tqdm(chars, desc="Building pairs"):
            if char not in char_image_map:
                continue

            # Render source
            src_img = self.source.render(char)
            # Preprocess target
            tgt_img = self.target.preprocess(char_image_map[char])
            if tgt_img is None:
                continue

            # Save individual images
            safe_name = f"U{ord(char):04X}"  # Unicode hex as filename
            src_path = self.source_dir / f"{safe_name}.png"
            tgt_path = self.target_dir / f"{safe_name}.png"
            src_img.save(str(src_path))
            tgt_img.save(str(tgt_path))

            # Create side-by-side pair image (zi2zi format)
            pair = Image.new("L", (self.source.img_size * 2, self.source.img_size), 0)
            pair.paste(src_img, (0, 0))
            pair.paste(tgt_img, (self.source.img_size, 0))
            pair_path = self.pairs_dir / f"{safe_name}.png"
            pair.save(str(pair_path))

            pairs.append({
                "char": char,
                "unicode": f"U{ord(char):04X}",
                "source": str(src_path),
                "target": str(tgt_path),
                "pair": str(pair_path),
            })

        # Save metadata
        meta_path = self.output_dir / "dataset.json"
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump({
                "total_pairs": len(pairs),
                "source_font": self.source.font.path if hasattr(self.source.font, 'path') else "default",
                "img_size": self.source.img_size,
                "pairs": pairs,
            }, f, ensure_ascii=False, indent=2)

        print(f"\n[OK] Created {len(pairs)} pairs -> {self.output_dir}")
        return pairs

    def render_source_only(self, chars):
        """Render source characters for inference (no target needed)."""
        out_dir = self.output_dir / "source_all"
        out_dir.mkdir(parents=True, exist_ok=True)

        for char in tqdm(chars, desc="Rendering source"):
            img = self.source.render(char)
            safe_name = f"U{ord(char):04X}"
            img.save(str(out_dir / f"{safe_name}.png"))

        print(f"\n[OK] Rendered {len(chars)} source chars -> {out_dir}")
        return out_dir


def extract_chars_from_rubbing(rubbing_path, output_dir, grid_rows=4, grid_cols=5,
                                is_rubbing=True, min_size=60):
    """Extract individual character images from a rubbing photo.

    Uses grid-based extraction for stele rubbings with regular layout.

    Args:
        rubbing_path: Path to the stele rubbing image
        output_dir: Where to save extracted character images
        grid_rows, grid_cols: Grid dimensions
        is_rubbing: Whether the input is a rubbing (black bg)
        min_size: Minimum character bounding box size
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    img = cv2.imread(str(rubbing_path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        print(f"[ERROR] Cannot read: {rubbing_path}")
        return {}

    h, w = img.shape

    # Grid-based extraction
    cell_h = h // grid_rows
    cell_w = w // grid_cols
    char_images = {}
    idx = 0

    for r in range(grid_rows):
        for c in range(grid_cols):
            y1 = r * cell_h
            x1 = c * cell_w
            cell = img[y1:y1 + cell_h, x1:x1 + cell_w]

            # Binarize cell
            if is_rubbing:
                _, binary = cv2.threshold(cell, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            else:
                _, binary = cv2.threshold(cell, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

            # Find character bounding box
            coords = cv2.findNonZero(binary)
            if coords is None:
                continue
            bx, by, bw, bh = cv2.boundingRect(coords)

            if bw < min_size or bh < min_size:
                continue

            # Extract and save
            char_img = binary[by:by + bh, bx:bx + bw]
            idx += 1
            char_path = output_dir / f"char_{idx:04d}.png"
            cv2.imwrite(str(char_path), char_img)
            char_images[idx] = str(char_path)

    print(f"[OK] Extracted {len(char_images)} characters from {rubbing_path}")
    return char_images


def main():
    parser = argparse.ArgumentParser(description="Prepare training data for font generation")
    sub = parser.add_subparsers(dest="cmd")

    # Sub-command: extract - extract chars from rubbing
    p_extract = sub.add_parser("extract", help="Extract characters from stele rubbing")
    p_extract.add_argument("input", help="Path to rubbing image")
    p_extract.add_argument("-o", "--output", default="pipeline_data/extracted", help="Output dir")
    p_extract.add_argument("--rows", type=int, default=4, help="Grid rows")
    p_extract.add_argument("--cols", type=int, default=5, help="Grid cols")
    p_extract.add_argument("--is-rubbing", dest="is_rubbing", action="store_true", default=True,
                           help="Input is a rubbing (black bg, white chars)")
    p_extract.add_argument("--manuscript", dest="is_rubbing", action="store_false",
                           help="Input is a manuscript (white bg, black chars)")

    # Sub-command: build-pairs - create paired training data
    p_pairs = sub.add_parser("build-pairs", help="Build source-target pairs")
    p_pairs.add_argument("--source-font", required=True, help="Path to source font (e.g., simsun.ttc)")
    p_pairs.add_argument("--target-dir", required=True, help="Dir with target char images")
    p_pairs.add_argument("--char-map", help="JSON file mapping chars to image files")
    p_pairs.add_argument("-o", "--output", default="pipeline_data/dataset", help="Output dir")
    p_pairs.add_argument("--img-size", type=int, default=128, help="Image size")
    p_pairs.add_argument("--count", type=int, default=200, help="Number of pairs (max)")

    # Sub-command: render-source - render all source characters for inference
    p_render = sub.add_parser("render-source", help="Render source chars for inference")
    p_render.add_argument("--source-font", required=True, help="Path to source font")
    p_render.add_argument("-o", "--output", default="pipeline_data/dataset", help="Output dir")
    p_render.add_argument("--img-size", type=int, default=128, help="Image size")
    p_render.add_argument("--full", action="store_true", help="Render full GB2312 (6763 chars)")
    p_render.add_argument("--count", type=int, default=100, help="Number of chars if not --full")

    args = parser.parse_args()

    if args.cmd == "extract":
        extract_chars_from_rubbing(
            args.input, args.output,
            grid_rows=args.rows, grid_cols=args.cols,
            is_rubbing=args.is_rubbing
        )

    elif args.cmd == "build-pairs":
        source = SourceRenderer(args.source_font, img_size=args.img_size)
        target = TargetPreprocessor(img_size=args.img_size, is_rubbing=True)
        builder = PairBuilder(source, target, args.output)

        # Load char-to-image mapping
        char_map = {}
        if args.char_map:
            with open(args.char_map, "r", encoding="utf-8") as f:
                raw_map = json.load(f)
                # Resolve paths relative to target-dir
                for char, fname in raw_map.items():
                    fpath = Path(args.target_dir) / fname
                    if fpath.exists():
                        char_map[char] = str(fpath)
        else:
            # Auto-discover: assume filenames are like U4E00.png or char_0001.png
            print("[INFO] No char-map provided, auto-discovering target images...")
            print("[INFO] You need to manually label extracted images to characters.")
            print("[TIP]  Create a char_map.json like: {\"永\": \"char_0001.png\", ...}")

            # Use all PNGs in target dir (user should have labeled them)
            for fpath in sorted(Path(args.target_dir).glob("*.png")):
                stem = fpath.stem
                # Try to parse Unicode from filename (U4E00 format)
                if stem.startswith("U") and len(stem) == 5:
                    try:
                        char = chr(int(stem[1:], 16))
                        char_map[char] = str(fpath)
                    except ValueError:
                        pass

        if not char_map:
            print("[ERROR] No character-image mapping found.")
            print("[HELP] Create a char_map.json or name files as U4E00.png format")
            return

        chars = list(char_map.keys())[:args.count]
        builder.build_from_labeled_images(char_map, chars)

    elif args.cmd == "render-source":
        source = SourceRenderer(args.source_font, img_size=args.img_size)
        builder = PairBuilder(source, None, args.output)

        if args.full:
            chars = get_gb2312_chars()
            print(f"[INFO] Rendering full GB2312: {len(chars)} characters")
        else:
            chars = COMMON_CHARS[:args.count]
            print(f"[INFO] Rendering {len(chars)} common characters")

        builder.render_source_only(chars)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()

"""
TTF Font Builder - Package SVG glyphs into a TrueType font

Uses fonttools to create a proper .ttf font file from SVG character glyphs.

Usage:
    python pipeline/ttf_builder.py --svg-dir pipeline_data/svg \
        --output ou_ti_font.ttf --font-name "OuTi AI"
"""

import os
import re
import json
import argparse
from pathlib import Path
from datetime import datetime

from fontTools.ttLib import TTFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib import SVGPath
from tqdm import tqdm


class TTFBuilder:
    """Build TTF font from SVG character glyphs."""

    def __init__(self, font_name="AITiFont", family_name="AI Ti",
                 units_per_em=1000, ascent=800, descent=-200):
        """
        Args:
            font_name: PostScript name (no spaces)
            family_name: Font family name
            units_per_em: Units per em (standard: 1000)
            ascent: Ascender value
            descent: Descender value (negative)
        """
        self.font_name = font_name.replace(" ", "")
        self.family_name = family_name
        self.upem = units_per_em
        self.ascent = ascent
        self.descent = descent
        self.line_gap = 0

    def parse_svg_path(self, svg_path_str, scale=1.0, flip_y=True):
        """Parse SVG path data to a list of drawing commands.

        Returns a list of (command, points) tuples.
        """
        try:
            svg = SVGPath.fromstring(
                f'<svg xmlns="http://www.w3.org/2000/svg">'
                f'<path d="{svg_path_str}"/></svg>'
            )
            return svg
        except Exception:
            # Fallback: manual parsing
            return self._parse_path_manual(svg_path_str)

    def _parse_path_manual(self, path_str):
        """Manual SVG path parser as fallback."""
        commands = []
        # Simple regex-based parser for common SVG path commands
        tokens = re.findall(
            r'[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?',
            path_str
        )
        return tokens

    def draw_glyph(self, pen, svg_path_str, scale=1.0, svg_height=1000):
        """Draw an SVG path into a fontTools pen.

        Args:
            pen: fontTools pen to draw into
            svg_path_str: SVG path 'd' attribute
            scale: Scale factor to fit glyph into UPM
            svg_height: Original SVG canvas height (for Y-axis flipping)
        """
        # 解析SVG路径命令
        tokens = self._parse_path_manual(svg_path_str)
        i = 0
        current_cmd = None
        last_x, last_y = 0, 0
        start_x, start_y = 0, 0
        last_cx, last_cy = 0, 0  # 用于平滑曲线的控制点

        def flip_y(y):
            """SVG的Y轴向下，字体的Y轴向上，需要翻转"""
            return (svg_height - y) * scale

        def get_nums(n):
            nonlocal i
            nums = []
            while i < len(tokens) and len(nums) < n:
                try:
                    nums.append(float(tokens[i]))
                    i += 1
                except ValueError:
                    break
            return nums

        while i < len(tokens):
            token = tokens[i]
            if token.isalpha() and len(token) == 1:
                current_cmd = token
                i += 1
            elif not current_cmd:
                i += 1
                continue

            cmd = current_cmd

            # === 绝对坐标命令 ===
            if cmd == 'M':
                nums = get_nums(2)
                if len(nums) == 2:
                    last_x, last_y = nums[0], nums[1]
                    start_x, start_y = last_x, last_y
                    pen.moveTo((last_x * scale, flip_y(last_y)))

            elif cmd == 'L':
                nums = get_nums(2)
                if len(nums) == 2:
                    last_x, last_y = nums[0], nums[1]
                    pen.lineTo((last_x * scale, flip_y(last_y)))

            elif cmd == 'C':  # 绝对三次贝塞尔曲线
                nums = get_nums(6)
                if len(nums) == 6:
                    pen.curveTo(
                        (nums[0] * scale, flip_y(nums[1])),
                        (nums[2] * scale, flip_y(nums[3])),
                        (nums[4] * scale, flip_y(nums[5])),
                    )
                    last_cx, last_cy = nums[2], nums[3]
                    last_x, last_y = nums[4], nums[5]

            elif cmd == 'S':  # 绝对平滑三次贝塞尔
                nums = get_nums(4)
                if len(nums) == 4:
                    cx1 = 2 * last_x - last_cx
                    cy1 = 2 * last_y - last_cy
                    pen.curveTo(
                        (cx1 * scale, flip_y(cy1)),
                        (nums[0] * scale, flip_y(nums[1])),
                        (nums[2] * scale, flip_y(nums[3])),
                    )
                    last_cx, last_cy = nums[0], nums[1]
                    last_x, last_y = nums[2], nums[3]

            elif cmd == 'Q':  # 绝对二次贝塞尔
                nums = get_nums(4)
                if len(nums) == 4:
                    pen.qCurveTo(
                        (nums[0] * scale, flip_y(nums[1])),
                        (nums[2] * scale, flip_y(nums[3])),
                    )
                    last_cx, last_cy = nums[0], nums[1]
                    last_x, last_y = nums[2], nums[3]

            elif cmd == 'H':  # 绝对水平线
                nums = get_nums(1)
                if nums:
                    last_x = nums[0]
                    pen.lineTo((last_x * scale, flip_y(last_y)))

            elif cmd == 'V':  # 绝对垂直线
                nums = get_nums(1)
                if nums:
                    last_y = nums[0]
                    pen.lineTo((last_x * scale, flip_y(last_y)))

            # === 相对坐标命令 ===
            elif cmd == 'm':  # 相对移动
                nums = get_nums(2)
                if len(nums) == 2:
                    last_x += nums[0]
                    last_y += nums[1]
                    start_x, start_y = last_x, last_y
                    pen.moveTo((last_x * scale, flip_y(last_y)))

            elif cmd == 'l':  # 相对直线
                nums = get_nums(2)
                if len(nums) == 2:
                    last_x += nums[0]
                    last_y += nums[1]
                    pen.lineTo((last_x * scale, flip_y(last_y)))

            elif cmd == 'c':  # 相对三次贝塞尔
                nums = get_nums(6)
                if len(nums) == 6:
                    x1 = last_x + nums[0]
                    y1 = last_y + nums[1]
                    x2 = last_x + nums[2]
                    y2 = last_y + nums[3]
                    last_x += nums[4]
                    last_y += nums[5]
                    pen.curveTo(
                        (x1 * scale, flip_y(y1)),
                        (x2 * scale, flip_y(y2)),
                        (last_x * scale, flip_y(last_y)),
                    )
                    last_cx, last_cy = x2, y2

            elif cmd == 's':  # 相对平滑三次贝塞尔
                nums = get_nums(4)
                if len(nums) == 4:
                    cx1 = 2 * last_x - last_cx
                    cy1 = 2 * last_y - last_cy
                    x2 = last_x + nums[0]
                    y2 = last_y + nums[1]
                    last_x += nums[2]
                    last_y += nums[3]
                    pen.curveTo(
                        (cx1 * scale, flip_y(cy1)),
                        (x2 * scale, flip_y(y2)),
                        (last_x * scale, flip_y(last_y)),
                    )
                    last_cx, last_cy = x2, y2

            elif cmd == 'q':  # 相对二次贝塞尔
                nums = get_nums(4)
                if len(nums) == 4:
                    cx = last_x + nums[0]
                    cy = last_y + nums[1]
                    last_x += nums[2]
                    last_y += nums[3]
                    pen.qCurveTo(
                        (cx * scale, flip_y(cy)),
                        (last_x * scale, flip_y(last_y)),
                    )
                    last_cx, last_cy = cx, cy

            elif cmd == 'h':  # 相对水平线
                nums = get_nums(1)
                if nums:
                    last_x += nums[0]
                    pen.lineTo((last_x * scale, flip_y(last_y)))

            elif cmd == 'v':  # 相对垂直线
                nums = get_nums(1)
                if nums:
                    last_y += nums[0]
                    pen.lineTo((last_x * scale, flip_y(last_y)))

            elif cmd in ('Z', 'z'):  # 闭合路径
                pen.closePath()
                last_x, last_y = start_x, start_y
                current_cmd = None

            else:
                # 跳过不支持的命令
                i += 1

    def load_svg_file(self, svg_path):
        """Load and extract path data from an SVG file."""
        with open(svg_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Extract viewBox
        viewbox_match = re.search(r'viewBox="([^"]*)"', content)
        viewbox = None
        if viewbox_match:
            viewbox = [float(x) for x in viewbox_match.group(1).split()]

        # Extract path data
        paths = re.findall(r'<path[^>]*\bd="([^"]*)"[^>]*/?\s*>', content)
        if not paths:
            # Try self-closing format
            paths = re.findall(r'd="([^"]*)"', content)

        return " ".join(paths), viewbox

    def build_font(self, svg_dir, output_path, manifest_path=None):
        """Build a TTF font from a directory of SVG character glyphs.

        Args:
            svg_dir: Directory containing SVG files (named U4E00.svg etc.)
            output_path: Output .ttf file path
            manifest_path: Optional manifest for char mapping
        """
        svg_dir = Path(svg_dir)
        svg_files = sorted(svg_dir.glob("*.svg"))
        print(f"[INFO] Found {len(svg_files)} SVG glyphs")

        # Load char mapping
        char_map = {}
        if manifest_path and Path(manifest_path).exists():
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
                for item in manifest.get("characters", []):
                    code = item.get("unicode", "")
                    if code.startswith("U"):
                        unicode_val = int(code[1:], 16)
                        char_map[code] = unicode_val

        # Build glyph list: [(char_code, svg_path_str, advance_width)]
        glyphs = []
        for svg_file in tqdm(svg_files, desc="Loading glyphs"):
            stem = svg_file.stem  # e.g., U4E00
            if not stem.startswith("U"):
                continue

            try:
                unicode_val = int(stem[1:], 16)
            except ValueError:
                continue

            path_data, viewbox = self.load_svg_file(str(svg_file))
            if not path_data:
                continue

            # Calculate scale to fit UPM
            if viewbox:
                vb_width = viewbox[2]
                vb_height = viewbox[3]
                scale = self.upem / vb_width if vb_width > 0 else 1.0
            else:
                vb_height = self.upem
                scale = 1.0

            glyphs.append((unicode_val, path_data, scale, vb_height))

        if not glyphs:
            print("[ERROR] No valid glyphs found!")
            return None

        print(f"[INFO] Building font with {len(glyphs)} glyphs...")

        # Create font using FontBuilder
        fb = FontBuilder(self.upem, isTTF=True)
        fb.setupGlyphOrder([f"uni{code:04X}" for code, _, _, _ in glyphs] + [".notdef"])

        # Character to glyph mapping
        char_to_glyph = {code: f"uni{code:04X}" for code, _, _, _ in glyphs}
        fb.setupCharacterMap(char_to_glyph)

        # Setup glyph outlines
        glyph_table = {}
        metrics = {}

        for code, path_data, scale, vb_height in glyphs:
            glyph_name = f"uni{code:04X}"
            try:
                pen = TTGlyphPen(None)
                self.draw_glyph(pen, path_data, scale, svg_height=vb_height)
                glyph_table[glyph_name] = pen.glyph()
                metrics[glyph_name] = (int(self.upem * scale), 0)  # (width, lsb)
            except Exception as e:
                # Create empty glyph on error
                pen = TTGlyphPen(None)
                glyph_table[glyph_name] = pen.glyph()
                metrics[glyph_name] = (self.upem, 0)

        # Add .notdef
        glyph_table[".notdef"] = pen.glyph()
        metrics[".notdef"] = (self.upem, 0)

        fb.setupGlyf(glyph_table)
        fb.setupHorizontalMetrics(metrics)

        # Font metadata
        fb.setupHorizontalHeader(ascent=self.ascent, descent=self.descent)
        fb.setupNameTable(
            familyName=self.family_name,
            styleName="Regular",
        )
        fb.setupOS2(sTypoAscender=self.ascent, sTypoDescender=self.descent)
        fb.setupPost()

        # Add head table
        fb.setupHead(unitsPerEm=self.upem)

        # Save
        fb.font.save(str(output_path))
        print(f"\n[OK] Font saved: {output_path}")
        print(f"[OK] {len(glyphs)} glyphs, {os.path.getsize(output_path) / 1024:.1f} KB")

        return output_path


def main():
    parser = argparse.ArgumentParser(description="Build TTF font from SVG glyphs")
    parser.add_argument("--svg-dir", required=True, help="Directory with SVG files")
    parser.add_argument("--output", default="pipeline_data/font.ttf", help="Output TTF path")
    parser.add_argument("--manifest", help="Vector manifest JSON")
    parser.add_argument("--font-name", default="AITiFont", help="PostScript font name")
    parser.add_argument("--family-name", default="AI Ti Font", help="Font family name")
    parser.add_argument("--upem", type=int, default=1000, help="Units per em")

    args = parser.parse_args()

    builder = TTFBuilder(
        font_name=args.font_name,
        family_name=args.family_name,
        units_per_em=args.upem,
    )

    # Ensure output directory exists
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)

    builder.build_font(args.svg_dir, args.output, args.manifest)


if __name__ == "__main__":
    main()

"""
Shufa - Copybook Generator
"""
import io
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.colors import Color
from .config import COPYBOOK_SETTINGS, COPYBOOK_PRESETS
from .database import CharacterDatabase


class CopybookGenerator:

    def __init__(self, db: Optional[CharacterDatabase] = None,
                 settings: Optional[Dict] = None,
                 preset: Optional[str] = None):
        self.db = db or CharacterDatabase()
        self.settings = dict(COPYBOOK_SETTINGS)
        if preset and preset in COPYBOOK_PRESETS:
            self.settings.update(COPYBOOK_PRESETS[preset])
        if settings:
            self.settings.update(settings)

    def draw_grid(self, c, x, y, size, grid_type=None):
        gt = grid_type or self.settings["grid_type"]
        gc = self.settings["grid_color"]
        c.setStrokeColor(Color(gc[0], gc[1], gc[2]))
        c.setLineWidth(self.settings["grid_border_width"])
        c.rect(x, y, size, size)
        if gt == "none":
            return
        ac = self.settings["grid_aux_color"]
        c.setStrokeColor(Color(ac[0], ac[1], ac[2], ac[3]))
        c.setLineWidth(self.settings["grid_aux_width"])
        c.setDash(3, 3)
        mx, my = x + size / 2, y + size / 2
        if gt in ("tian", "mi", "hui"):
            c.line(x, my, x + size, my)
            c.line(mx, y, mx, y + size)
        if gt == "mi":
            c.setStrokeColor(Color(ac[0], ac[1], ac[2], ac[3] * 0.6))
            c.line(x, y, x + size, y + size)
            c.line(x, y + size, x + size, y)
        if gt == "hui":
            inner = size * 0.7
            off = (size - inner) / 2
            c.setStrokeColor(Color(ac[0], ac[1], ac[2], ac[3] * 0.75))
            c.rect(x + off, y + off, inner, inner)
        c.setDash()

    def draw_character(self, c, x, y, size, image_path, opacity=1.0, color=None):
        try:
            img = Image.open(image_path)
            if img.mode != "RGBA":
                img = img.convert("RGBA")
            if color is None:
                color = (0, 0, 0)
            data = img.getdata()
            new_data = []
            for item in data:
                if item[0] < 128:
                    new_data.append((int(color[0]*255), int(color[1]*255),
                                     int(color[2]*255), int(item[3]*opacity)))
                else:
                    new_data.append((255, 255, 255, 0))
            img.putdata(new_data)
            img = img.resize((int(size), int(size)), Image.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            from reportlab.lib.utils import ImageReader
            c.drawImage(ImageReader(buf), x, y, size, size, mask="auto")
        except Exception:
            pass

    def generate_page(self, c, characters, page_title=None, page_num=1,
                      total_pages=1, grid_type=None, mode="trace",
                      start_x=None, start_y=None):
        s = self.settings
        width, height = s["page_width"], s["page_height"]
        margin = s["margin"]
        grid_size = s["grid_size"]
        gap = s["grid_gap"]
        cols, rows = s["cols_per_row"], s["rows_per_page"]

        total_w = cols * grid_size + (cols - 1) * gap
        if start_x is None:
            start_x = (width - total_w) / 2
        if start_y is None:
            start_y = height - margin - 60

        if page_title:
            tc = s["title_color"]
            c.setFont("Helvetica-Bold", s["title_font_size"])
            c.setFillColor(Color(tc[0], tc[1], tc[2]))
            c.drawCentredString(width / 2, height - margin - 25, page_title)

        if s["show_page_number"]:
            c.setFont("Helvetica", 9)
            c.setFillColor(Color(0.5, 0.5, 0.5))
            txt = f"{page_num} / {total_pages}"
            if s["footer_text"]:
                txt = f"{s['footer_text']}  |  {txt}"
            c.drawCentredString(width / 2, margin - 20, txt)

        if mode == "trace":
            char_color, char_opacity = s["trace_color"], s["trace_opacity"]
        elif mode == "copy":
            char_color, char_opacity = s["copy_color"], s["copy_opacity"]
        else:
            char_color, char_opacity = None, 0

        idx = 0
        for row in range(rows):
            for col in range(cols):
                if idx >= len(characters):
                    break
                gx = start_x + col * (grid_size + gap)
                gy = start_y - (row + 1) * (grid_size + gap)
                self.draw_grid(c, gx, gy, grid_size, grid_type)
                ci = characters[idx]
                if char_opacity > 0 and ci.get("image_path"):
                    self.draw_character(c, gx, gy, grid_size,
                                       ci["image_path"],
                                       opacity=char_opacity, color=char_color)
                idx += 1
            if idx >= len(characters):
                break

    def _pages(self, n):
        per = self.settings["cols_per_row"] * self.settings["rows_per_page"]
        return max(1, (n + per - 1) // per)

    def generate_copybook(self, text, output_path, style_id="ou_ti",
                          title=None, grid_type=None, mode="trace", repeat_count=4):
        char_data = self.db.get_characters_by_text(text, style_id)
        chars = []
        for ch in text:
            if ch.strip():
                if ch in char_data and char_data[ch]:
                    p = char_data[ch][0]["image_path"]
                    chars.extend([{"char": ch, "image_path": p}] * repeat_count)
                else:
                    chars.extend([{"char": ch, "image_path": None}] * repeat_count)
        if title is None:
            sn = style_id
            for st in self.db.get_all_styles():
                if st["id"] == style_id:
                    sn = st["name"]; break
            title = f"{sn} - {text}"
        self._render(chars, output_path, title, grid_type, mode)

    def generate_from_images(self, image_paths, output_path,
                             title="书法字帖", grid_type=None, mode="trace"):
        chars = [{"image_path": p} for p in image_paths]
        self._render(chars, output_path, title, grid_type, mode)

    def _render(self, chars, output_path, title, grid_type, mode):
        s = self.settings
        c = canvas.Canvas(str(output_path), pagesize=(s["page_width"], s["page_height"]))
        per = s["cols_per_row"] * s["rows_per_page"]
        total = self._pages(len(chars))
        pn = 1
        for i in range(0, len(chars), per):
            pt = title if pn == 1 else f"{title} ({pn})"
            self.generate_page(c, chars[i:i+per], pt, pn, total, grid_type, mode)
            c.showPage()
            pn += 1
        c.save()

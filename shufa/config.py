"""
Shufa - Configuration
"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SOURCE_IMAGES_DIR = DATA_DIR / "source_images"
CHARACTERS_DIR = DATA_DIR / "characters"
COPYBOOKS_DIR = DATA_DIR / "copybooks"
DATABASE_PATH = DATA_DIR / "shufa.db"

for d in [SOURCE_IMAGES_DIR, CHARACTERS_DIR, COPYBOOKS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

IMAGE_PROCESSING = {
    "min_char_area": 500,
    "max_char_area": 100000,
    "binary_threshold": 128,
    "char_output_size": (256, 256),
    "padding_ratio": 0.1,
}

COPYBOOK_SETTINGS = {
    "page_width": 595,
    "page_height": 842,
    "margin": 50,
    "grid_size": 80,
    "grid_gap": 10,
    "cols_per_row": 5,
    "rows_per_page": 8,
    "grid_type": "tian",
    "grid_color": (0.6, 0.6, 0.6),
    "grid_aux_color": (0.8, 0.2, 0.2, 0.4),
    "grid_aux_width": 0.5,
    "grid_border_width": 1.0,
    "trace_color": (0.85, 0.15, 0.15),
    "trace_opacity": 0.25,
    "copy_color": (0.05, 0.05, 0.05),
    "copy_opacity": 1.0,
    "title_font_size": 18,
    "title_color": (0.1, 0.1, 0.1),
    "show_page_number": True,
    "footer_text": "",
}

COPYBOOK_PRESETS = {
    "beginner": {
        "grid_size": 100,
        "cols_per_row": 4,
        "rows_per_page": 6,
        "grid_type": "tian",
        "trace_opacity": 0.35,
    },
    "intermediate": {
        "grid_size": 80,
        "cols_per_row": 5,
        "rows_per_page": 8,
        "grid_type": "mi",
        "trace_opacity": 0.2,
    },
    "advanced": {
        "grid_size": 60,
        "cols_per_row": 7,
        "rows_per_page": 10,
        "grid_type": "none",
        "trace_opacity": 0.1,
    },
    "a3_large": {
        "page_width": 842,
        "page_height": 1190,
        "grid_size": 110,
        "cols_per_row": 6,
        "rows_per_page": 8,
        "margin": 60,
    },
}

CALLIGRAPHY_STYLES = {
    "ou_ti": "欧体",
    "yan_ti": "颜体",
    "liu_ti": "柳体",
    "zhao_ti": "赵体",
    "wang_xizhi": "王羲之",
    "other": "其他",
}

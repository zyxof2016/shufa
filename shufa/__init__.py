"""
书法字帖生成工具 (shufa)

从碑帖图片中提取书法单字，生成临摹字帖PDF
"""

from .preprocess import ImagePreprocessor
from .extractor import CharacterExtractor
from .database import CharacterDatabase
from .copybook import CopybookGenerator
from .config import (
    PROJECT_ROOT,
    DATA_DIR,
    SOURCE_IMAGES_DIR,
    CHARACTERS_DIR,
    COPYBOOKS_DIR,
    DATABASE_PATH,
)

__version__ = "0.1.0"
__all__ = [
    "ImagePreprocessor",
    "CharacterExtractor",
    "CharacterDatabase",
    "CopybookGenerator",
]

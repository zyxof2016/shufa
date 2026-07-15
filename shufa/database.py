"""
书法字帖生成工具 - 字库数据库管理模块
使用SQLite管理提取的书法单字图片
"""
import sqlite3
import json
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from .config import DATABASE_PATH, CALLIGRAPHY_STYLES


class CharacterDatabase:
    """书法字库数据库管理器"""
    
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DATABASE_PATH
        self._init_db()
    
    def _get_conn(self) -> sqlite3.Connection:
        """获取数据库连接"""
        return sqlite3.connect(str(self.db_path))
    
    def _init_db(self):
        """初始化数据库表结构"""
        conn = self._get_conn()
        cursor = conn.cursor()
        
        # 书法风格表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS styles (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                author TEXT,
                era TEXT,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # 碑帖来源表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                style_id TEXT,
                image_path TEXT,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (style_id) REFERENCES styles(id)
            )
        """)
        
        # 单字表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS characters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                char TEXT NOT NULL,
                style_id TEXT,
                source_id INTEGER,
                image_path TEXT NOT NULL,
                stroke_count INTEGER,
                radical TEXT,
                pinyin TEXT,
                meaning TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (style_id) REFERENCES styles(id),
                FOREIGN KEY (source_id) REFERENCES sources(id)
            )
        """)
        
        # 创建索引
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_char_char ON characters(char)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_char_style ON characters(style_id)
        """)
        
        conn.commit()
        conn.close()
    
    def add_style(self, style_id: str, name: str, 
                  author: Optional[str] = None,
                  era: Optional[str] = None,
                  description: Optional[str] = None) -> str:
        """添加书法风格"""
        conn = self._get_conn()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO styles (id, name, author, era, description)
            VALUES (?, ?, ?, ?, ?)
        """, (style_id, name, author, era, description))
        
        conn.commit()
        conn.close()
        return style_id
    
    def add_source(self, name: str, style_id: str,
                   image_path: Optional[str] = None,
                   description: Optional[str] = None) -> int:
        """添加碑帖来源"""
        conn = self._get_conn()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO sources (name, style_id, image_path, description)
            VALUES (?, ?, ?, ?)
        """, (name, style_id, image_path, description))
        
        source_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return source_id
    
    def add_character(self, char: str, image_path: str,
                      style_id: str,
                      source_id: Optional[int] = None,
                      stroke_count: Optional[int] = None,
                      radical: Optional[str] = None,
                      pinyin: Optional[str] = None,
                      meaning: Optional[str] = None) -> int:
        """添加单个字"""
        conn = self._get_conn()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO characters 
            (char, style_id, source_id, image_path, stroke_count, radical, pinyin, meaning)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (char, style_id, source_id, image_path, stroke_count, radical, pinyin, meaning))
        
        char_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return char_id
    
    def add_characters_batch(self, characters: List[Dict]) -> int:
        """
        批量添加单字
        
        characters: [{"char": "永", "image_path": "...", "style_id": "ou_ti", ...}, ...]
        """
        conn = self._get_conn()
        cursor = conn.cursor()
        
        cursor.executemany("""
            INSERT INTO characters 
            (char, style_id, source_id, image_path, stroke_count, radical, pinyin, meaning)
            VALUES (:char, :style_id, :source_id, :image_path, :stroke_count, :radical, :pinyin, :meaning)
        """, characters)
        
        count = cursor.rowcount
        conn.commit()
        conn.close()
        return count
    
    def get_character(self, char: str, 
                      style_id: Optional[str] = None) -> List[Dict]:
        """
        查询单字
        
        返回该字的所有可用图片
        """
        conn = self._get_conn()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if style_id:
            cursor.execute("""
                SELECT c.*, s.name as style_name
                FROM characters c
                JOIN styles s ON c.style_id = s.id
                WHERE c.char = ? AND c.style_id = ?
            """, (char, style_id))
        else:
            cursor.execute("""
                SELECT c.*, s.name as style_name
                FROM characters c
                JOIN styles s ON c.style_id = s.id
                WHERE c.char = ?
            """, (char,))
        
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return results
    
    def get_characters_by_text(self, text: str, 
                               style_id: Optional[str] = None) -> Dict[str, List[Dict]]:
        """
        根据文本查询所有字的图片
        
        用于字帖生成：输入 "永和九年"，返回每个字的图片列表
        """
        result = {}
        for char in text:
            if char.strip():  # 跳过空格
                chars = self.get_character(char, style_id)
                result[char] = chars
        return result
    
    def get_all_styles(self) -> List[Dict]:
        """获取所有书法风格"""
        conn = self._get_conn()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM styles ORDER BY name")
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return results
    
    def get_all_sources(self, style_id: Optional[str] = None) -> List[Dict]:
        """获取所有碑帖来源"""
        conn = self._get_conn()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if style_id:
            cursor.execute("SELECT * FROM sources WHERE style_id = ?", (style_id,))
        else:
            cursor.execute("SELECT * FROM sources")
        
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return results
    
    def get_statistics(self) -> Dict:
        """获取字库统计信息"""
        conn = self._get_conn()
        cursor = conn.cursor()
        
        # 总字数
        cursor.execute("SELECT COUNT(*) FROM characters")
        total_chars = cursor.fetchone()[0]
        
        # 不同字数
        cursor.execute("SELECT COUNT(DISTINCT char) FROM characters")
        unique_chars = cursor.fetchone()[0]
        
        # 按风格统计
        cursor.execute("""
            SELECT s.name, COUNT(c.id) 
            FROM styles s
            LEFT JOIN characters c ON s.id = c.style_id
            GROUP BY s.id
        """)
        style_stats = {row[0]: row[1] for row in cursor.fetchall()}
        
        conn.close()
        
        return {
            "total_images": total_chars,
            "unique_characters": unique_chars,
            "style_statistics": style_stats,
        }
    
    def init_default_styles(self):
        """初始化默认书法风格"""
        defaults = [
            ("ou_ti", "欧体", "欧阳询", "唐", "楷书四大家之一，以险劲著称"),
            ("yan_ti", "颜体", "颜真卿", "唐", "楷书四大家之一，雄浑大气"),
            ("liu_ti", "柳体", "柳公权", "唐", "楷书四大家之一，骨力遒劲"),
            ("zhao_ti", "赵体", "赵孟頫", "元", "楷书四大家之一，圆润流畅"),
            ("wang_xizhi", "王羲之", "王羲之", "东晋", "书圣，行书之祖"),
        ]
        
        for style_id, name, author, era, desc in defaults:
            self.add_style(style_id, name, author, era, desc)
        
        print(f"已初始化 {len(defaults)} 种书法风格")


if __name__ == "__main__":
    db = CharacterDatabase()
    db.init_default_styles()
    stats = db.get_statistics()
    print(f"字库统计: {stats}")

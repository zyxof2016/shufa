"""
碑帖数据来源工具

支持从以下来源获取碑帖单字图片:
1. 书谱网 (shufa.com) - 最全的在线书法字典
2. 美寄字体 (moage.cn) - 20万字碑帖单字
3. 汉典 (zdic.net) - 汉字字典含书法图片

注意：这些网站提供古代书法作品图片，属于公共领域，可商用。
"""
import urllib.request
import urllib.parse
import json
import re
import time
from pathlib import Path
from typing import List, Dict, Optional
import cv2
import numpy as np

from shufa.config import CHARACTERS_DIR, SOURCE_IMAGES_DIR


class SteleDataSource:
    """碑帖数据来源管理器"""

    def __init__(self):
        self.char_dir = CHARACTERS_DIR
        self.char_dir.mkdir(parents=True, exist_ok=True)

    def fetch_from_shufacom(self, char: str,
                            style: str = "kaiti",
                            output_dir: Optional[str] = None) -> Optional[str]:
        """
        从书谱网获取单个字的书法图片

        style: kaiti(楷书), xingshu(行书), caoshu(草书), lishu(隶书), zhuanshu(篆书)
        """
        try:
            # 书谱网API示例
            url = f"https://www.shufa.com/zidian/search.php?word={urllib.parse.quote(char)}"

            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            })

            with urllib.request.urlopen(req, timeout=10) as resp:
                html = resp.read().decode("utf-8", errors="ignore")

            # 解析图片URL（简化处理）
            img_pattern = r'src="([^"]*?(?:jpg|png|gif))"'
            matches = re.findall(img_pattern, html)

            if matches:
                out_dir = Path(output_dir) if output_dir else self.char_dir / "shufacom"
                out_dir.mkdir(parents=True, exist_ok=True)

                img_url = matches[0] if matches[0].startswith("http") else f"https://www.shufa.com{matches[0]}"
                output_path = out_dir / f"{ord(char):05d}.png"

                urllib.request.urlretrieve(img_url, str(output_path))
                return str(output_path)

        except Exception as e:
            print(f"Fetch failed for '{char}': {e}")

        return None

    def fetch_from_moage(self, char: str,
                         output_dir: Optional[str] = None) -> Optional[str]:
        """
        从美寄字体获取单字图片

        美寄字体收录了20万+古代书法名家单字，无版权可商用
        """
        try:
            url = f"https://www.moage.cn/font/search?word={urllib.parse.quote(char)}"

            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            })

            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read().decode("utf-8", errors="ignore")

            # 解析（美寄字体返回JSON或HTML）
            out_dir = Path(output_dir) if output_dir else self.char_dir / "moage"
            out_dir.mkdir(parents=True, exist_ok=True)

            # 尝试找图片URL
            img_pattern = r'(https?://[^"\']+?(?:jpg|png))'
            matches = re.findall(img_pattern, data)

            if matches:
                output_path = out_dir / f"{ord(char):05d}.png"
                urllib.request.urlretrieve(matches[0], str(output_path))
                return str(output_path)

        except Exception as e:
            print(f"Fetch failed for '{char}': {e}")

        return None

    def batch_fetch(self, text: str,
                    source: str = "shufacom",
                    style: str = "kaiti",
                    output_dir: Optional[str] = None) -> List[str]:
        """
        批量获取文字对应的书法图片

        source: "shufacom" 或 "moage"
        """
        results = []
        out_dir = output_dir or str(self.char_dir / source)

        for char in text:
            if not char.strip():
                continue

            print(f"获取: {char} ...", end=" ")

            if source == "shufacom":
                path = self.fetch_from_shufacom(char, style, out_dir)
            elif source == "moage":
                path = self.fetch_from_moage(char, out_dir)
            else:
                path = None

            if path:
                results.append(path)
                print("OK")
            else:
                print("FAILED")

            time.sleep(0.5)  # 避免请求过快

        print(f"\n成功获取 {len(results)}/{len(text)} 个字")
        return results


class SyntheticRubbingGenerator:
    """
    合成碑帖拓片生成器

    用于测试和演示，生成模拟的真实碑帖拓片
    包含网格排列的"字"，可以被提取器正确分割
    """

    @staticmethod
    def create_grid_rubbing(rows: int = 4, cols: int = 5,
                            char_size: int = 100,
                            output_path: Optional[str] = None) -> np.ndarray:
        """
        创建网格排列的模拟碑帖拓片

        黑底白字（模拟真实拓片效果）
        """
        margin = 20
        gap = 10
        width = cols * (char_size + gap) + gap + 2 * margin
        height = rows * (char_size + gap) + gap + 2 * margin

        # 黑底
        img = np.zeros((height, width), dtype=np.uint8)

        # 添加轻微纹理（模拟石碑表面）
        noise = np.random.randint(0, 15, img.shape, dtype=np.uint8)
        img = cv2.add(img, noise)

        # 在每个格子位置画"字"
        for r in range(rows):
            for c in range(cols):
                x = margin + gap + c * (char_size + gap)
                y = margin + gap + r * (char_size + gap)

                # 画一个模拟汉字的结构
                center_x = x + char_size // 2
                center_y = y + char_size // 2

                # 外框（模拟字的大致范围）
                stroke_width = max(2, char_size // 25)

                # 横画
                h_y = center_y
                cv2.line(img, (x + 15, h_y), (x + char_size - 15, h_y),
                        200, stroke_width)

                # 竖画
                cv2.line(img, (center_x, y + 15), (center_x, y + char_size - 15),
                        200, stroke_width)

                # 撇
                cv2.line(img, (center_x, h_y),
                        (x + 20, y + char_size - 15), 180, stroke_width)

                # 捺
                cv2.line(img, (center_x, h_y),
                        (x + char_size - 20, y + char_size - 15), 180, stroke_width)

                # 点（不同位置增加变化）
                dot_x = x + 25 + (r * 7 + c * 11) % 30
                dot_y = y + 20 + (r * 13 + c * 5) % 20
                cv2.circle(img, (dot_x, dot_y), stroke_width + 1, 200, -1)

                # 额外的横或竖（增加变化）
                if (r + c) % 3 == 0:
                    cv2.line(img, (x + 20, y + 30),
                            (x + char_size - 20, y + 30), 170, stroke_width)
                elif (r + c) % 3 == 1:
                    cv2.line(img, (x + 30, y + 20),
                            (x + 30, y + char_size - 20), 170, stroke_width)

        if output_path:
            cv2.imwrite(str(output_path), img)

        return img

    @staticmethod
    def create_single_char_images(count: int = 20,
                                  size: int = 256,
                                  output_dir: Optional[str] = None) -> List[str]:
        """
        创建单字图片（白底黑字），模拟已提取的书法字

        用于测试字帖生成功能
        """
        out_dir = Path(output_dir) if output_dir else CHARACTERS_DIR / "synthetic"
        out_dir.mkdir(parents=True, exist_ok=True)

        paths = []
        for i in range(count):
            img = np.ones((size, size), dtype=np.uint8) * 255

            # 随机种子保证每个字不同
            np.random.seed(42 + i)

            stroke_w = max(3, size // 30)
            cx, cy = size // 2, size // 2
            pad = size // 6

            # 横画
            hy = cy + np.random.randint(-10, 10)
            cv2.line(img, (pad, hy), (size - pad, hy), 0, stroke_w)

            # 竖画
            vx = cx + np.random.randint(-10, 10)
            cv2.line(img, (vx, pad), (vx, size - pad), 0, stroke_w)

            # 撇
            cv2.line(img, (cx, cy), (pad + 10, size - pad - 10), 0, stroke_w - 1)

            # 捺
            cv2.line(img, (cx, cy), (size - pad - 10, size - pad - 10), 0, stroke_w - 1)

            # 点
            dx = pad + np.random.randint(10, 40)
            dy = pad + np.random.randint(10, 30)
            cv2.circle(img, (dx, dy), stroke_w, 0, -1)

            # 额外笔画变化
            extra = i % 4
            if extra == 0:
                cv2.line(img, (pad, pad + 20), (size - pad, pad + 20), 0, stroke_w - 2)
            elif extra == 1:
                cv2.line(img, (pad + 20, pad), (pad + 20, size - pad), 0, stroke_w - 2)
            elif extra == 2:
                cv2.line(img, (cx - 30, pad + 30), (cx + 30, size - pad - 30), 0, stroke_w - 2)
            else:
                cv2.line(img, (cx + 30, pad + 30), (cx - 30, size - pad - 30), 0, stroke_w - 2)

            # 轻微纹理
            noise = np.random.randint(245, 255, img.shape, dtype=np.uint8)
            mask = img < 128
            img = np.where(mask, img, noise)

            path = out_dir / f"syn_{i:03d}.png"
            cv2.imwrite(str(path), img)
            paths.append(str(path))

        return paths


if __name__ == "__main__":
    print("Generating synthetic test data...")

    gen = SyntheticRubbingGenerator()

    # 生成模拟碑帖拓片
    rubbing_path = SOURCE_IMAGES_DIR / "test_rubbing.png"
    gen.create_grid_rubbing(4, 5, output_path=str(rubbing_path))
    print(f"Rubbing: {rubbing_path}")

    # 生成单字图片
    char_paths = gen.create_single_char_images(20)
    print(f"Characters: {len(char_paths)} images")

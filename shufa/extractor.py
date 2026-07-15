"""
书法字帖生成工具 - 单字提取模块
从处理后的碑帖图片中提取单个汉字
"""
import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple, Optional, Dict
from .preprocess import ImagePreprocessor
from .config import IMAGE_PROCESSING


class CharacterExtractor:
    """书法单字提取器"""
    
    def __init__(self):
        self.preprocessor = ImagePreprocessor()
        self.settings = IMAGE_PROCESSING
    
    def extract_by_projection(self, binary_img: np.ndarray, 
                              min_gap: int = 10) -> List[Tuple[int, int, int, int]]:
        """
        使用投影法分割单字
        
        原理：
        1. 水平投影找到行
        2. 垂直投影找到每行中的字
        
        返回: [(x, y, w, h), ...] 单字的边界框列表
        """
        h, w = binary_img.shape
        
        # 反转：黑色为前景
        inverted = 255 - binary_img
        
        # 水平投影（找行）
        horizontal_proj = np.sum(inverted, axis=1)
        
        # 找行的边界
        rows = []
        in_row = False
        row_start = 0
        
        for i in range(h):
            if horizontal_proj[i] > w * 0.01:  # 有墨迹
                if not in_row:
                    row_start = i
                    in_row = True
            else:
                if in_row:
                    rows.append((row_start, i))
                    in_row = False
        
        if in_row:
            rows.append((row_start, h))
        
        # 对每一行做垂直投影（找字）
        char_boxes = []
        
        for row_start, row_end in rows:
            row_img = inverted[row_start:row_end, :]
            vertical_proj = np.sum(row_img, axis=0)
            
            # 找字的边界
            in_char = False
            char_start = 0
            
            for j in range(w):
                if vertical_proj[j] > (row_end - row_start) * 0.01:
                    if not in_char:
                        char_start = j
                        in_char = True
                else:
                    if in_char:
                        # 计算字的高度和宽度
                        char_h = row_end - row_start
                        char_w = j - char_start
                        
                        # 过滤不合理的尺寸
                        if (self.settings["min_char_area"] <= 
                            char_w * char_h <= self.settings["max_char_area"]):
                            char_boxes.append((char_start, row_start, char_w, char_h))
                        
                        in_char = False
            
            if in_char:
                char_h = row_end - row_start
                char_w = w - char_start
                if (self.settings["min_char_area"] <= 
                    char_w * char_h <= self.settings["max_char_area"]):
                    char_boxes.append((char_start, row_start, char_w, char_h))
        
        return char_boxes
    
    def extract_by_contours(self, binary_img: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """
        使用轮廓检测提取单字
        
        适用于字与字之间有明显间距的情况
        """
        # 反转图像（OpenCV找轮廓需要白色前景）
        inverted = 255 - binary_img
        
        # 膨胀连接相邻笔画
        kernel = np.ones((5, 5), np.uint8)
        dilated = cv2.dilate(inverted, kernel, iterations=2)
        
        # 找轮廓
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, 
                                       cv2.CHAIN_APPROX_SIMPLE)
        
        char_boxes = []
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            area = w * h
            
            if (self.settings["min_char_area"] <= area <= self.settings["max_char_area"]):
                char_boxes.append((x, y, w, h))
        
        # 按位置排序（从上到下，从右到左 - 传统书写顺序）
        char_boxes.sort(key=lambda b: (b[1] // 100, -b[0]))
        
        return char_boxes
    
    def extract_by_grid(self, binary_img: np.ndarray, 
                        rows: int, cols: int) -> List[Tuple[int, int, int, int]]:
        """
        使用网格法分割单字
        
        适用于规整排列的碑帖（如九成宫）
        需要指定行数和列数
        """
        h, w = binary_img.shape
        cell_h = h // rows
        cell_w = w // cols
        
        char_boxes = []
        for r in range(rows):
            for c in range(cols):
                x = c * cell_w
                y = r * cell_h
                char_boxes.append((x, y, cell_w, cell_h))
        
        return char_boxes
    
    def crop_character(self, img: np.ndarray, 
                       box: Tuple[int, int, int, int],
                       padding: int = 5) -> np.ndarray:
        """裁剪单个字并添加padding"""
        x, y, w, h = box
        h_img, w_img = img.shape[:2]
        
        # 添加padding
        x1 = max(0, x - padding)
        y1 = max(0, y - padding)
        x2 = min(w_img, x + w + padding)
        y2 = min(h_img, y + h + padding)
        
        return img[y1:y2, x1:x2]
    
    def extract_all_characters(self, image_path: str,
                              method: str = "projection",
                              grid_rows: Optional[int] = None,
                              grid_cols: Optional[int] = None,
                              output_dir: Optional[str] = None,
                              is_rubbing: bool = True) -> Dict[str, np.ndarray]:
        """
        完整的单字提取流程
        
        参数:
            image_path: 输入图片路径
            method: 分割方法 ("projection", "contours", "grid")
            grid_rows: 网格行数（method="grid"时使用）
            grid_cols: 网格列数（method="grid"时使用）
            output_dir: 输出目录
            is_rubbing: 是否是拓片（影响预处理方式）
        
        返回:
            Dict[字符序号, 单字图片]
        """
        # 预处理
        if is_rubbing:
            processed = self.preprocessor.preprocess_rubbing(image_path)
        else:
            processed = self.preprocessor.preprocess_manuscript(image_path)
        
        # 分割
        if method == "projection":
            boxes = self.extract_by_projection(processed)
        elif method == "contours":
            boxes = self.extract_by_contours(processed)
        elif method == "grid":
            if grid_rows is None or grid_cols is None:
                raise ValueError("网格法需要指定 grid_rows 和 grid_cols")
            boxes = self.extract_by_grid(processed, grid_rows, grid_cols)
        else:
            raise ValueError(f"未知的分割方法: {method}")
        
        # 裁剪并归一化
        characters = {}
        target_size = self.settings["char_output_size"]
        padding_ratio = self.settings["padding_ratio"]
        
        for i, box in enumerate(boxes):
            char_img = self.crop_character(processed, box)
            
            # 归一化尺寸
            normalized = self.preprocessor.normalize_size(
                char_img, target_size, padding_ratio
            )
            
            char_id = f"char_{i:04d}"
            characters[char_id] = normalized
            
            # 保存
            if output_dir:
                output_path = Path(output_dir)
                output_path.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(output_path / f"{char_id}.png"), normalized)
        
        return characters
    
    def preview_extraction(self, image_path: str, 
                          output_path: str,
                          method: str = "projection",
                          is_rubbing: bool = True):
        """
        预览提取效果（在原图上画出检测框）
        
        用于调试和验证分割效果
        """
        # 加载原图
        original = cv2.imread(str(image_path))
        if original is None:
            raise ValueError(f"无法加载图片: {image_path}")
        
        # 预处理
        if is_rubbing:
            processed = self.preprocessor.preprocess_rubbing(image_path)
        else:
            processed = self.preprocessor.preprocess_manuscript(image_path)
        
        # 分割
        if method == "projection":
            boxes = self.extract_by_projection(processed)
        else:
            boxes = self.extract_by_contours(processed)
        
        # 在原图上画框
        for i, (x, y, w, h) in enumerate(boxes):
            cv2.rectangle(original, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(original, str(i), (x, y - 5),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        
        cv2.imwrite(output_path, original)
        print(f"预览已保存到: {output_path}")
        print(f"检测到 {len(boxes)} 个字")


if __name__ == "__main__":
    extractor = CharacterExtractor()
    print("单字提取模块已加载")
    print("可用方法:")
    print("  - extract_by_projection(img)  # 投影法分割")
    print("  - extract_by_contours(img)    # 轮廓法分割")
    print("  - extract_by_grid(img, rows, cols)  # 网格法分割")
    print("  - extract_all_characters(path)  # 完整提取流程")

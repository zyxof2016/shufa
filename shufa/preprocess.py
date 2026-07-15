"""
书法字帖生成工具 - 图片预处理模块
处理碑帖拓片图片，进行降噪、二值化、增强等操作
"""
import cv2
import numpy as np
from pathlib import Path
from typing import Optional, Tuple


class ImagePreprocessor:
    """碑帖图片预处理器"""
    
    def __init__(self):
        pass
    
    def load_image(self, image_path: str) -> np.ndarray:
        """加载图片"""
        img = cv2.imread(str(image_path))
        if img is None:
            raise ValueError(f"无法加载图片: {image_path}")
        return img
    
    def to_grayscale(self, img: np.ndarray) -> np.ndarray:
        """转换为灰度图"""
        if len(img.shape) == 3:
            return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        return img
    
    def denoise(self, img: np.ndarray, kernel_size: int = 3) -> np.ndarray:
        """
        降噪处理
        使用中值滤波去除碑帖拓片的噪点
        """
        return cv2.medianBlur(img, kernel_size)
    
    def binarize(self, img: np.ndarray, threshold: int = 128, 
                 invert: bool = True) -> np.ndarray:
        """
        二值化处理
        
        对于黑底白字的拓片，需要反转（invert=True）
        对于白底黑字的书法，不需要反转（invert=False）
        """
        gray = self.to_grayscale(img)
        
        # 自适应阈值，更好地处理不均匀的碑帖
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )
        
        if invert:
            # 拓片是黑底白字，需要反转成白底黑字
            binary = 255 - binary
        
        return binary
    
    def enhance_contrast(self, img: np.ndarray, 
                         clip_limit: float = 2.0) -> np.ndarray:
        """
        对比度增强
        使用CLAHE（自适应直方图均衡化）
        """
        gray = self.to_grayscale(img)
        clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(8, 8))
        return clahe.apply(gray)
    
    def remove_border(self, img: np.ndarray, border_ratio: float = 0.02) -> np.ndarray:
        """去除图片边缘的边框"""
        h, w = img.shape[:2]
        border_h = int(h * border_ratio)
        border_w = int(w * border_ratio)
        return img[border_h:h-border_h, border_w:w-border_w]
    
    def preprocess_rubbing(self, image_path: str, 
                          output_path: Optional[str] = None) -> np.ndarray:
        """
        完整的碑帖拓片预处理流程
        
        1. 加载图片
        2. 去边框
        3. 转灰度
        4. 对比度增强
        5. 降噪
        6. 二值化（反转）
        """
        # 加载
        img = self.load_image(image_path)
        
        # 去边框
        img = self.remove_border(img)
        
        # 对比度增强
        img = self.enhance_contrast(img)
        
        # 降噪
        img = self.denoise(img)
        
        # 二值化并反转（拓片黑底白字 → 白底黑字）
        img = self.binarize(img, invert=True)
        
        # 保存结果
        if output_path:
            cv2.imwrite(str(output_path), img)
        
        return img
    
    def preprocess_manuscript(self, image_path: str,
                             output_path: Optional[str] = None) -> np.ndarray:
        """
        墨迹书法（白底黑字）预处理流程
        
        1. 加载图片
        2. 转灰度
        3. 对比度增强
        4. 降噪
        5. 二值化（不反转）
        """
        img = self.load_image(image_path)
        img = self.enhance_contrast(img)
        img = self.denoise(img)
        img = self.binarize(img, invert=False)
        
        if output_path:
            cv2.imwrite(str(output_path), img)
        
        return img
    
    def normalize_size(self, img: np.ndarray, 
                       target_size: Tuple[int, int] = (256, 256),
                       padding_ratio: float = 0.1) -> np.ndarray:
        """
        将单字图片归一化到标准尺寸，并添加边距
        
        保持原始比例，四周添加padding
        """
        h, w = img.shape[:2]
        
        # 计算可用区域（去除padding）
        available_size = int(target_size[0] * (1 - 2 * padding_ratio))
        
        # 计算缩放比例，保持宽高比
        scale = min(available_size / w, available_size / h)
        new_w, new_h = int(w * scale), int(h * scale)
        
        # 缩放
        resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
        
        # 创建带padding的画布
        canvas = np.ones((target_size[1], target_size[0]), dtype=np.uint8) * 255
        
        # 居中放置
        x_offset = (target_size[0] - new_w) // 2
        y_offset = (target_size[1] - new_h) // 2
        canvas[y_offset:y_offset+new_h, x_offset:x_offset+new_w] = resized
        
        return canvas


if __name__ == "__main__":
    # 测试代码
    processor = ImagePreprocessor()
    print("图片预处理模块已加载")
    print("可用方法:")
    print("  - preprocess_rubbing(image_path)  # 处理碑帖拓片")
    print("  - preprocess_manuscript(image_path)  # 处理墨迹书法")
    print("  - normalize_size(img)  # 归一化单字尺寸")

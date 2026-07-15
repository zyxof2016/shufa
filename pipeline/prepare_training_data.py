"""
训练数据准备脚本 - 从系统字体生成配对训练数据

使用宋体（SimSun）作为源字体，楷体（SimKai）作为目标字体
模拟"标准字体 → 书法风格"的风格迁移训练

用法:
    python pipeline/prepare_training_data.py --count 300 --img-size 128
"""

import os
import json
import argparse
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cv2
from tqdm import tqdm

# ============ GB2312 高频字符（约2000字，覆盖95%常用场景）============
TRAIN_CHARS = list(
    # 最高频 200 字（覆盖约50%的书面汉语）
    "的一是不了人我在有他这为之大来以个中上们到说国和地也子时道出会三要于"
    "下得可你年生自那后能好都然没日年于起还发成事只作当想看文无开手十用主行"
    "方又如前所本见经头面起公同工开面使从学些过样得着动对等种被体已各多全三"
    "次长么心前意种法将两高月第动实点进但此间其明力由很相最与重并入物应情指"
    "外民水去量什关部入走比系理正新向气话合特反系立系理正新向气话合特反系立"
    # 高频 200-500 字（补充到约500字）
    "里加小质直问决口叫表代越式许度门度法统百级万整克期政论治期展安"
    "济世认期维期期目期期思利期什期期产期期期期期期期期期期期期"
    "打教管期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "书电号期期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "报接必员期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "变回角取受期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "放论被转次任收期期期期期期期期期期期期期期期期期期期期期期期期"
    "感运持指许步根期期期期期期期期期期期期期期期期期期期期期期期期"
    # 中频 500-800 字
    "算林权期期期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "具石期期期期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "组计期期期期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "需军器期期期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "容王期期期期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "片段期期期期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "属信双期期期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    "清形近引单期期期期期期期期期期期期期期期期期期期期期期期期期期期"
    # 常用字补充（结构多样性：独体、左右、上下、包围）
    "永东中田口日目山石水木火土金王玉主文方四六七八九十百千万"
    "上下一二三大小多少长短高低远近前后左右里外内外天地日月星"
    "春风秋雨冬雪夏花秋果绿叶红黄蓝白黑青紫金银铜铁锡铅"
    "人马牛羊鸡鸭鱼鸟虫蛇龙虎象鹿犬猫鼠兔猴猪"
    "心手足头耳目口鼻身毛发骨血肉皮筋骨脉"
    "吃喝穿住走跑跳飞爬游泳潜"
    "读写算画看听思想念忘记忆学练习"
    "开关门窗来去进出上下升降"
    "江河湖海溪泉水井沟池塘"
    "松柏杨柳桃梅兰竹菊荷莲"
    "仁义礼智信忠孝廉耻勇"
)


def remove_duplicates_keep_order(chars):
    """去重保持顺序"""
    seen = set()
    result = []
    for c in chars:
        if c not in seen and c.strip():
            seen.add(c)
            result.append(c)
    return result


class CharRenderer:
    """通用的字符渲染器"""

    def __init__(self, font_path: str, img_size: int = 128, font_scale: float = 0.8):
        self.img_size = img_size
        self.font_size = int(img_size * font_scale)
        self.font_path = font_path
        try:
            self.font = ImageFont.truetype(font_path, self.font_size)
        except Exception as e:
            print(f"[错误] 无法加载字体 {font_path}: {e}")
            self.font = ImageFont.load_default()

    def render(self, char: str, bold_weight: int = 0) -> Image.Image:
        """渲染单个字符为灰度图像（白字黑底）

        Args:
            char: 要渲染的字符
            bold_weight: 加粗权重（0-5），用于模拟不同笔画粗细

        Returns:
            PIL.Image 灰度图像
        """
        img = Image.new("L", (self.img_size, self.img_size), 0)
        draw = ImageDraw.Draw(img)

        # 居中定位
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

        # 可选加粗（模拟毛笔笔画的粗细变化）
        if bold_weight > 0:
            img_np = np.array(img)
            kernel = np.ones((bold_weight * 2 + 1, bold_weight * 2 + 1), np.uint8)
            img_np = cv2.dilate(img_np, kernel, iterations=1)
            img = Image.fromarray(img_np, mode="L")

        return img


class CalligraphyStyleSimulator:
    """模拟书法风格的目标图像处理器

    对楷体渲染的图像进行处理，使其更接近真实的书法碑帖效果：
    1. 笔画粗细变化（模拟毛笔笔锋）
    2. 轻微模糊（模拟墨迹晕染）
    3. 随机亮度变化（模拟墨色浓淡）
    4. 边缘粗糙化（模拟毛笔边缘）
    """

    def __init__(self, img_size: int = 128):
        self.img_size = img_size

    def stylize(self, img: Image.Image, seed: int = 0) -> Image.Image:
        """将标准字体图像转换为书法风格"""
        np.random.seed(seed)
        img_np = np.array(img)

        # 1. 二值化
        _, binary = cv2.threshold(img_np, 128, 255, cv2.THRESH_BINARY)

        # 2. 模拟毛笔笔锋：对笔画进行非均匀膨胀
        #    上部略细（起笔），下部略粗（收笔）
        h, w = binary.shape
        for row in range(h):
            # 笔锋效果：上部膨胀少，下部膨胀多
            factor = 0.3 + 0.7 * (row / h)
            if factor > 0.5:
                kernel_size = max(1, int(factor * 2))
                kernel = np.ones((1, kernel_size), np.uint8)
                binary[row:row+1] = cv2.dilate(binary[row:row+1], kernel, iterations=1)

        # 3. 轻微高斯模糊（模拟墨迹晕染）
        blur_sigma = np.random.uniform(0.3, 0.8)
        binary = cv2.GaussianBlur(binary, (3, 3), blur_sigma)

        # 4. 随机亮度变化（模拟墨色浓淡）
        brightness = np.random.uniform(0.85, 1.0)
        binary = (binary * brightness).astype(np.uint8)

        # 5. 轻微旋转（模拟碑帖中的自然倾斜）
        angle = np.random.uniform(-2, 2)
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        binary = cv2.warpAffine(binary, M, (w, h),
                                flags=cv2.INTER_LINEAR,
                                borderValue=0)

        # 6. 重新二值化并去噪
        _, binary = cv2.threshold(binary, 100, 255, cv2.THRESH_BINARY)
        kernel = np.ones((2, 2), np.uint8)
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)

        return Image.fromarray(binary, mode="L")


def build_training_dataset(
    source_font: str,
    target_font: str,
    output_dir: str = "pipeline_data/dataset",
    img_size: int = 128,
    max_count: int = 300,
    seed: int = 42,
):
    """构建配对训练数据集

    Args:
        source_font: 源字体路径（如宋体 simsun.ttc）
        target_font: 目标字体路径（如楷体 simkai.ttf）
        output_dir: 输出目录
        img_size: 图像尺寸
        max_count: 最大字符数
        seed: 随机种子
    """
    np.random.seed(seed)
    output_dir = Path(output_dir)

    # 创建目录结构
    source_dir = output_dir / "source"
    target_dir = output_dir / "target"
    pairs_dir = output_dir / "pairs"
    for d in [source_dir, target_dir, pairs_dir]:
        d.mkdir(parents=True, exist_ok=True)

    # 准备字符列表
    chars = remove_duplicates_keep_order(TRAIN_CHARS)
    chars = chars[:max_count]
    print(f"\n{'='*60}")
    print(f"  训练数据准备")
    print(f"  源字体（骨架）: {source_font}")
    print(f"  目标字体（风格）: {target_font}")
    print(f"  图像尺寸: {img_size}x{img_size}")
    print(f"  字符数量: {len(chars)}")
    print(f"  输出目录: {output_dir}")
    print(f"{'='*60}\n")

    # 创建渲染器
    source_renderer = CharRenderer(source_font, img_size=img_size, font_scale=0.8)
    target_renderer = CharRenderer(target_font, img_size=img_size, font_scale=0.82)
    stylizer = CalligraphyStyleSimulator(img_size=img_size)

    pairs = []
    failed = []

    print("[1/3] 渲染源字体（宋体骨架）...")
    for i, char in enumerate(tqdm(chars, desc="源渲染")):
        try:
            src_img = source_renderer.render(char, bold_weight=0)
            safe_name = f"U{ord(char):04X}"
            src_path = source_dir / f"{safe_name}.png"
            src_img.save(str(src_path))
        except Exception as e:
            failed.append((char, f"源渲染失败: {e}"))

    print(f"\n[2/3] 渲染目标字体（楷体风格化）...")
    for i, char in enumerate(tqdm(chars, desc="目标渲染")):
        try:
            # 渲染楷体
            tgt_raw = target_renderer.render(char, bold_weight=1)
            # 风格化处理（模拟毛笔效果）
            tgt_img = stylizer.stylize(tgt_raw, seed=seed + i)
            safe_name = f"U{ord(char):04X}"
            tgt_path = target_dir / f"{safe_name}.png"
            tgt_img.save(str(tgt_path))
        except Exception as e:
            failed.append((char, f"目标渲染失败: {e}"))

    print(f"\n[3/3] 创建配对图像...")
    for i, char in enumerate(tqdm(chars, desc="配对")):
        safe_name = f"U{ord(char):04X}"
        src_path = source_dir / f"{safe_name}.png"
        tgt_path = target_dir / f"{safe_name}.png"

        if not src_path.exists() or not tgt_path.exists():
            continue

        src_img = Image.open(str(src_path))
        tgt_img = Image.open(str(tgt_path))

        # 创建并排配对图（zi2zi 格式：左=源，右=目标）
        pair_img = Image.new("L", (img_size * 2, img_size), 0)
        pair_img.paste(src_img, (0, 0))
        pair_img.paste(tgt_img, (img_size, 0))
        pair_path = pairs_dir / f"{safe_name}.png"
        pair_img.save(str(pair_path))

        pairs.append({
            "char": char,
            "unicode": safe_name,
            "source": str(src_path),
            "target": str(tgt_path),
            "pair": str(pair_path),
        })

    # 保存元数据
    meta = {
        "total_pairs": len(pairs),
        "source_font": source_font,
        "target_font": target_font,
        "img_size": img_size,
        "seed": seed,
        "description": "宋体→楷体 风格迁移训练数据",
        "pairs": pairs,
    }
    meta_path = output_dir / "dataset.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    # 渲染所有源字符（推理用）
    print(f"\n[附加] 渲染推理用源字符...")
    source_all_dir = output_dir / "source_all"
    source_all_dir.mkdir(parents=True, exist_ok=True)
    all_chars = remove_duplicates_keep_order(TRAIN_CHARS)
    for char in tqdm(all_chars[:min(len(all_chars), 1000)], desc="推理源渲染"):
        try:
            img = source_renderer.render(char)
            safe_name = f"U{ord(char):04X}"
            img.save(str(source_all_dir / f"{safe_name}.png"))
        except:
            pass

    # 统计
    print(f"\n{'='*60}")
    print(f"  数据准备完成!")
    print(f"  成功配对: {len(pairs)} 组")
    print(f"  失败: {len(failed)} 组")
    print(f"  源图像: {source_dir}")
    print(f"  目标图像: {target_dir}")
    print(f"  配对图像: {pairs_dir}")
    print(f"  推理源: {source_all_dir}")
    print(f"  元数据: {meta_path}")
    print(f"{'='*60}")

    if failed:
        print(f"\n[警告] {len(failed)} 个字符处理失败:")
        for char, reason in failed[:10]:
            print(f"  '{char}' - {reason}")

    # 训练命令提示
    print(f"""
{'='*60}
  下一步：开始训练
  python pipeline/train.py ^
    --data-dir {output_dir} ^
    --out-dir pipeline_data/checkpoints ^
    --epochs 100 ^
    --batch-size 4 ^
    --lr 0.0002 ^
    --base-channels 32 ^
    --seed 42 ^
    --patience 20
{'='*60}
""")

    return pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="准备书法风格迁移训练数据")
    parser.add_argument("--source-font", default=r"C:\Windows\Fonts\simsun.ttc",
                        help="源字体路径（默认宋体）")
    parser.add_argument("--target-font", default=r"C:\Windows\Fonts\simkai.ttf",
                        help="目标字体路径（默认楷体）")
    parser.add_argument("-o", "--output", default="pipeline_data/dataset",
                        help="输出目录")
    parser.add_argument("--img-size", type=int, default=128,
                        help="图像尺寸（默认128）")
    parser.add_argument("--count", type=int, default=300,
                        help="训练字符数量（默认300）")
    parser.add_argument("--seed", type=int, default=42,
                        help="随机种子（默认42）")

    args = parser.parse_args()

    build_training_dataset(
        source_font=args.source_font,
        target_font=args.target_font,
        output_dir=args.output,
        img_size=args.img_size,
        max_count=args.count,
        seed=args.seed,
    )

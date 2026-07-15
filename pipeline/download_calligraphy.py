"""
从权威来源下载书法数据集并集成到训练 pipeline

数据源:
1. Chinese Calligraphy Dataset (GitHub: zhuojg/chinese-calligraphy-dataset)
   - 138,499 张书法单字图片
   - 19 位书法家
   - 7,328 个不同汉字
   - 下载: Google Drive (747MB)

2. 百度 AI Studio / 天池 数据集
   - 20 位书法家
   - 每个书法家 1000-7000 张图像
   - 国内访问更方便

3. 书法字典网站爬取（备用方案）
   - 从 shufazidian.com 爬取单字图片
   - 无需下载大文件
   - 速度较慢但可用

用法:
    python pipeline/download_calligraphy.py                    # 尝试自动下载
    python pipeline/download_calligraphy.py --scrape 200       # 从网站爬取200个字
    python pipeline/download_calligraphy.py --skip-download    # 仅处理已下载数据
"""

import os
import io
import sys
import json
import zipfile
import argparse
import numpy as np
from pathlib import Path
from PIL import Image
import cv2
from tqdm import tqdm

# Google Drive 文件ID
GOOGLE_DRIVE_FILE_ID = "1k849yUZkUfBupZT0kRR2ZzJ5g89yLw"
DATASET_ZIP_NAME = "chinese-calligraphy-dataset.zip"
DATASET_DIR = "pipeline_data/calligraphy_raw"

# 19 位书法家列表（来自原始数据集）
CALLIGRAPHERS = [
    "颜真卿", "柳公权", "欧阳询", "赵孟頫", "王羲之",
    "米芾", "褚遂良", "智永", "怀素", "张旭",
    "虞世南", "钟繇", "王献之", "苏轼", "黄庭坚",
    "蔡襄", "文徵明", "董其昌", "祝允明",
]


def download_from_google_drive(file_id: str, output_path: str):
    """从 Google Drive 下载大文件（使用 gdown 库处理确认页面）"""
    print(f"[下载] Google Drive 文件: {file_id}")
    print(f"[下载] 输出: {output_path}")
    print(f"[下载] 预计大小: ~747 MB")

    # 优先使用 gdown（专为 Google Drive 大文件设计）
    try:
        import gdown
        url = f"https://drive.google.com/uc?id={file_id}"
        print("[下载] 正在使用 gdown 连接 Google Drive...")
        gdown.download(url, output_path, quiet=False)

        if os.path.exists(output_path) and os.path.getsize(output_path) > 10 * 1024 * 1024:
            size_mb = os.path.getsize(output_path) / 1024 / 1024
            print(f"[下载] 下载完成! 文件大小: {size_mb:.1f} MB")
            return True
        else:
            print("[警告] 下载的文件太小，可能不完整")

    except ImportError:
        print("[警告] gdown 未安装，尝试使用 requests...")

    # 备用方案: requests + 手动处理确认
    try:
        import requests
        print("[下载] 正在使用 requests 连接 Google Drive...")
        session = requests.Session()
        base_url = "https://drive.google.com/uc?export=download"

        response = session.get(base_url, params={"id": file_id}, stream=True, timeout=30)

        for key, value in response.cookies.items():
            if key.startswith('download_warning'):
                print("[下载] 需要确认，正在处理...")
                response = session.get(base_url, params={
                    "id": file_id, "confirm": value
                }, stream=True, timeout=30)
                break

        total_size = int(response.headers.get('content-length', 0))
        downloaded = 0
        with open(output_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total_size > 0:
                        pct = downloaded * 100 / total_size
                        print(f"\r[下载] {downloaded / 1024 / 1024:.1f}/{total_size / 1024 / 1024:.1f} MB ({pct:.1f}%)", end="")

        print("\n[下载] 完成!")
        return True

    except Exception as e:
        print(f"\n[错误] 下载失败: {e}")

    print(f"\n[替代] 请手动下载:")
    print(f"  1. 浏览器访问: https://drive.google.com/file/d/{file_id}/view")
    print(f"  2. 点击右上角下载按钮")
    print(f"  3. 将 ZIP 文件解压到: {DATASET_DIR}")
    print(f"\n  或从国内源下载:")
    print(f"  - 百度 AI Studio: https://aistudio.baidu.com/aistudio/datasetdetail/86197")
    print(f"  - 天池: https://tianchi.aliyun.com/dataset/93610")
    return False


def _save_progress(output_dir, results, calligrapher_counts):
    """增量保存爬取进度"""
    progress_file = Path(output_dir) / "_progress.json"
    data = {
        "results": {char: info_list for char, info_list in results.items()},
        "calligrapher_counts": calligrapher_counts,
    }
    with open(progress_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _load_progress(output_dir) -> tuple:
    """加载已保存的爬取进度"""
    progress_file = Path(output_dir) / "_progress.json"
    if not progress_file.exists():
        return {}, {}
    with open(progress_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("results", {}), data.get("calligrapher_counts", {})


def scrape_calligraphy_chars(chars: list, output_dir: str = "pipeline_data/scraped",
                             style: str = "kaiti",
                             calligrapher: str = None,
                             resume: bool = True) -> dict:
    """从书法字典网站爬取单字图片

    按书法家分目录保存，支持指定书法家筛选
    返回格式: {char: [{"path": ..., "calligrapher": ..., "dynasty": ...}]}

    Args:
        chars: 要爬取的字符列表
        output_dir: 输出目录
        style: 字体风格 (kaiti楷书, xingshu行书, caoshu草书, lishu隶书, zhuanshu篆书)
        calligrapher: 指定书法家（如 "欧阳询"、"柳公权"），None表示全部

    Returns:
        dict: {char: image_info_list} 映射
    """
    import requests
    import re
    import time
    import warnings
    warnings.filterwarnings("ignore", message="Unverified HTTPS request")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 恢复之前的进度
    if resume:
        results, calligrapher_counts = _load_progress(str(output_dir))
        if results:
            print(f"[恢复] 加载了 {len(results)} 个已爬取的字")
    else:
        results, calligrapher_counts = {}, {}

    # 风格映射
    style_map = {
        "kaiti": "9",    # 楷书
        "xingshu": "8",  # 行书
        "caoshu": "7",   # 草书
        "lishu": "6",    # 隶书
        "zhuanshu": "3", # 篆书
        "weibei": "5",   # 魏碑
        "jiandu": "4",   # 简牍
        "all": "0",      # 高清所有
    }
    style_code = style_map.get(style, "9")

    # 创建 requests Session（保持 cookie）
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-User": "?1",
        "Referer": "https://www.shufazidian.com/",
    })

    # 访问首页获取 cookie
    try:
        session.get("https://www.shufazidian.com/", timeout=15, verify=False)
    except:
        pass
    time.sleep(2)

    failed = []

    print(f"\n[爬取] 开始从书法字典爬取 {len(chars)} 个字的图片...")
    print(f"[爬取] 风格: {style} (代码: {style_code})")
    if calligrapher:
        print(f"[爬取] 指定书法家: {calligrapher}")
    print(f"[爬取] 输出: {output_dir}\n")

    for char in tqdm(chars, desc="爬取"):
        # 跳过已下载的字
        if char in results:
            continue
        try:
            # POST 搜索
            resp = session.post(
                "https://www.shufazidian.com/s.php",
                data={"wd": char, "txt": char, "sort": style_code},
                timeout=15,
                verify=False,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Origin": "https://www.shufazidian.com",
                },
            )
            html = resp.text if resp.status_code == 200 else ""

            if not html:
                failed.append((char, f"HTTP {resp.status_code}"))
                time.sleep(2)
                continue

            # === 提取书法家信息 + 图片URL ===
            entries = []
            pattern = r'href="(https?://wxapp[^"\']*?\.jpg)"\s+title="([^"]*?)"'
            matches = re.findall(pattern, html)

            for img_url, title in matches:
                parts = [p.strip() for p in title.split("·")]
                dynasty = parts[0] if len(parts) > 0 else "未知"
                artist = parts[1] if len(parts) > 1 else "未知"
                work = parts[2] if len(parts) > 2 else ""

                if calligrapher and calligrapher not in artist:
                    continue

                entries.append({
                    "url": img_url,
                    "calligrapher": artist,
                    "dynasty": dynasty,
                    "work": work,
                })

            # 备选: PNG
            if not entries:
                png_matches = re.findall(
                    r'(https?://wxapp[^"\']*?\.shufazidian\.com/png_b/x/[^"\']*?\.png)', html)
                for url in png_matches[:3]:
                    entries.append({"url": url, "calligrapher": "未知", "dynasty": "未知", "work": ""})

            if not entries:
                failed.append((char, "未找到图片"))
                time.sleep(1)
                continue

            # === 下载图片（按书法家分目录）===
            downloaded = []
            for entry in entries[:5]:
                artist_dir = output_dir / entry["calligrapher"]
                artist_dir.mkdir(parents=True, exist_ok=True)

                safe_name = f"U{ord(char):04X}.png"
                output_path = artist_dir / safe_name

                try:
                    img_resp = session.get(entry["url"], timeout=10, verify=False)
                    img_data = img_resp.content

                    if len(img_data) > 500:
                        with open(str(output_path), 'wb') as f:
                            f.write(img_data)
                        downloaded.append({
                            "path": str(output_path),
                            "calligrapher": entry["calligrapher"],
                            "dynasty": entry["dynasty"],
                        })
                        calligrapher_counts[entry["calligrapher"]] = \
                            calligrapher_counts.get(entry["calligrapher"], 0) + 1
                except:
                    pass

                time.sleep(0.3)

            if downloaded:
                results[char] = downloaded
                _save_progress(output_dir, results, calligrapher_counts)
            else:
                failed.append((char, "下载失败"))

            time.sleep(2)

        except requests.exceptions.RequestException as e:
            failed.append((char, str(e)))
            time.sleep(3)

    print(f"\n[爬取] 完成!")
    print(f"  成功: {len(results)} 个字")
    print(f"  失败: {len(failed)} 个字")
    print(f"\n  书法家分布:")
    for artist, count in sorted(calligrapher_counts.items(), key=lambda x: -x[1])[:15]:
        print(f"    {artist}: {count} 字")

    if failed:
        print(f"\n[警告] 失败的字 (前5个):")
        for char, reason in failed[:5]:
            print(f"  '{char}' - {reason}")

    return results


def find_best_image(char_dir: Path, target_size: int = 128) -> Image.Image:
    """从一个字符文件夹中选择质量最好的图片

    策略：选择笔画最清晰、尺寸最接近目标的图片
    """
    images = list(char_dir.glob("*.jpg")) + list(char_dir.glob("*.png")) + list(char_dir.glob("*.gif"))
    if not images:
        return None

    best_img = None
    best_score = -1

    for img_path in images[:10]:  # 最多检查10张
        try:
            img = Image.open(str(img_path)).convert("L")
            w, h = img.size

            # 跳过太小的图片
            if w < 30 or h < 30:
                continue

            # 评分：笔画密度（黑像素占比）× 尺寸匹配度
            img_np = np.array(img)
            _, binary = cv2.threshold(img_np, 128, 255, cv2.THRESH_BINARY_INV)
            stroke_density = np.sum(binary > 0) / (w * h)

            # 笔画密度在 5%-60% 之间的最好
            if stroke_density < 0.02 or stroke_density > 0.8:
                continue

            # 尺寸评分（越接近目标越好）
            avg_size = (w + h) / 2
            size_score = 1.0 / (1 + abs(avg_size - target_size * 2) / target_size)

            # 综合评分
            score = size_score * (1 - abs(stroke_density - 0.2))

            if score > best_score:
                best_score = score
                best_img = img.copy()

        except Exception:
            continue

    return best_img


def preprocess_calligraphy_char(img: Image.Image, target_size: int = 128,
                                  is_white_on_black: bool = None,
                                  antialias: bool = True) -> Image.Image:
    """预处理书法单字图片（带抗锯齿）

    步骤:
    1. 灰度转换
    2. 自动检测黑底白字/白底黑字并统一为白字黑底
    3. 超分辨率上采样（小图先放大再缩小，消除锯齿）
    4. 高斯模糊（平滑边缘）
    5. 二值化 (Otsu)
    6. 去噪
    7. 缩放到目标尺寸并居中
    """
    img_np = np.array(img.convert("L"))
    orig_h, orig_w = img_np.shape

    # 自动检测背景
    white_ratio = np.mean(img_np > 128)
    if is_white_on_black is not None:
        is_dark_bg = is_white_on_black
    else:
        is_dark_bg = white_ratio < 0.5

    if not is_dark_bg:
        img_np = 255 - img_np

    if antialias and max(orig_h, orig_w) < target_size * 3:
        # === 抗锯齿流程 ===
        # 1. 上采样到 4 倍（双三次插值，比双线性更平滑）
        upscale = max(3, target_size * 4 // max(orig_w, 1))
        up_w, up_h = orig_w * upscale, orig_h * upscale
        upscaled = cv2.resize(img_np, (up_w, up_h), interpolation=cv2.INTER_CUBIC)

        # 2. 高斯模糊（消除锯齿和像素化）
        #    sigma 根据上采样倍数调整
        sigma = max(0.8, upscale * 0.4)
        ksize = int(sigma * 6) | 1  # 确保奇数
        blurred = cv2.GaussianBlur(upscaled, (ksize, ksize), sigma)

        # 3. 缩小回目标尺寸（AREA 插值，抗锯齿）
        resized = cv2.resize(blurred, (target_size, target_size),
                             interpolation=cv2.INTER_AREA)

        # 4. 二值化
        _, binary = cv2.threshold(resized, 0, 255,
                                  cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    else:
        # 大图直接处理
        # 高斯模糊平滑边缘
        blurred = cv2.GaussianBlur(img_np, (3, 3), 0.8)

        # 二值化
        _, binary = cv2.threshold(blurred, 0, 255,
                                  cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # 缩放到目标尺寸
        h, w = binary.shape
        scale = min(target_size * 0.8 / max(w, 1), target_size * 0.8 / max(h, 1))
        new_w, new_h = int(w * scale), int(h * scale)
        binary = cv2.resize(binary, (new_w, new_h),
                            interpolation=cv2.INTER_AREA)

    # 形态学去噪
    kernel = np.ones((2, 2), np.uint8)
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)

    # 裁剪到内容区域
    coords = cv2.findNonZero(binary)
    if coords is not None:
        x, y, w, h = cv2.boundingRect(coords)
        pad = max(5, int(min(w, h) * 0.05))
        x = max(0, x - pad)
        y = max(0, y - pad)
        w = min(binary.shape[1] - x, w + 2 * pad)
        h = min(binary.shape[0] - y, h + 2 * pad)
        binary = binary[y:y+h, x:x+w]

    # 等比缩放并居中（保持笔画比例）
    if binary.shape != (target_size, target_size):
        h, w = binary.shape
        scale = min(target_size * 0.82 / max(w, 1), target_size * 0.82 / max(h, 1))
        new_w, new_h = int(w * scale), int(h * scale)
        resized = cv2.resize(binary, (new_w, new_h), interpolation=cv2.INTER_AREA)
    else:
        resized = binary

    canvas = np.zeros((target_size, target_size), dtype=np.uint8)
    y_off = (target_size - resized.shape[0]) // 2
    x_off = (target_size - resized.shape[1]) // 2
    canvas[y_off:y_off + resized.shape[0], x_off:x_off + resized.shape[1]] = resized

    return Image.fromarray(canvas, mode="L")


def process_dataset(raw_dir: Path, output_dir: Path, source_font: str,
                    target_size: int = 128, max_count: int = 300, seed: int = 42):
    """处理下载的书法数据集，生成配对训练数据

    Args:
        raw_dir: 原始数据集目录（每个字符一个文件夹）
        output_dir: 输出目录
        source_font: 源字体路径（用于渲染骨架图）
        target_size: 图像尺寸
        max_count: 最大训练字符数
        seed: 随机种子
    """
    from data_prep import SourceRenderer, get_gb2312_chars

    np.random.seed(seed)

    # 创建输出目录
    source_dir = output_dir / "source"
    target_dir = output_dir / "target"
    pairs_dir = output_dir / "pairs"
    for d in [source_dir, target_dir, pairs_dir]:
        d.mkdir(parents=True, exist_ok=True)

    # 扫描可用字符
    char_dirs = []
    if raw_dir.exists():
        for d in sorted(raw_dir.iterdir()):
            if d.is_dir():
                char = d.name.strip()
                if len(char) == 1 and '\u4e00' <= char <= '\u9fff':
                    char_dirs.append((char, d))

    print(f"\n[扫描] 发现 {len(char_dirs)} 个汉字文件夹")

    if not char_dirs:
        print("[错误] 未找到书法数据，请先下载数据集")
        print(f"[提示] 请运行: python pipeline/download_calligraphy.py")
        return

    # 选择训练字符（优先选择常用字）
    gb2312 = set(get_gb2312_chars())
    available = [(c, d) for c, d in char_dirs if c in gb2312]
    print(f"[筛选] GB2312 范围内: {len(available)} 个字符")

    selected = available[:max_count]
    print(f"[选定] 训练字符数: {len(selected)}")

    # 源字体渲染器
    source_renderer = SourceRenderer(source_font, img_size=target_size)

    pairs = []
    failed = []

    print(f"\n[处理] 正在生成配对数据...")
    for char, char_dir in tqdm(selected, desc="生成配对"):
        try:
            # 1. 选择最佳书法图片
            best_img = find_best_image(char_dir, target_size)
            if best_img is None:
                failed.append((char, "无有效图片"))
                continue

            # 2. 预处理书法图
            tgt_img = preprocess_calligraphy_char(best_img, target_size)

            # 3. 渲染源字符
            src_img = source_renderer.render(char)

            # 4. 保存
            safe_name = f"U{ord(char):04X}"

            src_path = source_dir / f"{safe_name}.png"
            tgt_path = target_dir / f"{safe_name}.png"
            src_img.save(str(src_path))
            tgt_img.save(str(tgt_path))

            # 5. 创建配对图
            pair_img = Image.new("L", (target_size * 2, target_size), 0)
            pair_img.paste(src_img, (0, 0))
            pair_img.paste(tgt_img, (target_size, 0))
            pair_path = pairs_dir / f"{safe_name}.png"
            pair_img.save(str(pair_path))

            pairs.append({
                "char": char,
                "unicode": safe_name,
                "source": str(src_path),
                "target": str(tgt_path),
                "pair": str(pair_path),
            })

        except Exception as e:
            failed.append((char, str(e)))

    # 渲染推理用源字符
    print(f"\n[附加] 渲染推理用源字符...")
    source_all_dir = output_dir / "source_all"
    source_all_dir.mkdir(parents=True, exist_ok=True)
    for char, _ in tqdm(available[:1000], desc="推理源渲染"):
        try:
            img = source_renderer.render(char)
            safe_name = f"U{ord(char):04X}"
            img.save(str(source_all_dir / f"{safe_name}.png"))
        except:
            pass

    # 保存元数据
    meta = {
        "total_pairs": len(pairs),
        "source_font": source_font,
        "target_source": "Chinese Calligraphy Dataset (19 calligraphers, 138K images)",
        "dataset_url": f"https://drive.google.com/file/d/{GOOGLE_DRIVE_FILE_ID}",
        "img_size": target_size,
        "seed": seed,
        "description": "宋体骨架 → 真实书法风格 训练数据",
        "pairs": pairs,
    }
    meta_path = output_dir / "dataset.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    # 统计
    print(f"\n{'='*60}")
    print(f"  真实碑帖数据准备完成!")
    print(f"  成功配对: {len(pairs)} 组")
    print(f"  失败: {len(failed)} 组")
    print(f"  源图像: {source_dir}")
    print(f"  目标图像: {target_dir} (真实书法)")
    print(f"  配对图像: {pairs_dir}")
    print(f"  元数据: {meta_path}")
    print(f"{'='*60}")

    if failed:
        print(f"\n[警告] {len(failed)} 个字符处理失败 (显示前5个):")
        for char, reason in failed[:5]:
            print(f"  '{char}' - {reason}")

    print(f"""
{'='*60}
  下一步：开始训练
  python pipeline/train.py ^
    --data-dir {output_dir} ^
    --out-dir pipeline_data/checkpoints ^
    --epochs 150 ^
    --batch-size 4 ^
    --lr 0.0002 ^
    --base-channels 32 ^
    --seed 42 ^
    --patience 30
{'='*60}
""")

    return pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="下载权威书法数据集并生成训练配对数据",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
数据源:
  1. Chinese Calligraphy Dataset (Google Drive, 747MB)
     138,499 张 | 19 位书法家 | 7,328 个汉字
     下载: https://drive.google.com/file/d/1k849yUZkUfBupZT0kRR2ZzJ5g89yLw

  2. 百度 AI Studio (国内访问更快)
     20 位书法家 | 每个 1000-7000 张 | 64x64
     https://aistudio.baidu.com/aistudio/datasetdetail/86197

  3. 天池 (阿里云)
     同上数据集，阿里云用户可直接下载
     https://tianchi.aliyun.com/dataset/93610

手动下载步骤:
  1. 从上述任一源下载 ZIP
  2. 解压到: pipeline_data/calligraphy_raw/
  3. 重新运行: python pipeline/download_calligraphy.py --skip-download

爬取模式:
  python pipeline/download_calligraphy.py --scrape 200
  从书法字典网站逐个爬取单字图片，无需下载大文件

  # 指定书法家（只爬取欧阳询的楷书）
  python pipeline/download_calligraphy.py --scrape 200 --calligrapher 欧阳询

  # 指定柳体
  python pipeline/download_calligraphy.py --scrape 200 --calligrapher 柳公权
        """
    )
    parser.add_argument("--skip-download", action="store_true",
                        help="跳过下载，仅处理已下载的数据")
    parser.add_argument("--scrape", type=int, default=0,
                        help="爬取模式：从书法字典网站爬取指定数量的字")
    parser.add_argument("--scrape-style", default="kaiti",
                        choices=["kaiti", "xingshu", "caoshu", "lishu", "zhuanshu"],
                        help="爬取风格 (默认: kaiti楷书)")
    parser.add_argument("--calligrapher", default=None,
                        help="指定书法家（如: 欧阳询, 柳公权, 颜真卿）")
    parser.add_argument("--data-dir", default=DATASET_DIR,
                        help=f"原始数据目录 (默认: {DATASET_DIR})")
    parser.add_argument("--source-font", default=r"C:\Windows\Fonts\simsun.ttc",
                        help="源字体路径（默认宋体）")
    parser.add_argument("-o", "--output", default="pipeline_data/dataset",
                        help="配对数据输出目录")
    parser.add_argument("--img-size", type=int, default=128,
                        help="图像尺寸（默认128）")
    parser.add_argument("--count", type=int, default=300,
                        help="训练字符数（默认300）")
    parser.add_argument("--seed", type=int, default=42,
                        help="随机种子")

    args = parser.parse_args()

    # === 爬取模式 ===
    if args.scrape > 0:
        from data_prep import SourceRenderer, get_gb2312_chars

        chars = get_gb2312_chars()[:args.scrape]
        scraped = scrape_calligraphy_chars(
            chars,
            output_dir="pipeline_data/scraped",
            style=args.scrape_style,
            calligrapher=args.calligrapher,
        )

        if scraped:
            # 确定输出目录（如果指定了书法家，创建专属目录）
            if args.calligrapher:
                output_dir = Path(args.output) / args.calligrapher
                desc = f"宋体骨架 → {args.calligrapher} ({args.scrape_style})"
            else:
                output_dir = Path(args.output)
                desc = f"宋体骨架 → 真实书法风格 (爬取{args.scrape_style})"

            print(f"\n[配对] 生成配对数据...")
            source_dir = output_dir / "source"
            target_dir = output_dir / "target"
            pairs_dir = output_dir / "pairs"
            for d in [source_dir, target_dir, pairs_dir]:
                d.mkdir(parents=True, exist_ok=True)

            source_renderer = SourceRenderer(args.source_font, img_size=args.img_size)

            pairs = []
            for char, info_list in tqdm(scraped.items(), desc="生成配对"):
                try:
                    # 渲染源图
                    src_img = source_renderer.render(char)

                    # 选择最佳目标图（优先指定书法家的图）
                    best_info = None
                    if args.calligrapher:
                        for info in info_list:
                            if args.calligrapher in info.get("calligrapher", ""):
                                best_info = info
                                break
                    if best_info is None:
                        best_info = info_list[0]  # 默认第一张

                    # 处理目标图（带抗锯齿）
                    tgt_raw = Image.open(best_info["path"]).convert("L")
                    tgt_img = preprocess_calligraphy_char(tgt_raw, target_size=args.img_size)

                    safe_name = f"U{ord(char):04X}"
                    src_path = source_dir / f"{safe_name}.png"
                    tgt_path = target_dir / f"{safe_name}.png"
                    src_img.save(str(src_path))
                    tgt_img.save(str(tgt_path))

                    # 配对图
                    pair_img = Image.new("L", (args.img_size * 2, args.img_size), 0)
                    pair_img.paste(src_img, (0, 0))
                    pair_img.paste(tgt_img, (args.img_size, 0))
                    pair_path = pairs_dir / f"{safe_name}.png"
                    pair_img.save(str(pair_path))

                    pairs.append({
                        "char": char, "unicode": safe_name,
                        "source": str(src_path), "target": str(tgt_path),
                        "pair": str(pair_path),
                        "calligrapher": best_info.get("calligrapher", ""),
                        "dynasty": best_info.get("dynasty", ""),
                    })
                except Exception as e:
                    print(f"  [失败] '{char}': {e}")

            # 保存元数据
            meta = {
                "total_pairs": len(pairs),
                "source_font": args.source_font,
                "target_source": f"shufazidian.com ({args.scrape_style})",
                "calligrapher": args.calligrapher,
                "img_size": args.img_size,
                "description": desc,
                "pairs": pairs,
            }
            meta_path = output_dir / "dataset.json"
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)

            print(f"\n[完成] 生成 {len(pairs)} 组配对数据 -> {output_dir}")
            if args.calligrapher:
                print(f"[提示] 书法家: {args.calligrapher}")
        else:
            print("[错误] 爬取失败，未获取任何图片")
        sys.exit(0)

    raw_dir = Path(args.data_dir)

    # 下载阶段
    if not args.skip_download:
        zip_path = Path(DATASET_DIR) / DATASET_ZIP_NAME

        if zip_path.exists():
            print(f"[跳过] ZIP 文件已存在: {zip_path}")
        elif raw_dir.exists() and any(raw_dir.iterdir()):
            print(f"[跳过] 数据目录已存在: {raw_dir}")
        else:
            raw_dir.mkdir(parents=True, exist_ok=True)
            success = download_from_google_drive(GOOGLE_DRIVE_FILE_ID, str(zip_path))
            if not success:
                print("\n[中止] 下载失败，请手动下载后重试")
                sys.exit(1)

        # 解压
        if zip_path.exists():
            print(f"\n[解压] {zip_path}")
            try:
                with zipfile.ZipFile(str(zip_path), 'r') as zf:
                    total = len(zf.namelist())
                    print(f"[解压] 共 {total} 个文件")
                    zf.extractall(str(DATASET_DIR))
                print(f"[解压] 完成!")
                # 删除 ZIP 节省空间
                os.remove(str(zip_path))
            except Exception as e:
                print(f"[错误] 解压失败: {e}")
                sys.exit(1)

    # 处理阶段
    # 找到实际数据子目录
    actual_data_dir = raw_dir
    if raw_dir.exists():
        subdirs = [d for d in raw_dir.iterdir() if d.is_dir()]
        if len(subdirs) == 1:
            # 解压后可能有一层嵌套目录
            actual_data_dir = subdirs[0]

    process_dataset(
        raw_dir=actual_data_dir,
        output_dir=Path(args.output),
        source_font=args.source_font,
        target_size=args.img_size,
        max_count=args.count,
        seed=args.seed,
    )

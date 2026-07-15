"""
书法字帖生成工具 - 命令行入口

使用方法:
    python main.py init                          # 初始化数据库
    python main.py extract <image> [options]     # 提取单字
    python main.py import <dir> <style> [chars]  # 导入单字到数据库
    python main.py generate <text> [options]     # 生成字帖
    python main.py generate-images <dir>         # 从图片列表生成字帖
    python main.py batch <dir> [options]         # 批量处理多张碑帖
    python main.py stats                         # 查看字库统计
"""
import argparse
import sys
import glob
from pathlib import Path
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).parent))

from shufa import (
    ImagePreprocessor,
    CharacterExtractor,
    CharacterDatabase,
    CopybookGenerator,
    CHARACTERS_DIR,
    COPYBOOKS_DIR,
    SOURCE_IMAGES_DIR,
)
from shufa.config import COPYBOOK_PRESETS


def cmd_init(args):
    """初始化数据库"""
    db = CharacterDatabase()
    db.init_default_styles()
    print("数据库初始化完成")
    print(f"数据库路径: {db.db_path}")


def cmd_extract(args):
    """从碑帖图片提取单字"""
    extractor = CharacterExtractor()

    output_dir = Path(args.output) if args.output else CHARACTERS_DIR / "extracted"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"正在处理: {args.image}")
    print(f"分割方法: {args.method}")
    print(f"输出目录: {output_dir}")

    if args.preview:
        preview_path = output_dir / "preview.png"
        extractor.preview_extraction(
            args.image, str(preview_path),
            method=args.method, is_rubbing=not args.manuscript
        )
    else:
        characters = extractor.extract_all_characters(
            args.image, method=args.method,
            grid_rows=args.grid_rows, grid_cols=args.grid_cols,
            output_dir=str(output_dir), is_rubbing=not args.manuscript
        )
        print(f"成功提取 {len(characters)} 个单字")
        print(f"单字图片已保存到: {output_dir}")


def cmd_import(args):
    """将提取的单字导入数据库"""
    db = CharacterDatabase()

    input_dir = Path(args.directory)
    if not input_dir.exists():
        print(f"目录不存在: {input_dir}")
        return

    styles = db.get_all_styles()
    style_ids = [s["id"] for s in styles]
    if args.style not in style_ids:
        print(f"风格 '{args.style}' 不存在")
        print(f"可用风格: {', '.join(style_ids)}")
        return

    source_id = db.add_source(
        name=input_dir.name, style_id=args.style,
        description=args.source_desc
    )

    image_files = sorted(input_dir.glob("*.png"))
    if not image_files:
        print(f"未找到PNG图片: {input_dir}")
        return

    char_mapping = {}
    if args.chars:
        chars = list(args.chars.replace(" ", ""))
        for i, char in enumerate(chars):
            char_mapping[i] = char

    characters_to_add = []
    for i, img_path in enumerate(tqdm(image_files, desc="导入中")):
        char = char_mapping.get(i, f"unknown_{i:04d}")
        characters_to_add.append({
            "char": char,
            "image_path": str(img_path.absolute()),
            "style_id": args.style,
            "source_id": source_id,
            "stroke_count": None,
            "radical": None,
            "pinyin": None,
            "meaning": None,
        })

    count = db.add_characters_batch(characters_to_add)
    print(f"成功导入 {count} 个单字")

    stats = db.get_statistics()
    print(f"字库统计: {stats['unique_characters']} 个不同字, "
          f"{stats['total_images']} 张图片")


def _build_generator(args):
    """根据命令行参数构建 CopybookGenerator"""
    settings = {}

    # 从 preset 加载
    preset = getattr(args, "preset", None)

    # 覆盖单项参数
    if getattr(args, "grid_size", None):
        settings["grid_size"] = args.grid_size
    if getattr(args, "cols", None):
        settings["cols_per_row"] = args.cols
    if getattr(args, "rows", None):
        settings["rows_per_page"] = args.rows
    if getattr(args, "opacity", None) is not None:
        settings["trace_opacity"] = args.opacity

    return CopybookGenerator(
        db=CharacterDatabase(),
        preset=preset,
        settings=settings if settings else None
    )


def cmd_generate(args):
    """生成字帖"""
    generator = _build_generator(args)

    output_path = Path(args.output) if args.output else COPYBOOKS_DIR / f"{args.text[:4]}_copybook.pdf"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    grid = args.grid if args.grid != "tian" else None  # None = use preset/default

    print(f"生成字帖: {args.text}")
    print(f"模式: {args.mode}  格子: {args.grid or 'default'}")
    print(f"输出: {output_path}")

    generator.generate_copybook(
        text=args.text,
        output_path=str(output_path),
        style_id=args.style,
        title=args.title,
        grid_type=grid,
        mode=args.mode,
        repeat_count=args.repeat
    )


def cmd_generate_images(args):
    """直接从图片列表生成字帖"""
    generator = _build_generator(args)

    input_dir = Path(args.directory)
    if not input_dir.exists():
        print(f"目录不存在: {input_dir}")
        return

    image_files = sorted(input_dir.glob("*.png"))
    if not image_files:
        print(f"未找到PNG图片: {input_dir}")
        return

    output_path = Path(args.output) if args.output else COPYBOOKS_DIR / "copybook.pdf"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    grid = args.grid if args.grid != "tian" else None

    print(f"从 {len(image_files)} 张图片生成字帖")

    generator.generate_from_images(
        image_paths=[str(p) for p in image_files],
        output_path=str(output_path),
        title=args.title or "书法字帖",
        grid_type=grid,
        mode=args.mode
    )


def cmd_batch(args):
    """批量处理多张碑帖图片"""
    extractor = CharacterExtractor()

    input_dir = Path(args.directory)
    if not input_dir.exists():
        print(f"目录不存在: {input_dir}")
        return

    # 查找所有图片
    extensions = ["*.png", "*.jpg", "*.jpeg", "*.bmp", "*.tiff"]
    image_files = []
    for ext in extensions:
        image_files.extend(input_dir.glob(ext))
        image_files.extend(input_dir.glob(ext.upper()))
    image_files = sorted(set(image_files))

    if not image_files:
        print(f"未找到图片文件: {input_dir}")
        return

    print(f"找到 {len(image_files)} 张碑帖图片")

    style_id = args.style or "ou_ti"

    for idx, img_path in enumerate(tqdm(image_files, desc="批量处理")):
        output_dir = CHARACTERS_DIR / f"batch_{idx:03d}"
        output_dir.mkdir(parents=True, exist_ok=True)

        try:
            characters = extractor.extract_all_characters(
                str(img_path),
                method=args.method,
                grid_rows=args.grid_rows,
                grid_cols=args.grid_cols,
                output_dir=str(output_dir),
                is_rubbing=not args.manuscript
            )

            if characters:
                # 自动导入数据库
                db = CharacterDatabase()
                source_id = db.add_source(
                    name=img_path.stem, style_id=style_id,
                    image_path=str(img_path),
                    description=f"Batch import from {img_path.name}"
                )

                chars_list = list(args.chars.replace(" ", "")) if args.chars else []

                batch_items = []
                for i, (char_key, _) in enumerate(characters.items()):
                    char = chars_list[i] if i < len(chars_list) else f"b{idx}_{i:04d}"
                    batch_items.append({
                        "char": char,
                        "image_path": str(output_dir / f"{char_key}.png"),
                        "style_id": style_id,
                        "source_id": source_id,
                        "stroke_count": None,
                        "radical": None,
                        "pinyin": None,
                        "meaning": None,
                    })

                db.add_characters_batch(batch_items)

        except Exception as e:
            print(f"\n处理失败 {img_path.name}: {e}")

    stats = CharacterDatabase().get_statistics()
    print(f"\n批量处理完成")
    print(f"字库统计: {stats['unique_characters']} 个不同字, "
          f"{stats['total_images']} 张图片")


def cmd_stats(args):
    """查看字库统计"""
    db = CharacterDatabase()
    stats = db.get_statistics()

    print("\n=== 字库统计 ===")
    print(f"总图片数: {stats['total_images']}")
    print(f"不同字数: {stats['unique_characters']}")
    print("\n按风格统计:")
    for style, count in stats["style_statistics"].items():
        print(f"  {style}: {count} 字")


# ============================================================
# 公共参数定义（供 generate / generate-images / batch 共用）
# ============================================================
def _add_copybook_args(parser):
    """给字帖生成相关命令添加公共排版参数"""
    parser.add_argument("-o", "--output", help="输出PDF路径")
    parser.add_argument("-t", "--title", help="字帖标题")
    parser.add_argument("-g", "--grid", default="tian",
                       choices=["tian", "mi", "hui", "none"],
                       help="格子类型 (默认: tian)")
    parser.add_argument("-m", "--mode", default="trace",
                       choices=["trace", "copy", "blank"],
                       help="模式 (默认: trace描红)")
    parser.add_argument("--preset",
                       choices=list(COPYBOOK_PRESETS.keys()),
                       help="预设模板 (beginner/intermediate/advanced/a3_large)")
    parser.add_argument("--grid-size", type=int,
                       help="格子尺寸(points), 如 80, 100")
    parser.add_argument("--cols", type=int,
                       help="每行格数, 如 4, 5, 6")
    parser.add_argument("--rows", type=int,
                       help="每列格数, 如 6, 8, 10")
    parser.add_argument("--opacity", type=float,
                       help="描红透明度 0.0-1.0, 如 0.25")


def main():
    parser = argparse.ArgumentParser(
        description="书法字帖生成工具 - 从碑帖图片提取单字并生成临摹字帖"
    )
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # init
    subparsers.add_parser("init", help="初始化数据库")

    # extract
    p_extract = subparsers.add_parser("extract", help="从碑帖图片提取单字")
    p_extract.add_argument("image", help="输入图片路径")
    p_extract.add_argument("-o", "--output", help="输出目录")
    p_extract.add_argument("-m", "--method", default="projection",
                          choices=["projection", "contours", "grid"],
                          help="分割方法 (默认: projection)")
    p_extract.add_argument("--grid-rows", type=int, help="网格行数")
    p_extract.add_argument("--grid-cols", type=int, help="网格列数")
    p_extract.add_argument("--manuscript", action="store_true",
                          help="输入是墨迹书法（非拓片）")
    p_extract.add_argument("--preview", action="store_true",
                          help="只预览分割结果，不提取")

    # import
    p_import = subparsers.add_parser("import", help="导入单字到数据库")
    p_import.add_argument("directory", help="单字图片目录")
    p_import.add_argument("style", help="书法风格ID (如 ou_ti, yan_ti)")
    p_import.add_argument("chars", nargs="?", help="字符映射（按顺序对应图片）")
    p_import.add_argument("--source-desc", help="来源描述")

    # generate
    p_generate = subparsers.add_parser("generate", help="生成字帖PDF")
    p_generate.add_argument("text", help="要练习的文字")
    p_generate.add_argument("-s", "--style", default="ou_ti",
                           help="书法风格ID (默认: ou_ti)")
    p_generate.add_argument("-r", "--repeat", type=int, default=4,
                           help="每字重复次数 (默认: 4)")
    _add_copybook_args(p_generate)

    # generate-images
    p_gen_img = subparsers.add_parser("generate-images",
                                      help="直接从图片列表生成字帖")
    p_gen_img.add_argument("directory", help="单字图片目录")
    _add_copybook_args(p_gen_img)

    # batch
    p_batch = subparsers.add_parser("batch", help="批量处理多张碑帖图片")
    p_batch.add_argument("directory", help="碑帖图片目录")
    p_batch.add_argument("-s", "--style", default="ou_ti",
                        help="书法风格ID (默认: ou_ti)")
    p_batch.add_argument("--chars", help="字符映射")
    p_batch.add_argument("-m", "--method", default="projection",
                        choices=["projection", "contours", "grid"],
                        help="分割方法")
    p_batch.add_argument("--grid-rows", type=int, help="网格行数")
    p_batch.add_argument("--grid-cols", type=int, help="网格列数")
    p_batch.add_argument("--manuscript", action="store_true",
                        help="输入是墨迹书法（非拓片）")

    # stats
    subparsers.add_parser("stats", help="查看字库统计信息")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return

    commands = {
        "init": cmd_init,
        "extract": cmd_extract,
        "import": cmd_import,
        "generate": cmd_generate,
        "generate-images": cmd_generate_images,
        "batch": cmd_batch,
        "stats": cmd_stats,
    }

    commands[args.command](args)


if __name__ == "__main__":
    main()
"""
书法字帖生成工具 - 命令行入口

使用方法:
    python main.py init                          # 初始化数据库
    python main.py extract <image> [options]     # 提取单字
    python main.py import <dir> <style> [chars]  # 导入单字到数据库
    python main.py generate <text> [options]     # 生成字帖
    python main.py stats                         # 查看字库统计
"""
import argparse
import sys
from pathlib import Path
from tqdm import tqdm

# 将项目根目录添加到路径
sys.path.insert(0, str(Path(__file__).parent))

from shufa import (
    ImagePreprocessor,
    CharacterExtractor,
    CharacterDatabase,
    CopybookGenerator,
    CHARACTERS_DIR,
    COPYBOOKS_DIR,
)


def cmd_init(args):
    """初始化数据库"""
    db = CharacterDatabase()
    db.init_default_styles()
    print("数据库初始化完成")
    print(f"数据库路径: {db.db_path}")


def cmd_extract(args):
    """从碑帖图片提取单字"""
    extractor = CharacterExtractor()
    
    output_dir = Path(args.output) if args.output else CHARACTERS_DIR / "extracted"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"正在处理: {args.image}")
    print(f"分割方法: {args.method}")
    print(f"输出目录: {output_dir}")
    
    # 提取
    if args.preview:
        # 只预览分割结果
        preview_path = output_dir / "preview.png"
        extractor.preview_extraction(
            args.image,
            str(preview_path),
            method=args.method,
            is_rubbing=not args.manuscript
        )
    else:
        # 完整提取
        characters = extractor.extract_all_characters(
            args.image,
            method=args.method,
            grid_rows=args.grid_rows,
            grid_cols=args.grid_cols,
            output_dir=str(output_dir),
            is_rubbing=not args.manuscript
        )
        print(f"成功提取 {len(characters)} 个单字")
        print(f"单字图片已保存到: {output_dir}")


def cmd_import(args):
    """将提取的单字导入数据库"""
    db = CharacterDatabase()
    
    input_dir = Path(args.directory)
    if not input_dir.exists():
        print(f"目录不存在: {input_dir}")
        return
    
    # 确保风格存在
    styles = db.get_all_styles()
    style_ids = [s["id"] for s in styles]
    if args.style not in style_ids:
        print(f"风格 '{args.style}' 不存在")
        print(f"可用风格: {', '.join(style_ids)}")
        return
    
    # 添加来源
    source_id = db.add_source(
        name=input_dir.name,
        style_id=args.style,
        description=args.source_desc
    )
    
    # 扫描图片文件
    image_files = sorted(input_dir.glob("*.png"))
    if not image_files:
        print(f"未找到PNG图片: {input_dir}")
        return
    
    # 映射字符（如果提供了字符映射）
    char_mapping = {}
    if args.chars:
        chars = list(args.chars.replace(" ", ""))
        for i, char in enumerate(chars):
            char_mapping[i] = char
    
    # 批量导入
    characters_to_add = []
    for i, img_path in enumerate(tqdm(image_files, desc="导入中")):
        if i in char_mapping:
            char = char_mapping[i]
        else:
            char = f"unknown_{i:04d}"
        
        characters_to_add.append({
            "char": char,
            "image_path": str(img_path.absolute()),
            "style_id": args.style,
            "source_id": source_id,
            "stroke_count": None,
            "radical": None,
            "pinyin": None,
            "meaning": None,
        })
    
    count = db.add_characters_batch(characters_to_add)
    print(f"成功导入 {count} 个单字")
    
    stats = db.get_statistics()
    print(f"字库统计: {stats['unique_characters']} 个不同字, "
          f"{stats['total_images']} 张图片")


def cmd_generate(args):
    """生成字帖"""
    db = CharacterDatabase()
    generator = CopybookGenerator(db)
    
    output_path = Path(args.output) if args.output else COPYBOOKS_DIR / f"{args.text[:4]}_字帖.pdf"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    print(f"生成字帖: {args.text}")
    print(f"风格: {args.style}")
    print(f"模式: {args.mode}")
    print(f"格子: {args.grid}")
    print(f"输出: {output_path}")
    
    generator.generate_copybook(
        text=args.text,
        output_path=str(output_path),
        style_id=args.style,
        title=args.title,
        grid_type=args.grid,
        mode=args.mode,
        repeat_count=args.repeat
    )


def cmd_generate_images(args):
    """直接从图片列表生成字帖（不需要数据库）"""
    generator = CopybookGenerator()
    
    input_dir = Path(args.directory)
    if not input_dir.exists():
        print(f"目录不存在: {input_dir}")
        return
    
    image_files = sorted(input_dir.glob("*.png"))
    if not image_files:
        print(f"未找到PNG图片: {input_dir}")
        return
    
    output_path = Path(args.output) if args.output else COPYBOOKS_DIR / "字帖.pdf"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    print(f"从 {len(image_files)} 张图片生成字帖")
    
    generator.generate_from_images(
        image_paths=[str(p) for p in image_files],
        output_path=str(output_path),
        title=args.title or "书法字帖",
        grid_type=args.grid,
        mode=args.mode
    )


def cmd_stats(args):
    """查看字库统计"""
    db = CharacterDatabase()
    stats = db.get_statistics()
    
    print("\n=== 字库统计 ===")
    print(f"总图片数: {stats['total_images']}")
    print(f"不同字数: {stats['unique_characters']}")
    print("\n按风格统计:")
    for style, count in stats['style_statistics'].items():
        print(f"  {style}: {count} 字")


def main():
    parser = argparse.ArgumentParser(
        description="书法字帖生成工具 - 从碑帖图片提取单字并生成临摹字帖"
    )
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    # init
    subparsers.add_parser("init", help="初始化数据库")
    
    # extract
    p_extract = subparsers.add_parser("extract", help="从碑帖图片提取单字")
    p_extract.add_argument("image", help="输入图片路径")
    p_extract.add_argument("-o", "--output", help="输出目录")
    p_extract.add_argument("-m", "--method", default="projection",
                          choices=["projection", "contours", "grid"],
                          help="分割方法 (默认: projection)")
    p_extract.add_argument("--grid-rows", type=int, help="网格行数")
    p_extract.add_argument("--grid-cols", type=int, help="网格列数")
    p_extract.add_argument("--manuscript", action="store_true",
                          help="输入是墨迹书法（非拓片）")
    p_extract.add_argument("--preview", action="store_true",
                          help="只预览分割结果，不提取")
    
    # import
    p_import = subparsers.add_parser("import", help="导入单字到数据库")
    p_import.add_argument("directory", help="单字图片目录")
    p_import.add_argument("style", help="书法风格ID (如 ou_ti, yan_ti)")
    p_import.add_argument("chars", nargs="?", help="字符映射（按顺序对应图片）")
    p_import.add_argument("--source-desc", help="来源描述")
    
    # generate
    p_generate = subparsers.add_parser("generate", help="生成字帖PDF")
    p_generate.add_argument("text", help="要练习的文字")
    p_generate.add_argument("-o", "--output", help="输出PDF路径")
    p_generate.add_argument("-s", "--style", default="ou_ti",
                           help="书法风格ID (默认: ou_ti)")
    p_generate.add_argument("-t", "--title", help="字帖标题")
    p_generate.add_argument("-g", "--grid", default="tian",
                           choices=["tian", "mi", "hui"],
                           help="格子类型 (默认: tian)")
    p_generate.add_argument("-m", "--mode", default="trace",
                           choices=["trace", "copy", "blank"],
                           help="模式 (默认: trace描红)")
    p_generate.add_argument("-r", "--repeat", type=int, default=4,
                           help="每字重复次数 (默认: 4)")
    
    # generate-images
    p_gen_img = subparsers.add_parser("generate-images",
                                      help="直接从图片列表生成字帖")
    p_gen_img.add_argument("directory", help="单字图片目录")
    p_gen_img.add_argument("-o", "--output", help="输出PDF路径")
    p_gen_img.add_argument("-t", "--title", help="字帖标题")
    p_gen_img.add_argument("-g", "--grid", default="tian",
                          choices=["tian", "mi", "hui"],
                          help="格子类型")
    p_gen_img.add_argument("-m", "--mode", default="trace",
                          choices=["trace", "copy", "blank"],
                          help="模式")
    
    # stats
    subparsers.add_parser("stats", help="查看字库统计信息")
    
    args = parser.parse_args()
    
    if args.command is None:
        parser.print_help()
        return
    
    commands = {
        "init": cmd_init,
        "extract": cmd_extract,
        "import": cmd_import,
        "generate": cmd_generate,
        "generate-images": cmd_generate_images,
        "stats": cmd_stats,
    }
    
    commands[args.command](args)


if __name__ == "__main__":
    main()

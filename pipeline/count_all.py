"""统计所有下载的书法数据"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path

base = Path("f:/AIProjects/shufa/pipeline_data")

categories = {
    "大楷 (楷书四大家)": ("scraped", ["欧阳询", "柳公权", "颜真卿", "赵孟頫"]),
    "小楷 (8位书法家)": ("scraped_xiaokai", ["钟繇", "王羲之", "钟绍京", "文徵明", "王宠", "董其昌", "祝允明", "沈度"]),
    "行书 (10位书法家)": ("scraped_xingshu", ["王铎", "米芾", "苏轼", "赵孟頫", "黄庭坚", "王羲之", "董其昌", "文徵明", "蔡襄", "李邕"]),
    "瘦金体 (赵佶)": ("scraped_shoujin", ["赵佶"]),
}

grand_total = 0
for cat_name, (dirname, cals) in categories.items():
    cat_dir = base / dirname
    print(f"\n=== {cat_name} ===")
    cat_total = 0
    for c in cals:
        d = cat_dir / c
        if d.exists():
            n = len(list(d.glob("*.png")))
            print(f"  {c}: {n} 张")
            cat_total += n
        else:
            print(f"  {c}: (不存在)")
    print(f"  小计: {cat_total} 张")
    grand_total += cat_total

print(f"\n{'='*50}")
print(f"  总计: {grand_total} 张训练图片")
print(f"{'='*50}")

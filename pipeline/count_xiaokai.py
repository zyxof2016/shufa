"""统计小楷下载数据"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path

base = Path("f:/AIProjects/shufa/pipeline_data/scraped_xiaokai")
cals = ["钟繇", "王羲之", "钟绍京", "文徵明", "王宠", "董其昌", "祝允明", "沈度"]

total = 0
for c in cals:
    d = base / c
    if d.exists():
        n = len(list(d.glob("*.png")))
        print(f"  {c}: {n} 张")
        total += n
    else:
        print(f"  {c}: (目录不存在)")
print(f"\n  总计: {total} 张图片")

# 也统计大楷
print("\n=== 大楷数据 ===")
base2 = Path("f:/AIProjects/shufa/pipeline_data/scraped")
cals2 = ["欧阳询", "柳公权", "颜真卿", "赵孟頫"]
total2 = 0
for c in cals2:
    d = base2 / c
    if d.exists():
        n = len(list(d.glob("*.png")))
        print(f"  {c}: {n} 张")
        total2 += n
print(f"\n  大楷总计: {total2} 张图片")
print(f"  合计: {total + total2} 张图片")

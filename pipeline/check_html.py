"""检查搜索结果中的选项值和HTML结构"""
import re, sys
sys.stdout.reconfigure(encoding='utf-8')

html = open("pipeline_data/debug_search.html", "r", encoding="utf-8").read()

# 提取 sort 选项
opts = re.findall(r'option value="(\d+)"[^>]*>([^<]+)', html)
print("Sort options:")
for v, n in opts:
    print(f"  sort={v}: {n.strip()}")

# 提取所有不同的图片URL模式
urls = re.findall(r'href="(https?://[^"]+)"', html)
patterns = set()
for u in urls:
    if "shufazidian" in u:
        # extract the path pattern
        parts = u.replace("https://wxapp.shufazidian.com/", "").replace("https://wxapp-b.shufazidian.com/", "")
        prefix = parts.split("/")[0] if "/" in parts else parts
        patterns.add(prefix)
print(f"\nImage URL path prefixes: {patterns}")

# 检查 jinshi vs gq 路径
jinshi = re.findall(r'jinshi/', html)
gq = re.findall(r'/gq/', html)
print(f"jinshi/ count: {len(jinshi)}, /gq/ count: {len(gq)}")

# 提取带 title 的 href (完整匹配)
# 检查实际的HTML结构
a_tags = re.findall(r'<a[^>]*href="([^"]*)"[^>]*title="([^"]*)"[^>]*>', html)
print(f"\n<a href+title> matches: {len(a_tags)}")
for href, title in a_tags[:5]:
    print(f"  href={href[:60]}...")
    print(f"  title={title}")

# 也检查 title 在 href 前面的情况
a_tags2 = re.findall(r'<a[^>]*title="([^"]*)"[^>]*href="([^"]*)"[^>]*>', html)
print(f"\n<a title+href> matches: {len(a_tags2)}")

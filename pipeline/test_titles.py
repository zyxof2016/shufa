"""快速测试：检查搜索结果中的书法家名称格式"""
import requests, re, time, warnings, sys, json
sys.stdout.reconfigure(encoding='utf-8')
warnings.filterwarnings("ignore")

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Encoding": "gzip, deflate, br",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Fetch-User": "?1",
    "Referer": "https://www.shufazidian.com/",
})
s.get("https://www.shufazidian.com/", timeout=15, verify=False)
time.sleep(3)

resp = s.post("https://www.shufazidian.com/s.php",
    data={"wd": "永", "txt": "永", "sort": "1"}, timeout=15, verify=False,
    headers={"Content-Type": "application/x-www-form-urlencoded", "Origin": "https://www.shufazidian.com"})

print(f"Status: {resp.status_code}, Length: {len(resp.text)}")

html = resp.text

# Save HTML for inspection
with open("pipeline_data/debug_search.html", "w", encoding="utf-8") as f:
    f.write(html)

# Extract image+title pairs
pattern = r'href="(https?://wxapp[^"\']*?\.jpg)"\s+title="([^"]*?)"'
matches = re.findall(pattern, html)
print(f"\nFound {len(matches)} image+title matches")

# Collect all unique calligraphers
calligraphers = {}
for img_url, title in matches:
    parts = [p.strip() for p in title.split("·")]
    dynasty = parts[0] if len(parts) > 0 else "?"
    artist = parts[1] if len(parts) > 1 else "?"
    work = parts[2] if len(parts) > 2 else ""
    calligraphers[artist] = calligraphers.get(artist, 0) + 1

print(f"\nUnique calligraphers: {len(calligraphers)}")
for name, count in sorted(calligraphers.items(), key=lambda x: -x[1])[:30]:
    print(f"  {name}: {count} images")

# Check for our target calligraphers
targets = ["欧阳询", "柳公权", "颜真卿", "赵孟頫"]
print(f"\nTarget calligraphers:")
for t in targets:
    found = [k for k in calligraphers if t in k]
    print(f"  '{t}' -> matches: {found}")

# Also show first 5 raw entries
print(f"\nFirst 10 raw entries:")
for img_url, title in matches[:10]:
    print(f"  title='{title}'")
    print(f"  url='{img_url[:80]}...'")

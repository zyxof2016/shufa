"""快速验证：楷书(sort=9)搜索结果中的书法家"""
import requests, re, time, warnings, sys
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

# 用 sort=9 搜索楷书
for char in ["永", "大", "天"]:
    resp = s.post("https://www.shufazidian.com/s.php",
        data={"wd": char, "txt": char, "sort": "9"}, timeout=15, verify=False,
        headers={"Content-Type": "application/x-www-form-urlencoded", "Origin": "https://www.shufazidian.com"})

    print(f"\n--- 搜索 '{char}' (楷书 sort=9) ---")
    print(f"Status: {resp.status_code}, Length: {len(resp.text)}")

    pattern = r'href="(https?://wxapp[^"\']*?\.jpg)"\s+title="([^"]*?)"'
    matches = re.findall(pattern, resp.text)
    print(f"Image matches: {len(matches)}")

    calligraphers = {}
    for img_url, title in matches:
        parts = [p.strip() for p in title.split("·")]
        artist = parts[1] if len(parts) > 1 else "?"
        calligraphers[artist] = calligraphers.get(artist, 0) + 1

    print(f"Unique calligraphers: {len(calligraphers)}")
    for name, count in sorted(calligraphers.items(), key=lambda x: -x[1])[:15]:
        marker = " <<<" if any(t in name for t in ["欧阳询", "柳公权", "颜真卿", "赵孟頫"]) else ""
        print(f"  {name}: {count}{marker}")

    time.sleep(3)

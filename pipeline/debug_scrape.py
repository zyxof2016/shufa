"""Debug: check HTML parsing for calligraphy search"""
import requests, re, time, warnings
warnings.filterwarnings("ignore")

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Fetch-User": "?1",
    "Referer": "https://www.shufazidian.com/",
})
s.get("https://www.shufazidian.com/", timeout=15, verify=False)
time.sleep(2)

resp = s.post("https://www.shufazidian.com/s.php",
    data={"wd": "永", "txt": "永", "sort": "1"}, timeout=15, verify=False,
    headers={"Content-Type": "application/x-www-form-urlencoded", "Origin": "https://www.shufazidian.com"})

print(f"Status: {resp.status_code}, Length: {len(resp.text)}")
print(f"Encoding: {resp.encoding}")
resp.encoding = resp.apparent_encoding or 'utf-8'

html = resp.text
print(f"\nFirst 800 chars of HTML:")
with open('pipeline_data/debug_html.txt', 'w', encoding='utf-8') as f:
    f.write(html)
print('HTML saved to pipeline_data/debug_html.txt')
print(html[:800].encode('utf-8', errors='replace').decode('utf-8'))
print("---")

# Check for wxapp
wxapp = re.findall(r'wxapp', html)
print(f"\nwxapp occurrences: {len(wxapp)}")

# Try different patterns
p1 = re.findall(r'href="(https?://wxapp[^"]+)', html)
p3 = re.findall(r'(https?://wxapp[^"\'>\s]+)', html)
print(f"Pattern href double-quote: {len(p1)}")
print(f"Pattern bare URL: {len(p3)}")
if p1:
    print(f"First href URL: {p1[0][:100]}")
if p3:
    print(f"First bare URL: {p3[0][:100]}")

# Look for title= nearby
titles = re.findall(r'title="([^"]{2,100})"', html)
print(f"\ntitle attributes found: {len(titles)}")
for t in titles[:10]:
    print(f"  title: [{t}]")

# Look for the specific href+title combo
combo = re.findall(r'href="(https?://wxapp[^"]*?\.jpg)"\s+title="([^"]*?)"', html)
print(f"\nhref+title combo matches: {len(combo)}")

# Try with more flexible whitespace
combo2 = re.findall(r'href=["\']([^"\']*?wxapp[^"\']*?\.jpg)["\']', html)
print(f"Flexible href matches: {len(combo2)}")

# Look at raw HTML around wxapp
for m in re.finditer(r'wxapp', html):
    start = max(0, m.start() - 50)
    end = min(len(html), m.end() + 100)
    print(f"\nContext around wxapp at {m.start()}:")
    print(f"  ...{html[start:end]}...")
    if m.start() > 20000:
        break

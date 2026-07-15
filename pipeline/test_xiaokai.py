"""测试小楷书法家可用性"""
import requests, re, time, warnings, sys
sys.stdout.reconfigure(encoding='utf-8')
warnings.filterwarnings('ignore')

# 著名小楷书法家
XIAOKAI_KEYWORDS = ['钟繇', '王羲之', '王献之', '赵孟頫', '文征明', '祝允明', '灵飞经']

s = requests.Session()
s.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0',
    'Sec-Fetch-Dest': 'document', 'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'same-origin', 'Sec-Fetch-User': '?1',
    'Referer': 'https://www.shufazidian.com/',
})
s.get('https://www.shufazidian.com/', timeout=15, verify=False)
time.sleep(3)

# 搜索几个字，统计所有书法家
all_artists = {}
test_chars = ['永', '大', '天', '心', '经', '道', '德']
for char in test_chars:
    resp = s.post('https://www.shufazidian.com/s.php',
        data={'wd': char, 'txt': char, 'sort': '9'}, timeout=15, verify=False,
        headers={'Content-Type': 'application/x-www-form-urlencoded', 'Origin': 'https://www.shufazidian.com'})
    pattern = r'href="(https?://wxapp[^"\']*?\.jpg)"\s+title="([^"]*?)"'
    matches = re.findall(pattern, resp.text)
    for img_url, title in matches:
        parts = [p.strip() for p in title.split('\u00b7')]
        artist = parts[1] if len(parts) > 1 else '?'
        work = parts[2] if len(parts) > 2 else '?'
        all_artists.setdefault(artist, {'count': 0, 'works': set()})
        all_artists[artist]['count'] += 1
        all_artists[artist]['works'].add(work)
    time.sleep(4)

# 打印所有书法家
print('=== 楷书(sort=9) 所有书法家 ===')
for name, info in sorted(all_artists.items(), key=lambda x: -x[1]['count']):
    works = sorted(info['works'])[:5]
    marker = ' <<<小楷>>>' if any(k in name for k in XIAOKAI_KEYWORDS) else ''
    print(f'  {name}: {info["count"]} ({", ".join(works)}){marker}')

print(f'\n共 {len(all_artists)} 位书法家')

# 单独搜索小楷相关的作品名
print('\n=== 小楷相关作品搜索 ===')
for char in ['心', '经']:
    resp = s.post('https://www.shufazidian.com/s.php',
        data={'wd': char, 'txt': char, 'sort': '9'}, timeout=15, verify=False,
        headers={'Content-Type': 'application/x-www-form-urlencoded', 'Origin': 'https://www.shufazidian.com'})
    pattern = r'href="(https?://wxapp[^"\']*?\.jpg)"\s+title="([^"]*?)"'
    matches = re.findall(pattern, resp.text)
    for img_url, title in matches:
        if any(k in title for k in ['小楷', '灵飞', '钟繇', '羲之', '献之', '文征明', '祝允明', '道德经', '黄庭']):
            print(f'  [{char}] {title}')
    time.sleep(4)

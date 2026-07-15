"""探测行书(sort=8)、草书(sort=7)、楷书瘦金体(sort=9)的书法家"""
import requests, re, time, warnings, sys
sys.stdout.reconfigure(encoding='utf-8')
warnings.filterwarnings('ignore')

s = requests.Session()
s.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0',
    'Sec-Fetch-Dest': 'document', 'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'same-origin', 'Sec-Fetch-User': '?1',
    'Referer': 'https://www.shufazidian.com/',
})
s.get('https://www.shufazidian.com/', timeout=15, verify=False)
time.sleep(3)

test_chars = ['永', '大', '天', '心', '风', '道']

# 行书名家关键词
xingshu_keys = ['王羲之', '王献之', '米芾', '苏轼', '黄庭坚', '蔡襄', '赵孟頫', '李邕', '王铎', '董其昌', '文徵明', '祝允明']
# 瘦金体
shoujin_keys = ['赵佶', '宋徽宗', '瘦金']
# 草书名家
caoshu_keys = ['张旭', '怀素', '王羲之', '王献之', '孙过庭', '黄庭坚', '米芾', '张芝', '王铎', '傅山']

for sort_code, sort_name, keywords in [
    ('8', '行书', xingshu_keys),
    ('9', '楷书(瘦金体)', shoujin_keys),
    ('7', '草书', caoshu_keys),
]:
    print(f'\n{"="*60}')
    print(f'  {sort_name} (sort={sort_code})')
    print(f'{"="*60}')
    
    all_artists = {}
    for char in test_chars:
        resp = s.post('https://www.shufazidian.com/s.php',
            data={'wd': char, 'txt': char, 'sort': sort_code}, timeout=15, verify=False,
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
    
    # 打印所有书法家，标记名家
    for name, info in sorted(all_artists.items(), key=lambda x: -x[1]['count']):
        works = sorted(info['works'])[:3]
        marker = ' <<<名>>>' if any(k in name for k in keywords) else ''
        if info['count'] >= 2 or marker:  # 只打印出现2次以上或名家
            print(f'  {name}: {info["count"]} ({", ".join(works)}){marker}')
    print(f'  共 {len(all_artists)} 位书法家')

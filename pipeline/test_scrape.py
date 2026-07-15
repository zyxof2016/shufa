"""快速测试：用 requests 库测试书法字典网站连通性"""
import requests
import time

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer": "https://www.shufazidian.com/",
})

# 先访问首页获取 cookie
print("1. 访问首页获取 cookie...")
try:
    resp = session.get("https://www.shufazidian.com/", timeout=15, verify=False)
    print(f"   状态: {resp.status_code}, cookies: {dict(session.cookies)}")
except Exception as e:
    print(f"   失败: {e}")

time.sleep(2)

# 搜索一个字
test_chars = ["永", "和", "大", "天", "人"]
for char in test_chars:
    print(f"\n2. 搜索 '{char}'...")
    try:
        resp = session.post(
            "https://www.shufazidian.com/s.php",
            data={"wd": char, "txt": char, "sort": "1"},
            timeout=15,
            verify=False,
        )
        print(f"   状态: {resp.status_code}, 长度: {len(resp.text)}")
        
        if resp.status_code == 200:
            # 检查是否有图片
            import re
            imgs = re.findall(r'href="(https?://wxapp[^"]*?\.jpg)"', resp.text)
            pngs = re.findall(r'(https?://wxapp[^"]*?\.png)', resp.text)
            print(f"   JPG图片: {len(imgs)}, PNG图片: {len(pngs)}")
            if imgs:
                print(f"   首个JPG: {imgs[0]}")
                # 提取书法家
                titles = re.findall(r'title="([^"]*?)"', resp.text)
                for t in titles[:3]:
                    if "·" in t:
                        print(f"   title: {t}")
    except Exception as e:
        print(f"   失败: {e}")
    
    time.sleep(3)

print("\n测试完成!")

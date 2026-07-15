"""高效批量下载四大书法家楷书训练数据

优化：每个字只搜索一次，同时提取所有目标书法家的图片
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(__file__))

from pathlib import Path
from tqdm import tqdm
import requests
import re
import warnings
warnings.filterwarnings("ignore", message="Unverified HTTPS request")

CALLIGRAPHERS = ["欧阳询", "柳公权", "颜真卿", "赵孟頫"]

# 常用楷书训练字（600个常用汉字）
COMMON_CHARS = list(
    "永和九年岁在癸丑暮春之初会于山阴之兰亭修禊事也群贤毕至少长咸集"
    "天地玄黄宇宙洪荒日月盈昃辰宿列张寒来暑往秋收冬藏闰余成岁律吕调阳"
    "云腾致雨露结为霜金生丽水玉出昆冈剑号巨阙珠称夜光果珍李柰菜重芥姜"
    "海咸河淡鳞潜羽翔龙师火帝鸟官人皇始制文字乃服衣裳推位让国有虞陶唐"
    "吊民伐罪周发殷汤坐朝问道垂拱平章爱育黎首臣伏戎羌遐迩一体率宾归王"
    "鸣凤在竹白驹食场化被草木赖及万方盖此身发四大五常恭惟鞠养岂敢毁伤"
    "女慕贞洁男效才良知过必改得能莫忘罔谈彼短靡恃己长信使可覆器欲难量"
    "墨悲丝染诗赞羔羊景行维贤克念作圣德建名立形端表正空谷传声虚堂习听"
    "祸因恶积福缘善庆尺璧非宝寸阴是竞资父事君曰严与敬孝当竭力忠则尽命"
    "临深履薄夙兴温凊似兰斯馨如松之盛川流不息渊澄取映容止若思言辞安定"
    "笃初诚美慎终宜令荣业所基籍甚无竟学优登仕摄职从政存以甘棠去而益咏"
    "乐殊贵贱礼别尊卑上和下睦夫唱妇随外受傅训入奉母仪诸姑伯叔犹子比儿"
    "孔怀兄弟同气连枝交友投分切磨箴规仁慈隐恻造次弗离节义廉退颠沛匪亏"
    "性静情逸心动神疲守真志满逐物意移坚持雅操好爵自縻都邑华夏东西二京"
    "背邙面洛浮渭据泾宫殿盘郁楼观飞惊图写禽兽画彩仙灵丙舍傍启甲帐对楹"
    "肆筵设席鼓瑟吹笙升阶纳陛弁转疑星右通广内左达承明既集坟典亦聚群英"
    "杜稿钟隶漆书壁经府罗将相路侠槐卿户封八县家给千兵高冠陪辇驱毂振缨"
    "世禄侈富车驾肥轻策功茂实勒碑刻铭磻溪伊尹佐时阿衡奄宅曲阜微旦孰营"
    "桓公匡合济弱扶倾绮回汉惠说感武丁俊乂密勿多士寔宁晋楚更霸赵魏困横"
    "假途灭虢践土会盟何遵约法韩弊烦刑起翦颇牧用军最精宣威沙漠驰誉丹青"
    "九州禹迹百郡秦并岳宗泰岱禅主云亭雁门紫塞鸡田赤城昆池碣石巨野洞庭"
    "旷远绵邈岩岫杳冥治本于农务兹稼穑俶载南亩我艺黍稷税熟贡新劝赏黜陟"
    "孟轲敦素史鱼秉直庶几中庸劳谦谨敕聆音察理鉴貌辨色贻厥嘉猷勉其祗植"
    "省躬讥诫宠增抗极殆辱近耻林皋幸即两疏见机解组谁逼索居闲处沉默寂寥"
    "求古寻论散虑逍遥欣奏累遣戚谢欢招渠荷的历园莽抽条枇杷晚翠梧桐蚤凋"
    "陈根委翳落叶飘摇游鹍独运凌摩绛霄耽读玩市寓目囊箱易輶攸畏属耳垣墙"
    "具膳餐饭适口充肠饱饫烹宰饥厌糟糠亲戚故旧老少异粮妾御绩纺侍巾帷房"
    "纨扇圆洁银烛炜煌昼眠夕寐蓝笋象床弦歌酒宴接杯举觞矫手顿足悦豫且康"
    "嫡后嗣续祭祀烝尝稽颡再拜悚惧恐惶笺牒简要顾答审详骸垢想浴执热愿凉"
    "驴骡犊特骇跃超骧诛斩贼盗捕获叛亡布射僚丸嵇琴阮啸恬笔伦纸钧巧任钓"
    "释纷利俗竝皆佳妙毛施淑姿工颦妍笑年矢每催曦晖朗曜璇玑悬斡晦魄环照"
    "指薪修祜永绥吉劭矩步引领俯仰廊庙束带矜庄徘徊瞻眺孤陋寡闻愚蒙等诮"
    "谓语助者焉哉乎也上下左右中大小多少长短高低前后内外远近新旧好坏美丑"
    "善恶真假虚实有无是非对错成败得失进退存亡生死荣辱贵贱贫富强弱智愚贤"
    "不肖能与否然未必然必也许可能应该当须要得将以于在为有是人我一他你"
)


def create_session():
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-User": "?1",
        "Referer": "https://www.shufazidian.com/",
    })
    try:
        session.get("https://www.shufazidian.com/", timeout=15, verify=False)
    except:
        pass
    time.sleep(3)
    return session


def create_img_session():
    """专门用于下载图片的 session，独立的连接池"""
    session = requests.Session()
    adapter = requests.adapters.HTTPAdapter(
        pool_connections=10,
        pool_maxsize=20,
        max_retries=requests.adapters.Retry(
            total=3,
            backoff_factor=1.0,
            status_forcelist=[500, 502, 503, 504],
        ),
    )
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Referer": "https://www.shufazidian.com/",
        "Sec-Fetch-Dest": "image",
        "Sec-Fetch-Mode": "no-cors",
        "Sec-Fetch-Site": "cross-site",
    })
    return session


def download_image(img_session, url, out_path, timeout=30, retries=3):
    """下载单张图片，带重试机制"""
    for attempt in range(retries):
        try:
            resp = img_session.get(url, timeout=timeout, verify=False)
            if resp.status_code == 200 and len(resp.content) > 500:
                with open(str(out_path), "wb") as f:
                    f.write(resp.content)
                return True
            elif resp.status_code != 200:
                time.sleep(1 * (attempt + 1))
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            if attempt < retries - 1:
                time.sleep(2 * (attempt + 1))  # 2s, 4s, 6s
            else:
                pass  # 最后一次也失败了，静默跳过
        except Exception:
            break
    return False


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--chars", type=int, default=200)
    parser.add_argument("--output", default="pipeline_data/scraped")
    parser.add_argument("--delay", type=float, default=4.0)
    parser.add_argument("--max-per-char", type=int, default=3)
    parser.add_argument("--sort", default="9", help="9=楷书")
    args = parser.parse_args()

    chars = COMMON_CHARS[:args.chars]
    output_dir = Path(args.output)

    print(f"{'='*60}")
    print(f"  四大书法家楷书数据批量下载 (高效版)")
    print(f"  字符数: {len(chars)}")
    print(f"  书法家: {', '.join(CALLIGRAPHERS)}")
    print(f"  字体: 楷书 (sort={args.sort})")
    print(f"  输出: {output_dir}")
    print(f"  请求间隔: {args.delay}s")
    print(f"{'='*60}\n")

    session = create_session()
    img_session = create_img_session()

    # 为每个书法家创建目录
    for calligrapher in CALLIGRAPHERS:
        (output_dir / calligrapher).mkdir(parents=True, exist_ok=True)

    # 加载进度
    progress_file = output_dir / "_progress.json"
    done_chars = set()
    stats = {c: 0 for c in CALLIGRAPHERS}
    if progress_file.exists():
        with open(progress_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            done_chars = set(data.get("done", []))
            stats = data.get("stats", stats)
        print(f"[恢复] 已完成 {len(done_chars)} 个字\n")

    fail_count = 0
    img_fail_count = 0
    consecutive_fails = 0
    current_delay = args.delay  # 自适应延迟
    request_count = 0  # 总请求计数

    pbar = tqdm(chars, desc="下载进度")
    for char in pbar:
        if char in done_chars:
            continue

        try:
            # 搜索一次
            resp = session.post(
                "https://www.shufazidian.com/s.php",
                data={"wd": char, "txt": char, "sort": args.sort},
                timeout=15,
                verify=False,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Origin": "https://www.shufazidian.com",
                },
            )
            request_count += 1

            if resp.status_code != 200:
                fail_count += 1
                consecutive_fails += 1
                # 连续3次失败就触发冷却（更早检测被封）
                if consecutive_fails >= 3:
                    cooldown = min(60 + consecutive_fails * 10, 180)  # 60-180秒
                    current_delay = min(current_delay + 1, 10)  # 逐步增加延迟，最大10s
                    print(f"\n[警告] 连续 {consecutive_fails} 次失败，冷却 {cooldown}s，" +
                          f"延迟调整为 {current_delay:.1f}s")
                    time.sleep(cooldown)
                    # 重新创建 session
                    session = create_session()
                    img_session = create_img_session()
                    consecutive_fails = 0
                else:
                    time.sleep(current_delay * 2)  # 失败后等待更久
                continue

            html = resp.text
            pattern = r'href="(https?://wxapp[^"\']*?\.jpg)"\s+title="([^"]*?)"'
            matches = re.findall(pattern, html)

            # 按书法家分组
            by_calligrapher = {c: [] for c in CALLIGRAPHERS}
            for img_url, title in matches:
                parts = [p.strip() for p in title.split("·")]
                artist = parts[1] if len(parts) > 1 else ""
                dynasty = parts[0] if len(parts) > 0 else ""
                for cal in CALLIGRAPHERS:
                    if cal in artist:
                        by_calligrapher[cal].append({
                            "url": img_url,
                            "dynasty": dynasty,
                            "artist": artist,
                        })

            # 下载匹配的书法家图片
            char_downloaded = False
            for cal in CALLIGRAPHERS:
                entries = by_calligrapher[cal][:args.max_per_char]
                for idx, entry in enumerate(entries):
                    out_path = output_dir / cal / f"U{ord(char):04X}_{idx}.png"
                    if out_path.exists():
                        char_downloaded = True
                        continue
                    ok = download_image(img_session, entry["url"], out_path)
                    if ok:
                        stats[cal] = stats.get(cal, 0) + 1
                        char_downloaded = True
                    else:
                        img_fail_count += 1
                    time.sleep(0.5)

            if char_downloaded:
                done_chars.add(char)
                consecutive_fails = 0
                # 每5个字保存一次进度（更频繁保存）
                if len(done_chars) % 5 == 0:
                    with open(progress_file, "w", encoding="utf-8") as f:
                        json.dump({"done": list(done_chars), "stats": stats}, f, ensure_ascii=False)
                    pbar.set_postfix({"ok": len(done_chars), "fail": fail_count})
            else:
                # 这个字没有找到任何目标书法家的图片（正常）
                pass

            time.sleep(current_delay)

        except Exception as e:
            fail_count += 1
            consecutive_fails += 1
            time.sleep(current_delay * 3)

    # 保存最终进度
    with open(progress_file, "w", encoding="utf-8") as f:
        json.dump({"done": list(done_chars), "stats": stats}, f, ensure_ascii=False)

    # 汇总
    print(f"\n{'='*60}")
    print(f"  下载完成!")
    print(f"{'='*60}")
    print(f"  搜索过的字: {len(done_chars)} (有目标书法家图片)")
    print(f"  搜索请求失败: {fail_count}")
    print(f"  图片下载失败: {img_fail_count}")
    print(f"\n  各书法家图片数:")
    total = 0
    for cal in CALLIGRAPHERS:
        count = stats.get(cal, 0)
        # 也从文件系统统计
        cal_dir = output_dir / cal
        file_count = len(list(cal_dir.glob("*.png"))) if cal_dir.exists() else 0
        print(f"    {cal}: {file_count} 张图片 (本次新增: {count})")
        total += file_count
    print(f"    总计: {total} 张图片")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()

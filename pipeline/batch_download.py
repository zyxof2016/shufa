"""批量下载四大楷书书法家训练数据
欧阳询（欧体）、柳公权（柳体）、颜真卿（颜体）、赵孟頫（赵体）
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(__file__))

from pathlib import Path
from tqdm import tqdm
import requests
import re
import warnings
warnings.filterwarnings("ignore", message="Unverified HTTPS request")


CALLIGRAPHERS = [
    "欧阳询",   # 欧体
    "柳公权",   # 柳体
    "颜真卿",   # 颜体
    "赵孟頫",   # 赵体
]

# 常用楷书训练字（500个常用汉字，覆盖基本结构）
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
    "自家公共各自此这个那些什么谁何哪怎样如此若虽然但却而且或又不也不"
    "之乎者也矣焉哉兮欤耶哦啊哈嘻哼唉嗯"
)


def create_session():
    """创建带完整浏览器头的 requests Session"""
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
    # 访问首页获取 cookie
    try:
        session.get("https://www.shufazidian.com/", timeout=15, verify=False)
    except:
        pass
    time.sleep(2)
    return session


def download_for_calligrapher(session, chars, calligrapher, output_dir,
                               style_code="1", max_per_char=3, delay=1.5):
    """为指定书法家下载字符图片
    
    Args:
        session: requests Session
        chars: 字符列表
        calligrapher: 书法家名称
        output_dir: 输出目录
        style_code: 字体代码 (1=楷书)
        max_per_char: 每个字最多下载几张
        delay: 请求间隔(秒)
    
    Returns:
        (success_count, fail_count, fail_list)
    """
    out = Path(output_dir) / calligrapher
    out.mkdir(parents=True, exist_ok=True)
    
    # 加载进度
    progress_file = out / "_progress.json"
    done = set()
    if progress_file.exists():
        with open(progress_file, "r", encoding="utf-8") as f:
            done = set(json.load(f).get("done", []))
        print(f"  [恢复] 已有 {len(done)} 个字完成")
    
    success = len(done)
    fail_list = []
    
    pbar = tqdm(chars, desc=f"  {calligrapher}", total=len(chars))
    for char in pbar:
        if char in done:
            continue
        
        try:
            resp = session.post(
                "https://www.shufazidian.com/s.php",
                data={"wd": char, "txt": char, "sort": style_code},
                timeout=15,
                verify=False,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Origin": "https://www.shufazidian.com",
                },
            )
            
            if resp.status_code != 200:
                fail_list.append((char, f"HTTP {resp.status_code}"))
                time.sleep(3)
                continue
            
            html = resp.text
            
            # 提取图片URL + 书法家信息
            pattern = r'href="(https?://wxapp[^"\']*?\.jpg)"\s+title="([^"]*?)"'
            matches = re.findall(pattern, html)
            
            # 筛选指定书法家的图片
            downloaded = 0
            for img_url, title in matches:
                if downloaded >= max_per_char:
                    break
                    
                parts = [p.strip() for p in title.split("·")]
                artist = parts[1] if len(parts) > 1 else "未知"
                
                if calligrapher not in artist:
                    continue
                
                # 下载图片
                safe_name = f"U{ord(char):04X}_{downloaded}.png"
                output_path = out / safe_name
                
                try:
                    img_resp = session.get(img_url, timeout=10, verify=False)
                    if len(img_resp.content) > 500:
                        with open(str(output_path), 'wb') as f:
                            f.write(img_resp.content)
                        downloaded += 1
                except:
                    pass
                
                time.sleep(0.3)
            
            if downloaded > 0:
                success += 1
                done.add(char)
                # 保存进度
                with open(progress_file, "w", encoding="utf-8") as f:
                    json.dump({"done": list(done)}, f, ensure_ascii=False)
            else:
                fail_list.append((char, "未找到匹配图片"))
            
            time.sleep(delay)
            
        except requests.exceptions.RequestException as e:
            fail_list.append((char, str(e)))
            time.sleep(5)
    
    return success, len(fail_list), fail_list


def main():
    import argparse
    parser = argparse.ArgumentParser(description="批量下载四大书法家楷书数据")
    parser.add_argument("--chars", type=int, default=500, help="下载字数 (默认500)")
    parser.add_argument("--calligraphers", nargs="+", default=CALLIGRAPHERS,
                        help="指定书法家列表")
    parser.add_argument("--output", default="pipeline_data/scraped", help="输出目录")
    parser.add_argument("--delay", type=float, default=1.5, help="请求间隔秒数")
    parser.add_argument("--max-per-char", type=int, default=3, help="每字最多下载张数")
    parser.add_argument("--style", default="9", choices=["0","1","3","4","5","6","7","8","9","12","13"],
                        help="字体代码: 9楷书 8行书 7草书 6隶书 5魏碑 4简牍 3篆书 1章草 0高清所有 12篆刻 13png")
    args = parser.parse_args()
    
    chars = COMMON_CHARS[:args.chars]
    
    print(f"{'='*60}")
    print(f"  书法训练数据批量下载")
    print(f"  字符数: {len(chars)}")
    print(f"  书法家: {', '.join(args.calligraphers)}")
    print(f"  输出: {args.output}")
    print(f"  请求间隔: {args.delay}s")
    print(f"{'='*60}\n")
    
    session = create_session()
    
    results = {}
    for calligrapher in args.calligraphers:
        print(f"\n[下载] 书法家: {calligrapher}")
        s, f, fail_list = download_for_calligrapher(
            session, chars, calligrapher, args.output,
            style_code=args.style,
            max_per_char=args.max_per_char,
            delay=args.delay,
        )
        results[calligrapher] = {"success": s, "fail": f}
        print(f"  结果: 成功 {s} 字, 失败 {f} 字")
        
        if fail_list:
            print(f"  失败原因 (前3):")
            for char, reason in fail_list[:3]:
                print(f"    '{char}': {reason}")
        
        # 每个书法家之间暂停一下，避免被封
        time.sleep(5)
    
    # 汇总
    print(f"\n{'='*60}")
    print(f"  下载汇总")
    print(f"{'='*60}")
    total_success = 0
    for calligrapher, info in results.items():
        print(f"  {calligrapher}: 成功 {info['success']} 字, 失败 {info['fail']} 字")
        total_success += info['success']
    print(f"  总计成功: {total_success} 字")
    
    # 统计文件数
    print(f"\n  文件统计:")
    output_dir = Path(args.output)
    for d in sorted(output_dir.iterdir()):
        if d.is_dir() and not d.name.startswith("_"):
            count = len(list(d.glob("*.png"))) + len(list(d.glob("*.jpg")))
            print(f"    {d.name}: {count} 个文件")
    
    print(f"{'='*60}")


if __name__ == "__main__":
    main()

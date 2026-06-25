"""
Video: BV1bW411n7fY (av19390801) - 赵本山 念诗之王
"""
import requests
import json
import time
import os
import sys
import threading
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from xml.etree import ElementTree as ET

VIDEO_AID = 19390801
VIDEO_CID = 31621681       #B站的弹幕体系绑定的不是 AV号，而是 CID（Content ID）https://api.bilibili.com/x/web-interface/view?aid=19390801
VIDEO_DURATION = 152  # seconds
OUTPUT_FILE = "danmaku.json"
CHECKPOINT_FILE = "danmaku_checkpoint_v4.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",  # 告诉服务器，接受什么类型的数据
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",    
    "Accept-Encoding": "gzip, deflate, br",
    "Origin": "https://www.bilibili.com",
    "Referer": "https://www.bilibili.com/video/av19390801/",
    "Sec-Fetch-Dest": "empty",  # 告诉服务器，请求的目标是空的，不返回任何内容
    "Sec-Fetch-Mode": "cors",   # 告诉服务器，请求的模式是 CORS
    "Sec-Fetch-Site": "same-site",  #告诉服务器请求是从 B站的另一个子域名发出的
}   #Sec-Fetch-* 这三个头是 Chrome 浏览器自动附加的，脚本里手动加上是为了让请求看起来和浏览器发出的完全一致
START_DATE = "2018-02-11"   # 视频发布日期。Phase 3 的历史 API 从这个日期开始逐天请求
SEGMENT_STEP = 2  #  Phase 1 分段窗口大小（秒）。把 152 秒视频切成 2 秒一段，产生 76 个独立请求。
FETCH_DELAY = 0.15 #Phase 3 每次请求前的等待时间（秒）。避免返回 -412（请求太频繁），每个请求之间间隔 0.15 秒
MAX_WORKERS = 10 #phase开10个线程并行


'''B站的弹幕数据使用 **Protobuf（Protocol Buffers）** 编码传输。Protobuf 使用 Varint 编码整数：
- 每个字节的低7位存数据，最高位是"是否还有后续字节"的标记
- 0x80 = 128 = 二进制的 10000000，用来判断最高位'''
def read_varint(data, offset):  #解码
    result = 0
    shift = 0
    while offset < len(data):
        byte = data[offset]
        result |= (byte & 0x7F) << shift
        offset += 1
        if not (byte & 0x80):
            return result, offset
        shift += 7
    raise ValueError("Truncated varint")

#Protobuf
def parse_danmaku_elem(data):   #解析单条弹幕的Protobuf字段
    elem = {}
    offset = 0
    try:
        while offset < len(data):
            tag, offset = read_varint(data, offset) # 读取字段标记
            field_num = tag >> 3         # 字段编号（高5位）
            wire_type = tag & 0x7       # 数据类型（低3位）
            if wire_type == 0:       # Varint类型（整数）
                value, offset = read_varint(data, offset)
                elem[field_num] = value
            elif wire_type == 2:     # Length-delimited类型（字符串/字节数组）  
                length, offset = read_varint(data, offset)
                value = data[offset : offset + length]
                offset += length
                if field_num in (6, 7, 10, 12, 22): # 已知的字符串字段
                    try:
                        value = value.decode("utf-8", errors="replace")
                    except Exception:
                        value = ""
                elem[field_num] = value
            elif wire_type == 5:
                offset += 4
            else:
                break
    except Exception:
        pass
    return elem


def parse_dm_seg_mobile_reply(data):    #解析 API 响应的顶层容器	整个 API 响应的二进制	弹幕字典的列表
    danmaku_list = []
    offset = 0
    try:
        while offset < len(data):
            tag, offset = read_varint(data, offset)
            field_num = tag >> 3
            wire_type = tag & 0x7
            if wire_type == 2 and field_num == 1:
                length, offset = read_varint(data, offset)
                elem_data = data[offset : offset + length]
                offset += length
                elem = parse_danmaku_elem(elem_data)
                if elem:
                    danmaku_list.append(elem)
            elif wire_type == 0:
                _, offset = read_varint(data, offset)
            elif wire_type == 2:
                length, offset = read_varint(data, offset)
                offset += length
            else:
                break
    except Exception:
        pass
    return danmaku_list


def clean_danmaku(dm_list): #去重、清洗、标准化。
    seen = set()
    cleaned = []
    for dm in dm_list:  
        content = dm.get("content") or dm.get(7, "")    # 兼容两种数据来源的字段名差异，Phase 2 的 XML 解析出的弹幕字典用字符串键名 "content"。Phase 1 和 Phase 3 的 Protobuf 解析出的字典用数字键 7
        if not content or not isinstance(content, str) or not content.strip():
            continue    #都不满足就跳过
        content = content.strip()
        if content not in seen:    #去重标准化
            seen.add(content)
            cleaned.append({
                "content": content,
                "time": dm.get("time") or dm.get(2, 0),
                "color": dm.get("color") or dm.get(5, 0xFFFFFF),
                "mode": dm.get("mode") or dm.get(3, 1),
            })
    return cleaned


#分段API采集
#将 152 秒的视频按 2 秒为窗口（共 76 个窗口），逐个请求弹幕数据。每个窗口返回该时间段内的弹幕。
def fetch_segment(session, start_sec, end_sec): # requests 的会话对象   时间窗口
    params = {"type": 1, "oid": VIDEO_CID, "pid": VIDEO_AID,
              "segment_index": 1, "start": start_sec, "end": end_sec}
    resp = session.get(
        "https://api.bilibili.com/x/v2/dm/web/seg.so",
        params=params, timeout=15,
    )#200排除 403(反爬)、404(不存在)、5xx(服务器故障)
    if resp.status_code == 200 and len(resp.content) > 0 and resp.content[0] != 0x7B:   #JSON 文本的第一字符必然是代表字典的 {（即 0x7B）第一时间检查：B 站发给我的到底是真实的二进制弹幕
        return parse_dm_seg_mobile_reply(resp.content)  
    return []

#XML API采集
'''B站最早的弹幕协议是 XML 格式.
`<d p="时间,模式,字号,颜色,...">弹幕内容</d>`。
虽然是老协议，但可以一次性拉取较多弹幕，作为分段API的补充。'''
def fetch_danmaku_xml(session): #https://api.bilibili.com/x/v1/dm/list.so?oid=31621681
    resp = session.get(
        f"https://api.bilibili.com/x/v1/dm/list.so?oid={VIDEO_CID}",
        timeout=15,
    )
    if resp.status_code != 200:
        return []
    root = ET.fromstring(resp.content)  #Python 标准库的 XML 解析器
    results = []
    for d in root.iter("d"):    #遍历<d>标签
        attrs = d.get("p", "").split(",")
        content = (d.text or "").strip()
        if content:
            results.append({
                "content": content,
                "time": float(attrs[0]) * 1000 if len(attrs) > 0 and attrs[0] else 0,
            })
    return results


def create_session(cookie_str): #这个函数把 cookies.txt 里的原始 cookie 字符串，变成 requests 能自动携带的会话。
    session = requests.Session()    #—cookie 会被记住，后续所有请求自动带上，服务器就能认出"这是同一个登录用户"
    session.headers.update(HEADERS)
    if cookie_str:
        for item in cookie_str.split(";"):
            item = item.strip()
            if "=" in item:
                key, value = item.split("=", 1)
                session.cookies.set(key.strip(), value.strip(), domain=".bilibili.com")
    return session


#历史日期API采集
#从视频发布日（2018-02-11）到今天，每天一个请求。这个视频有 3000+ 天历史，用 10 个线程并行请求，大大提高速度。
def fetch_history_date(date_str, cookies_dict):
    time.sleep(FETCH_DELAY)
    params = {"type": 1, "oid": VIDEO_CID, "date": date_str}
    try:
        resp = requests.get(
            "https://api.bilibili.com/x/v2/dm/web/history/seg.so",
            params=params, headers=HEADERS, cookies=cookies_dict, timeout=15,
        )
        if resp.status_code == 200 and len(resp.content) > 0:
            if resp.content[0] == 0x7B:
                return date_str, 0, None
            dms = parse_dm_seg_mobile_reply(resp.content)
            return date_str, len(dms), dms
    except Exception:
        pass
    return date_str, 0, None


def main():
    print("=" * 60)
    print("Bilibili Danmaku Scraper v4 - All Methods Combined")
    print("Video: BV1bW411n7fY | 赵本山：我就是念诗之王！")
    print("Target: max possible danmaku from public APIs")
    print("=" * 60)

    # Load cookies
    cookie_file = "cookies.txt"
    if not os.path.exists(cookie_file):
        print("ERROR: cookies.txt not found!")
        return
    with open(cookie_file, "r", encoding="utf-8") as f:
        cookie_str = f.read().strip()

    session = create_session(cookie_str)
    cookies_dict = dict(session.cookies)

    # Verify login
    r = session.get("https://api.bilibili.com/x/web-interface/nav", timeout=10)
    nav = r.json()
    if nav.get("code") == 0 and nav["data"].get("isLogin"):
        print(f"Logged in as: {nav['data']['uname']}")
    else:
        print("Login failed!")
        return

    all_raw = []
    prev_cleaned = []

    # Load checkpoint
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
            cp = json.load(f)
            prev_cleaned = cp.get("cleaned_danmaku", [])
            print(f"\nResuming checkpoint: {len(prev_cleaned)} cleaned DM")

    # Phase 1: Segment API - time-windowed scan
    print(f"\n[Phase 1] Segment API - {SEGMENT_STEP}s windows, total {VIDEO_DURATION}s")
    segment_dm = []
    time_windows = [(t, min(t + SEGMENT_STEP, VIDEO_DURATION))
                    for t in range(0, VIDEO_DURATION, SEGMENT_STEP)]
    print(f"  {len(time_windows)} time windows to fetch")

    for i, (start_sec, end_sec) in enumerate(time_windows):
        dms = fetch_segment(session, start_sec, end_sec)
        segment_dm.extend(dms)
        if (i + 1) % 10 == 0:
            uniq = clean_danmaku(segment_dm + prev_cleaned)
            print(f"  [{i+1}/{len(time_windows)}] [{start_sec}-{end_sec}s] "
                  f"+{len(dms)} DM | unique so far: {len(uniq)}")
        time.sleep(0.05)

    all_raw.extend(segment_dm)
    seg_uniq = clean_danmaku(segment_dm)
    print(f"  Segment phase done: {len(segment_dm)} raw, {len(seg_uniq)} unique")

    # Phase 2: XML API
    print(f"\n[Phase 2] XML list API...")
    xml_data = fetch_danmaku_xml(session)
    all_raw.extend(xml_data)
    print(f"  XML: {len(xml_data)} DM")

    # Phase 3: History API per-date scan
    print(f"\n[Phase 3] History API date scan...")
    start_date = datetime.strptime(START_DATE, "%Y-%m-%d")
    end_date = datetime.now()
    all_dates = []
    current = start_date
    while current <= end_date:
        all_dates.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)            ## 生成从START_DATE到今天的所有日期列表
    print(f"  {len(all_dates)} dates, {MAX_WORKERS} workers")   

    lock = threading.Lock()
    history_dm = []
    capped_dates = []
    completed = 0
    last_print = 0
    last_checkpoint = 0

#多线程并发
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(fetch_history_date, d, cookies_dict): d
                   for d in all_dates}
        for future in as_completed(futures):
            date_str, count, dms = future.result()
            with lock:
                completed += 1
                if dms:
                    history_dm.extend(dms)
                    if count >= 1000:
                        capped_dates.append(date_str)

            if completed - last_print >= 500 or (dms and count >= 500): #每 500 天写一次检查点文件，防止程序崩溃后前功尽弃
                with lock:
                    pct = completed / len(all_dates) * 100
                    print(f"  [{completed}/{len(all_dates)}] {pct:.1f}% | "
                          f"dates with data: {len(set(capped_dates) if capped_dates else set())} | "
                          f"total history DM: {len(history_dm)}")
                    last_print = completed

            # 去重
            if completed - last_checkpoint >= 500:
                with lock:
                    combined = prev_cleaned + segment_dm + xml_data + history_dm
                    cl = clean_danmaku(combined)
                    with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
                        json.dump({"cleaned_danmaku": cl}, f, ensure_ascii=False)
                    print(f"  [checkpoint] {len(cl)} unique DM saved")
                    last_checkpoint = completed

    all_raw.extend(history_dm)

    # Phase 4: Deduplicate everything
    print(f"\n[Phase 4] Final dedup...")
    total_raw = len(prev_cleaned) + len(all_raw)
    combined = prev_cleaned + all_raw
    final = clean_danmaku(combined)
    print(f"  Total raw: {total_raw}")
    print(f"  Final unique: {len(final)}")

    # Save
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(final, f, ensure_ascii=False)
    print(f"Saved to {OUTPUT_FILE}")

    with open("danmaku_data.js", "w", encoding="utf-8") as f:
        f.write("const danmakuData = ")
        json.dump(final, f, ensure_ascii=False)
        f.write(";")
    print(f"Saved to danmaku_data.js")

    if os.path.exists(CHECKPOINT_FILE):
        os.remove(CHECKPOINT_FILE)

    print(f"\nDone! Final unique danmaku: {len(final)}")
    print(f"(Official danmaku count: 720,380 - Bilibili API limits prevent full download)")


if __name__ == "__main__":
    main()

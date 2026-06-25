import requests
import pymysql
import time
from datetime import datetime
import os


# ==================== 配置 ====================
MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "qwe123456",
    "charset": "utf8mb4",
}
DATABASE = "bilibili"
TABLE = "precious_videos"

API_URL = "https://api.bilibili.com/x/web-interface/popular/precious"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com",
}

# ==================== 建库建表 ====================
CREATE_DB = f"CREATE DATABASE IF NOT EXISTS `{DATABASE}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"

CREATE_TABLE = f"""
CREATE TABLE IF NOT EXISTS `{TABLE}` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `aid` BIGINT UNIQUE NOT NULL COMMENT '视频AV号',
    `bvid` VARCHAR(20) DEFAULT '' COMMENT '视频BV号',
    `title` VARCHAR(500) DEFAULT '' COMMENT '标题',
    `cover_url` VARCHAR(500) DEFAULT '' COMMENT '封面URL',
    `cover_image` MEDIUMBLOB DEFAULT NULL COMMENT '封面图片',
    `up_name` VARCHAR(200) DEFAULT '' COMMENT 'UP主名称',
    `up_mid` BIGINT DEFAULT 0 COMMENT 'UP主MID',
    `tname` VARCHAR(100) DEFAULT '' COMMENT '分区名称',
    `duration` INT DEFAULT 0 COMMENT '视频时长(秒)',
    `view_count` BIGINT DEFAULT 0 COMMENT '播放量',
    `danmaku_count` INT DEFAULT 0 COMMENT '弹幕量',
    `like_count` BIGINT DEFAULT 0 COMMENT '点赞量',
    `reply_count` INT DEFAULT 0 COMMENT '评论数',
    `favorite_count` BIGINT DEFAULT 0 COMMENT '收藏数',
    `coin_count` BIGINT DEFAULT 0 COMMENT '硬币数',
    `share_count` BIGINT DEFAULT 0 COMMENT '分享数',
    `pubdate` DATETIME DEFAULT NULL COMMENT '发布时间',
    `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

# =====================================


def fetch_precious_videos():        # api请求，获得视频列表
    """调用B站API获取入站必刷视频列表"""
    resp = requests.get(API_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()        # 检查状态码，抛异常
    data = resp.json()
    if data["code"] != 0:
        raise RuntimeError(f"API返回错误: code={data['code']}, message={data['message']}")
    return data["data"]["list"]


def transform_video(raw):   #raw为fetch_precious_videos返回值
    """提取需要的字段"""        #转换成扁平字典
    stat = raw.get("stat", {})     
    owner = raw.get("owner", {})
    return {
        "aid": raw["aid"],
        "bvid": raw.get("bvid", ""),
        "title": raw.get("title", ""),
        "cover_url": raw.get("pic", ""),
        "up_name": owner.get("name", ""),
        "up_mid": owner.get("mid", 0),
        "tname": raw.get("tname", ""),
        "duration": raw.get("duration", 0),
        "view_count": stat.get("view", 0),
        "danmaku_count": stat.get("danmaku", 0),
        "like_count": stat.get("like", 0),
        "reply_count": stat.get("reply", 0),
        "favorite_count": stat.get("favorite", 0),
        "coin_count": stat.get("coin", 0),
        "share_count": stat.get("share", 0),
        "pubdate": (
            datetime.fromtimestamp(raw["pubdate"]) if raw.get("pubdate") else None   #将Unix时间戳翻译成标准日期时间格式
        ),
    }


def download_cover(url):        #url为获取的视频列表的json中的cover_url字段的值
    """下载封面图片，返回二进制数据"""
    if not url:
        return None
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()        # 检查状态码，抛异常
        return resp.content            # 返回二进制数据
    except Exception as e:
        print(f" 下载封面失败 {url}: {e}")
        return None


def init_db(cursor):
    """初始化数据库和表"""
    cursor.execute(CREATE_DB)
    cursor.execute(f"USE `{DATABASE}`")
    # 删旧表重建
    cursor.execute(f"DROP TABLE IF EXISTS `{TABLE}`")
    cursor.execute(CREATE_TABLE)


def save_videos(cursor, videos):
    """批量插入/更新视频数据"""
    sql = f"""
    INSERT INTO `{TABLE}`
        (aid, bvid, title, cover_url, cover_image, up_name, up_mid, tname, duration,
         view_count, danmaku_count, like_count, reply_count,
         favorite_count, coin_count, share_count, pubdate)
    VALUES
        (%(aid)s, %(bvid)s, %(title)s, %(cover_url)s, %(cover_image)s, %(up_name)s, %(up_mid)s, %(tname)s, %(duration)s,
         %(view_count)s, %(danmaku_count)s, %(like_count)s, %(reply_count)s,
         %(favorite_count)s, %(coin_count)s, %(share_count)s, %(pubdate)s)
    ON DUPLICATE KEY UPDATE
        bvid=VALUES(bvid), title=VALUES(title),
        cover_url=VALUES(cover_url), cover_image=VALUES(cover_image),
        up_name=VALUES(up_name), up_mid=VALUES(up_mid), tname=VALUES(tname),
        duration=VALUES(duration),
        view_count=VALUES(view_count), danmaku_count=VALUES(danmaku_count),
        like_count=VALUES(like_count), reply_count=VALUES(reply_count),
        favorite_count=VALUES(favorite_count), coin_count=VALUES(coin_count),
        share_count=VALUES(share_count), pubdate=VALUES(pubdate),
        updated_at=CURRENT_TIMESTAMP
    """
    count = 0
    for v in videos:
        cursor.execute(sql, v)  #v为字典，包含视频的所有字段
        count += 1
        if count % 20 == 0:
            print(f"  已保存 {count}/{len(videos)}")
    return count


def main():
    print("=" * 50)
    print("B站入站必刷爬虫")
    print("=" * 50)

    # 1. 获取API数据
    print("1/4 正在获取API数据...")
    raw_list = fetch_precious_videos()
    print(f"  获取到 {len(raw_list)} 个视频")

    # 2. 转换数据
    print("2/4 正在转换数据...")
    videos = [transform_video(v) for v in raw_list]     # 转换视频数据，将raw_list中每一个视频数据转换成字典
    total_view = sum(v["view_count"] for v in videos)
    print(f"  总播放量: {total_view:,}")

    # 3. 下载封面图片
    print("3/4 正在下载封面图片...")
    for i, v in enumerate(videos):
        if v["cover_url"]:
            v["cover_image"] = download_cover(v["cover_url"])
        else:
            v["cover_image"] = None
        if (i + 1) % 20 == 0:
            print(f"  已下载 {i + 1}/{len(videos)}")

    # 4. 存入MySQL
    print("4/4 正在存入MySQL...")
    conn = pymysql.connect(**MYSQL_CONFIG)
    try:
        with conn.cursor() as cur:
            init_db(cur)
            saved = save_videos(cur, videos)
            conn.commit()
            print(f"  成功保存 {saved} 条记录")
    finally:
        conn.close()

    print("=" * 50)
    print("完成!")
    print(f"数据库: {DATABASE}.{TABLE}")
    print("=" * 50)


if __name__ == "__main__":
    main()

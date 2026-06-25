import requests
import pymysql
import time
from datetime import datetime

# ==================== 配置 ====================
MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "qwe123456",
    "charset": "utf8mb4",
}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com",
}
TAG_API = "https://api.bilibili.com/x/tag/archive/tags"  #查找单个：https://api.bilibili.com/x/tag/archive/tags?bvid=BV1AM4y1M71p


# ==================== 建表 ====================
CREATE_VIDEO_KW = """
CREATE TABLE IF NOT EXISTS `video_keywords` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `aid` BIGINT NOT NULL COMMENT '视频AV号',
    `bvid` VARCHAR(20) NOT NULL COMMENT '视频BV号',
    `tag_name` VARCHAR(200) NOT NULL COMMENT '标签名',
    UNIQUE KEY `uk_video_tag` (`aid`, `tag_name`),   #同一个视频的同一个标签不会重复插入
    KEY `idx_tag` (`tag_name`),
    KEY `idx_bvid` (`bvid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""

CREATE_KW_STATS = """
CREATE TABLE IF NOT EXISTS `keyword_stats` (    #存储去重后的标签和出现次数
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `tag_name` VARCHAR(200) UNIQUE NOT NULL COMMENT '标签名',
    `count` INT DEFAULT 0 COMMENT '出现次数',
    `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""


def fetch_tags(bvid, max_retries=3):
    """获取单个视频的标签列表"""
    for attempt in range(max_retries):
        try:
            resp = requests.get(TAG_API, params={"bvid": bvid}, headers=HEADERS, timeout=30)
            data = resp.json()
            if data["code"] == 0:
                return [t["tag_name"] for t in data["data"]]
            elif data["code"] == -412:      #请求太频繁
                time.sleep(2)   #反爬
                continue
            return []
        except Exception:
            if attempt < max_retries - 1:
                time.sleep(2)
            else:
                print(f"  获取{bvid}标签失败(已重试{max_retries}次)")
                return []
    return []


def main():
    print("=" * 50)
    print("B站入站必刷 — 关键词爬取与计数")
    print("=" * 50)

    conn = pymysql.connect(**MYSQL_CONFIG)
    try:
        cur = conn.cursor()
        cur.execute("USE bilibili")

        # 建表
        cur.execute(CREATE_VIDEO_KW)
        cur.execute(CREATE_KW_STATS)

        # 取所有bvids
        cur.execute("SELECT aid, bvid FROM precious_videos ORDER BY view_count DESC")
        videos = cur.fetchall()
        print(f"共 {len(videos)} 个视频")

        # 爬取每个视频的标签
        all_tags = []
        for i, (aid, bvid) in enumerate(videos):
            tags = fetch_tags(bvid)
            for tag in tags:
                all_tags.append(tag)
                cur.execute(
                    "INSERT IGNORE INTO video_keywords (aid, bvid, tag_name) VALUES (%s, %s, %s)",
                    (aid, bvid, tag),
                )
            if tags:
                time.sleep(0.3)  # 避免请求过快
            if (i + 1) % 20 == 0:
                print(f"  已处理 {i + 1}/{len(videos)} ({bvid}: {len(tags)}个标签)")

        conn.commit()

        # 计数每种标签出现的次数，分组数数
        cur.execute("""
            INSERT INTO keyword_stats (tag_name, count)
            SELECT tag_name, COUNT(*) FROM video_keywords GROUP BY tag_name # 将相同标签合并，COUNT(*) 数每组行数
            ON DUPLICATE KEY UPDATE count=VALUES(count)
        """)
        conn.commit()

        # 查TOP30
        cur.execute("SELECT tag_name, count FROM keyword_stats ORDER BY count DESC LIMIT 30")
        top = cur.fetchall()

        print(f"\n{'=' * 50}")
        print("关键词频次统计 TOP 30")
        print(f"{'=' * 50}")
        print(f"{'排名':<5} {'关键词':<20} {'次数':<5}")
        print("-" * 35)
        for rank, (tag, cnt) in enumerate(top, 1):
            print(f"{rank:<5} {tag:<20} {cnt:<5}")

        # 汇总
        cur.execute("SELECT COUNT(*) FROM keyword_stats")
        total_kw = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM video_keywords")
        total_rel = cur.fetchone()[0]
        print("-" * 35)
        print(f"去重关键词总数: {total_kw}")
        print(f"视频-标签关系总数: {total_rel}")

    finally:
        conn.close()

    print("=" * 50)
    print("完成! 数据已存入 bilibili.video_keywords 和 bilibili.keyword_stats")


if __name__ == "__main__":
    main()

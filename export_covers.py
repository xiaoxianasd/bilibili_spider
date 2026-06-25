import pymysql  # MySQL 中以 MEDIUMBLOB 存储的封面图片批量导出为 JPG 文件。
import os
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

conn = pymysql.connect(
    host="localhost", user="root", password="qwe123456",
    database="bilibili", charset="utf8mb4"
)
cur = conn.cursor()
cur.execute("SELECT bvid, title, cover_image FROM precious_videos WHERE cover_image IS NOT NULL")

out_dir = "covers"
os.makedirs(out_dir, exist_ok=True)

rows = cur.fetchall()
for bvid, title, img in rows:
    safe_title = "".join(c for c in title if c not in r'\/:*?"<>|')[:30]
    fname = f"{bvid}_{safe_title}.jpg"
    with open(os.path.join(out_dir, fname), "wb") as f:
        f.write(img)
    print(f"  导出: {fname}")

cur.close()
conn.close()
print(f"\n导出完成，共 {len(rows)} 张，保存在 ./{out_dir}/ 目录")

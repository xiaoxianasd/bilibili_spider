"""Flask API for Bilibili precious videos dashboard."""
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import pymysql
import os

app = Flask(__name__)
CORS(app)

MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "qwe123456",
    "database": "bilibili",
    "charset": "utf8mb4",
    "cursorclass": pymysql.cursors.DictCursor,
}


def get_db():
    return pymysql.connect(**MYSQL_CONFIG)


@app.route("/api/overview")
def overview():
    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT
            COUNT(*) AS total_videos,
            COUNT(DISTINCT up_mid) AS total_ups,
            COUNT(DISTINCT tname) AS total_categories,
            SUM(view_count) AS total_views,
            SUM(like_count) AS total_likes,
            SUM(danmaku_count) AS total_danmaku,
            SUM(reply_count) AS total_replies,
            SUM(favorite_count) AS total_favorites,
            SUM(coin_count) AS total_coins,
            SUM(share_count) AS total_shares,
            ROUND(AVG(view_count), 0) AS avg_views,
            ROUND(AVG(like_count), 0) AS avg_likes,
            MIN(pubdate) AS first_video_date,
            MAX(pubdate) AS last_video_date
        FROM precious_videos
    """)
    row = cur.fetchone()
    cur.close()
    db.close()
    return jsonify(row)


@app.route("/api/videos")
def videos():
    sort_by = request.args.get("sort", "view_count")
    order = request.args.get("order", "desc")
    limit = request.args.get("limit", 20, type=int)
    offset = request.args.get("offset", 0, type=int)
    allowed_sort = [
        "view_count", "like_count", "danmaku_count", "reply_count",
        "favorite_count", "coin_count", "share_count", "duration", "pubdate"
    ]
    if sort_by not in allowed_sort:
        sort_by = "view_count"
    direction = "DESC" if order == "desc" else "ASC"

    db = get_db()
    cur = db.cursor()
    cur.execute(f"""
        SELECT aid, bvid, title, cover_url, up_name, up_mid, tname,
               duration, view_count, danmaku_count, like_count,
               reply_count, favorite_count, coin_count, share_count,
               pubdate
        FROM precious_videos
        ORDER BY {sort_by} {direction}
        LIMIT %s OFFSET %s
    """, (limit, offset))
    rows = cur.fetchall()
    for r in rows:
        r["pubdate"] = r["pubdate"].strftime("%Y-%m-%d") if r["pubdate"] else None
    cur.close()
    db.close()
    return jsonify(rows)


@app.route("/api/categories")
def categories():
    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT tname, COUNT(*) AS count,
               SUM(view_count) AS total_views,
               ROUND(AVG(view_count), 0) AS avg_views
        FROM precious_videos
        GROUP BY tname
        ORDER BY count DESC
    """)
    rows = cur.fetchall()
    cur.close()
    db.close()
    return jsonify(rows)


@app.route("/api/tags")
def tags():
    limit = request.args.get("limit", 30, type=int)
    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT tag_name, count
        FROM keyword_stats
        ORDER BY count DESC, tag_name
        LIMIT %s
    """, (limit,))
    rows = cur.fetchall()
    cur.close()
    db.close()
    return jsonify(rows)


@app.route("/api/timeline")
def timeline():
    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT YEAR(pubdate) AS year, COUNT(*) AS count,
               SUM(view_count) AS total_views,
               ROUND(AVG(view_count), 0) AS avg_views
        FROM precious_videos
        WHERE pubdate IS NOT NULL
        GROUP BY YEAR(pubdate)
        ORDER BY year
    """)
    rows = cur.fetchall()
    cur.close()
    db.close()
    return jsonify(rows)


@app.route("/api/video/<int:aid>/tags")
def video_tags(aid):
    db = get_db()
    cur = db.cursor()
    cur.execute(
        "SELECT tag_name FROM video_keywords WHERE aid = %s", (aid,))
    rows = cur.fetchall()
    cur.close()
    db.close()
    return jsonify([r["tag_name"] for r in rows])


@app.route("/api/stats/views-vs-likes")
def views_vs_likes():
    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT bvid, title, up_name, tname,
               view_count, like_count, danmaku_count
        FROM precious_videos
    """)
    rows = cur.fetchall()
    cur.close()
    db.close()
    return jsonify(rows)


@app.route("/api/danmaku")
def danmaku():
    aid = request.args.get("aid", 19390801, type=int)
    limit = request.args.get("limit", 5000, type=int)
    offset = request.args.get("offset", 0, type=int)
    db = get_db()
    cur = db.cursor()
    cur.execute(
        """SELECT content, time_ms, color, mode
           FROM danmaku WHERE aid = %s
           ORDER BY time_ms
           LIMIT %s OFFSET %s""",
        (aid, limit, offset),
    )
    rows = cur.fetchall()
    cur.close()
    db.close()
    return jsonify(rows)


@app.route("/api/danmaku/count")
def danmaku_count():
    aid = request.args.get("aid", 19390801, type=int)
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) AS cnt FROM danmaku WHERE aid = %s", (aid,))
    row = cur.fetchone()
    cur.close()
    db.close()
    return jsonify({"aid": aid, "count": row["cnt"]})


@app.route("/video/<path:filename>")
def serve_video(filename):
    video_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video")
    return send_from_directory(video_dir, filename)


@app.route("/")
def index():
    dashboard_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vue-dashboard")
    return send_from_directory(dashboard_dir, "index.html")


@app.route("/<path:filename>")
def serve_static(filename):
    # Let /video/... be handled by the dedicated video route
    if filename.startswith("video/"):
        return "Not found", 404
    dashboard_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vue-dashboard")
    return send_from_directory(dashboard_dir, filename)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

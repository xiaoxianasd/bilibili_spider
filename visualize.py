import pymysql
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from wordcloud import WordCloud
import numpy as np
import os

# ==================== 全局设置 ====================
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

OUT_DIR = "charts"
os.makedirs(OUT_DIR, exist_ok=True)

CONN = pymysql.connect(
    host="localhost", user="root", password="qwe123456",
    database="bilibili", charset="utf8mb4",
    cursorclass=pymysql.cursors.Cursor,
)


def fmt_num(n):
    """格式化大数字为 K / 万 / 亿"""
    if n >= 1e8:
        return f"{n / 1e8:.1f}亿"
    if n >= 1e4:
        return f"{n / 1e4:.1f}万"
    if n >= 1e3:
        return f"{n / 1e3:.1f}K"
    return str(int(n))


def save(fig, name):
    path = os.path.join(OUT_DIR, name)
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  已保存: {name}")


# ==================== 图表1：播放量 TOP15 ====================
def chart_top_views(cur):
    cur.execute("""
        SELECT bvid, LEFT(title, 25) as short_title, view_count / 10000.0 as vw
        FROM precious_videos ORDER BY view_count ASC LIMIT 15
    """)
    rows = cur.fetchall()

    fig, ax = plt.subplots(figsize=(12, 7))
    names = [r[1] for r in rows]
    vals = [r[2] for r in rows]
    colors = plt.cm.Reds(np.linspace(0.4, 0.9, len(rows)))

    bars = ax.barh(names, vals, color=colors, edgecolor="#c0392b", linewidth=0.5)
    for bar, v in zip(bars, vals):
        ax.text(bar.get_width() + 50, bar.get_y() + bar.get_height() / 2,
                f"{v:.0f}万", va="center", fontsize=8, color="#333")

    ax.set_title("B站入站必刷 — 播放量 TOP 15", fontsize=16, fontweight="bold", pad=15)
    ax.set_xlabel("播放量（万）", fontsize=11)
    ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f万"))
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "01_播放量TOP15.png")


# ==================== 图表2：分区饼图 ====================
def chart_category_pie(cur):
    cur.execute("""
        SELECT tname, COUNT(*) as cnt FROM precious_videos
        GROUP BY tname ORDER BY cnt DESC
    """)
    rows = cur.fetchall()

    fig, ax = plt.subplots(figsize=(10, 8))
    labels = [r[0] if r[0] else "未知" for r in rows]
    sizes = [r[1] for r in rows]
    colors = plt.cm.Set3(np.linspace(0, 1, len(labels)))
    explode = [0.02] * len(labels)

    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, autopct="%1.1f%%",
        colors=colors, explode=explode,
        pctdistance=0.82, labeldistance=1.08
    )
    for t in autotexts:
        t.set_fontsize(9)
        t.set_color("#333")
    for t in texts:
        t.set_fontsize(10)

    ax.set_title("B站入站必刷 — 视频分区分布", fontsize=16, fontweight="bold", pad=15)
    save(fig, "02_分区分布.png")


# ==================== 图表3：弹幕量 TOP10 ====================
def chart_top_danmaku(cur):
    cur.execute("""
        SELECT LEFT(title, 20) as st, danmaku_count / 10000.0 as dk
        FROM precious_videos ORDER BY danmaku_count ASC LIMIT 10
    """)
    rows = cur.fetchall()

    fig, ax = plt.subplots(figsize=(10, 5.5))
    names = [r[0] for r in rows]
    vals = [r[1] for r in rows]
    colors = plt.cm.Blues(np.linspace(0.4, 0.9, len(rows)))

    bars = ax.barh(names, vals, color=colors, edgecolor="#2980b9", linewidth=0.5)
    for bar, v in zip(bars, vals):
        ax.text(bar.get_width() + 0.3, bar.get_y() + bar.get_height() / 2,
                f"{v:.1f}万", va="center", fontsize=8, color="#333")

    ax.set_title("B站入站必刷 — 弹幕量 TOP 10", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("弹幕量（万）", fontsize=11)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "03_弹幕量TOP10.png")


# ==================== 图表4：点赞量 TOP10 ====================
def chart_top_likes(cur):
    cur.execute("""
        SELECT LEFT(title, 20) as st, like_count / 10000.0 as lk
        FROM precious_videos ORDER BY like_count ASC LIMIT 10
    """)
    rows = cur.fetchall()

    fig, ax = plt.subplots(figsize=(10, 5.5))
    names = [r[0] for r in rows]
    vals = [r[1] for r in rows]
    colors = plt.cm.Oranges(np.linspace(0.4, 0.9, len(rows)))

    bars = ax.barh(names, vals, color=colors, edgecolor="#e67e22", linewidth=0.5)
    for bar, v in zip(bars, vals):
        ax.text(bar.get_width() + 2, bar.get_y() + bar.get_height() / 2,
                f"{v:.0f}万", va="center", fontsize=8, color="#333")

    ax.set_title("B站入站必刷 — 点赞量 TOP 10", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("点赞量（万）", fontsize=11)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "04_点赞量TOP10.png")


# ==================== 图表5：播放/弹幕/点赞 散点矩阵 ====================
def chart_scatter(cur):
    cur.execute("""
        SELECT view_count, danmaku_count, like_count, LEFT(title, 15) as st
        FROM precious_videos
    """)
    rows = cur.fetchall()

    views = np.array([r[0] for r in rows])
    danmakus = np.array([r[1] for r in rows])
    likes = np.array([r[2] for r in rows])

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # 播放 vs 弹幕
    ax = axes[0]
    ax.scatter(views / 1e4, danmakus / 1e4, c=likes / 1e4, cmap="YlOrRd",
               alpha=0.75, edgecolors="#333", linewidth=0.3, s=60)
    ax.set_xlabel("播放量（万）", fontsize=11)
    ax.set_ylabel("弹幕量（万）", fontsize=11)
    ax.set_title("播放量 vs 弹幕量", fontsize=13, fontweight="bold")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # 播放 vs 点赞
    ax = axes[1]
    ax.scatter(views / 1e4, likes / 1e4, c=danmakus / 1e4, cmap="Blues",
               alpha=0.75, edgecolors="#333", linewidth=0.3, s=60)
    ax.set_xlabel("播放量（万）", fontsize=11)
    ax.set_ylabel("点赞量（万）", fontsize=11)
    ax.set_title("播放量 vs 点赞量", fontsize=13, fontweight="bold")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.suptitle("B站入站必刷 — 三维数据关系", fontsize=15, fontweight="bold", y=1.01)
    save(fig, "05_散点矩阵.png")


# ==================== 图表6：三指标总览 ====================
def chart_summary(cur):
    cur.execute("""
        SELECT LEFT(title, 18) as st, view_count / 1e4, danmaku_count / 1e4, like_count / 1e4
        FROM precious_videos ORDER BY view_count DESC LIMIT 10
    """)
    rows = cur.fetchall()

    names = [r[0] for r in rows]
    views = [r[1] for r in rows]
    danmakus = [r[2] for r in rows]
    likes = [r[3] for r in rows]

    x = np.arange(len(names))
    w = 0.25

    fig, ax = plt.subplots(figsize=(14, 7))
    b1 = ax.bar(x - w, views, w, label="播放量(万)", color="#e74c3c", alpha=0.85)
    b2 = ax.bar(x, danmakus, w, label="弹幕量(万)", color="#3498db", alpha=0.85)
    b3 = ax.bar(x + w, likes, w, label="点赞量(万)", color="#f39c12", alpha=0.85)

    ax.set_title("B站入站必刷 — TOP10 三指标对比", fontsize=15, fontweight="bold", pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=30, ha="right", fontsize=8)
    ax.legend(loc="upper right", fontsize=9)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_ylabel("数量（万）", fontsize=11)

    save(fig, "06_三指标对比.png")


# ==================== 图表7：关键词词云 ====================
def chart_wordcloud(cur):
    cur.execute("SELECT tag_name, count FROM keyword_stats")
    rows = cur.fetchall()
    freq = {tag: cnt for tag, cnt in rows if len(tag) > 1}

    wc = WordCloud(
        font_path="C:/Windows/Fonts/msyh.ttc",
        width=1200, height=600,
        background_color="white",
        colormap="autumn",
        max_words=150,
        relative_scaling=0.6,
        collocations=False,
    ).generate_from_frequencies(freq)

    fig, ax = plt.subplots(figsize=(14, 7))
    ax.imshow(wc, interpolation="bilinear")
    ax.axis("off")
    ax.set_title("B站入站必刷 — 关键词词云", fontsize=18, fontweight="bold", pad=15)
    save(fig, "07_关键词词云.png")


# ==================== 图表8：UP主作品数 ====================
def chart_top_ups(cur):
    cur.execute("""
        SELECT up_name, COUNT(*) as cnt FROM precious_videos
        GROUP BY up_name ORDER BY cnt DESC LIMIT 12
    """)
    rows = list(cur.fetchall())
    rows.reverse()

    fig, ax = plt.subplots(figsize=(10, 5.5))
    names = [f"{r[0]}    " for r in rows]
    vals = [r[1] for r in rows]
    colors = plt.cm.Purples(np.linspace(0.4, 0.9, len(rows)))

    bars = ax.barh(names, vals, color=colors, edgecolor="#8e44ad", linewidth=0.5)
    for bar, v in zip(bars, vals):
        ax.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height() / 2,
                f"{v}个", va="center", fontsize=10, color="#333")

    ax.set_title("B站入站必刷 — UP主作品数排行", fontsize=14, fontweight="bold", pad=12)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_xticks(range(0, max(vals) + 1))
    save(fig, "08_UP主作品数.png")


# ==================== 图表9：播放量分布直方图 ====================
def chart_histogram(cur):
    cur.execute("SELECT view_count FROM precious_videos")
    rows = cur.fetchall()
    views = np.array([r[0] for r in rows]) / 1e4

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.hist(views, bins=20, color="#3498db", edgecolor="white", alpha=0.85)
    ax.axvline(np.median(views), color="#e74c3c", linestyle="--", linewidth=1.5,
               label=f"中位数: {np.median(views):.0f}万")
    ax.axvline(np.mean(views), color="#f39c12", linestyle="--", linewidth=1.5,
               label=f"平均数: {np.mean(views):.0f}万")
    ax.legend(fontsize=10)
    ax.set_title("B站入站必刷 — 播放量分布", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("播放量（万）", fontsize=11)
    ax.set_ylabel("视频数", fontsize=11)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "09_播放量分布.png")


# ==================== 图表10：弹幕/点赞占比 ====================
def chart_danmaku_like_ratio(cur):
    cur.execute("""
        SELECT LEFT(title, 16) as st, danmaku_count * 1.0 / view_count * 100,
               like_count * 1.0 / view_count * 100
        FROM precious_videos WHERE view_count > 0
        ORDER BY danmaku_count * 1.0 / view_count DESC LIMIT 10
    """)
    rows = cur.fetchall()

    names = [r[0] for r in rows]
    ratios_d = [r[1] for r in rows]
    ratios_l = [r[2] for r in rows]
    x = np.arange(len(names))
    w = 0.35

    fig, ax = plt.subplots(figsize=(12, 6))
    b1 = ax.bar(x - w / 2, ratios_d, w, label="弹幕率(%)", color="#3498db", alpha=0.85)
    b2 = ax.bar(x + w / 2, ratios_l, w, label="点赞率(%)", color="#e74c3c", alpha=0.85)

    for bar, v in zip(b1, ratios_d):
        if v > 0.1:
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.05,
                    f"{v:.1f}", ha="center", fontsize=7, color="#333")
    for bar, v in zip(b2, ratios_l):
        if v > 0.1:
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.05,
                    f"{v:.1f}", ha="center", fontsize=7, color="#333")

    ax.set_title("B站入站必刷 — 弹幕/点赞率 TOP10", fontsize=14, fontweight="bold", pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=30, ha="right", fontsize=8)
    ax.legend(fontsize=10)
    ax.set_ylabel("占比 (%)", fontsize=11)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "10_互动率TOP10.png")


def main():
    print("=" * 50)
    print("B站入站必刷 — 数据可视化")
    print("=" * 50)

    cur = CONN.cursor()

    chart_top_views(cur)
    chart_category_pie(cur)
    chart_top_danmaku(cur)
    chart_top_likes(cur)
    chart_scatter(cur)
    chart_summary(cur)
    chart_wordcloud(cur)
    chart_top_ups(cur)
    chart_histogram(cur)
    chart_danmaku_like_ratio(cur)

    cur.close()
    CONN.close()

    print(f"\n完成! 共生成 10 张图表，保存在 ./{OUT_DIR}/ 目录")
    files = os.listdir(OUT_DIR)
    for f in sorted(files):
        size = os.path.getsize(os.path.join(OUT_DIR, f))
        print(f"  {f}  ({size/1024:.0f} KB)")


if __name__ == "__main__":
    main()

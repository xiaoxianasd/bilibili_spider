#   B站「入站必刷」爬虫 + 数据分析

> 爬取 [B站入站必刷 98 个视频](https://www.bilibili.com/v/popular/history) 的全维度数据，含封面图片、关键词标签、弹幕数据，并提供可视化分析和 PPT 生成。

##   项目结构

```
bilibili_exp/
│
├── bilibili_spider.py      # [核心] 爬取98个视频元数据 + 封面图片 → MySQL
├── crawl_keywords.py       # [核心] 爬取每个视频的关键词标签 + 频次统计 → MySQL
├── danmaku_scraper_v4.py   # [扩展] 爬取单视频完整弹幕（含历史弹幕池）
├── api_server.py           # [展示] Flask API 数据接口服务
│
├── visualize.py            # [可视化] 从 MySQL 读取数据生成 10 张分析图表
├── export_covers.py        # [工具] 从 MySQL BLOB 导出封面图片到本地
├── build_ppt.py            # [工具] 生成答辩/汇报用的 PPT 演示文稿
│
├── 数据分析报告.md          # 分析报告（含洞察和结论）
│
├── charts/                 # 生成的可视化图表 (10张 PNG)
│   ├── 01_播放量TOP15.png
│   ├── 02_分区分布.png
│   ├── 03_弹幕量TOP10.png
│   ├── 04_点赞量TOP10.png
│   ├── 05_散点矩阵.png
│   ├── 06_三指标对比.png
│   ├── 07_关键词词云.png
│   ├── 08_UP主作品数.png
│   ├── 09_播放量分布.png
│   └── 10_互动率TOP10.png
│
└── covers/                 #  98 张封面图片 (JPEG)
    ├── BV1MN4y177PB_回村三天，二舅治好了我的精神内耗.jpg
    ├── BV1bW411n7fY_【春晚鬼畜】赵本山：我就是念诗之王！.jpg
    └── ... (共 98 张)
```

##  🗄️ 数据库结构

| 表名 | 说明 | 关键字段 |
|------|------|----------|
| `bilibili.precious_videos` | 视频主表 | aid, bvid, title, **cover_image**, up_name, view_count, danmaku_count, like_count, pubdate |
| `bilibili.video_keywords` | 视频-标签关联表 | aid, bvid, tag_name |
| `bilibili.keyword_stats` | 关键词频次统计 | tag_name, count |

##   快速开始

### 1. 环境要求

```bash
pip install requests pymysql matplotlib seaborn wordcloud pillow
```

- Python **3.10+**
- MySQL（root 密码: `qwe123456`）

### 2. 运行爬虫

```bash
# 步骤1: 爬取视频数据 + 封面图片 (98个视频)
python bilibili_spider.py

# 步骤2: 爬取每个视频的关键词标签
python crawl_keywords.py
```

### 3. 数据可视化

```bash
# 从 MySQL 读取数据，生成 10 张分析图表到 charts/
python visualize.py
```

### 4. 导出封面图片

```bash
# 从 MySQL BLOB 字段导出所有封面到 covers/
python export_covers.py
```

### 5. 启动 API 服务

```bash
# 启动 Flask 数据接口 (需安装 flask, flask-cors)
python api_server.py
```

##   数据概览

| 指标 | 数值 |
|------|------|
| 视频总数 | **98** |
| 总播放量 | **22.9 亿** |
| 平均播放量 | **2,337 万** |
| 涉及分区 | **30 个** |
| 不重复 UP 主 | **~90 位** |
| 去重关键词 | **545 个** |
| 平均每视频标签 | **6.9 个** |

##  可视化图表清单

| 编号 | 文件名 | 内容 | 类型 |
|------|--------|------|------|
| 01 | `01_播放量TOP15.png` | 播放量最高的 15 个视频 | 横向柱状图 |
| 02 | `02_分区分布.png` | 视频分区占比分布 | 饼图 |
| 03 | `03_弹幕量TOP10.png` | 弹幕最多的 10 个视频 | 横向柱状图 |
| 04 | `04_点赞量TOP10.png` | 点赞最多的 10 个视频 | 横向柱状图 |
| 05 | `05_散点矩阵.png` | 播放量 vs 弹幕 / 播放量 vs 点赞 | 散点图 |
| 06 | `06_三指标对比.png` | TOP10 播放/弹幕/点赞分组对比 | 分组柱状图 |
| 07 | `07_关键词词云.png` | 全量关键词词云 | 词云图 |
| 08 | `08_UP主作品数.png` | 入选作品最多的 UP 主 | 横向柱状图 |
| 09 | `09_播放量分布.png` | 播放量直方图 + 中位数/均值线 | 直方图 |
| 10 | `10_互动率TOP10.png` | 弹幕率 / 点赞率最高的视频 | 分组柱状图 |

##   核心 API

| 接口 | URL |
|------|-----|
| 入站必刷列表 | `https://api.bilibili.com/x/web-interface/popular/precious` |
| 视频标签 | `https://api.bilibili.com/x/tag/archive/tags?bvid={bvid}` |
| 视频详情 | `https://api.bilibili.com/x/web-interface/view?aid={aid}` |

##   关键发现

- **头部效应显著**: TOP1 播放 1.28 亿，是平均值的 5 倍以上
- **二创文化主导**: MAD/AMV/鬼畜/同人手书 占 25%+
- **圈层互动更深**: 播放量低的视频弹幕率反而更高（最高 9% vs 平均 1%）
- **"B站之光"标签**: 代表社区集体认同的稀缺标签，出现 10 次
- **分区高度分散**: 30 个分区无绝对主导，最大仅 14%

详见 [数据分析报告.md](数据分析报告.md)

##  许可

仅供学习交流使用。数据来源于 B站公开 API。

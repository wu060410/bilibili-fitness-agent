"""数据分析：部位分类、热度统计、排行、关键词词频。"""
from __future__ import annotations

import re
from collections import Counter

import pandas as pd

# 部位关键词词典：标题/简介命中即归类（可多标签，统计时取第一个命中）
BODY_PART_KEYWORDS: dict[str, list[str]] = {
    "胸": ["胸肌", "卧推", "练胸", "飞鸟", "俯卧撑"],
    "背": ["背肌", "练背", "引体向上", "划船", "高位下拉", "硬拉"],
    "腿": ["练腿", "深蹲", "腿部", "臀腿", "臀肌", "小腿"],
    "手臂": ["二头", "三头", "手臂", "弯举", "臂屈伸"],
    "肩": ["肩部", "练肩", "推肩", "侧平举", "三角肌"],
    "腹肌": ["腹肌", "马甲线", "卷腹", "核心训练", "瘦肚子"],
    "有氧": ["有氧", "跑步", "跳绳", "燃脂", "减脂操", "HIIT", "hiit", "健身操", "帕梅拉"],
    "全身": ["全身", "居家训练", "跟练", "新手训练"],
}


def classify_body_part(text: str) -> str:
    for part, keywords in BODY_PART_KEYWORDS.items():
        if any(kw in text for kw in keywords):
            return part
    return "综合"


def add_body_part(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["body_part"] = (df["title"].fillna("") + " " + df["description"].fillna("")).map(
        classify_body_part
    )
    return df


def body_part_stats(df: pd.DataFrame) -> pd.DataFrame:
    """各部位视频数、总播放量、平均播放量。"""
    df = add_body_part(df)
    stats = (
        df.groupby("body_part")
        .agg(videos=("bvid", "count"), total_play=("play", "sum"), avg_play=("play", "mean"))
        .round(0)
        .sort_values("total_play", ascending=False)
        .reset_index()
    )
    return stats


def top_videos(df: pd.DataFrame, n: int = 10, by: str = "play") -> pd.DataFrame:
    # body_part 必须随排行一起返回：分类是关键词单标签口径（取首个命中），
    # 与 body_part_stats 同源，避免调用方（如 Agent）按标题自行推断部位、
    # 与分组统计口径冲突。
    if "body_part" not in df.columns:
        df = add_body_part(df)
    cols = ["title", "author", "body_part", "play", "like", "danmaku", "favorites"]
    return df.sort_values(by, ascending=False).head(n)[cols].reset_index(drop=True)


def title_keywords(df: pd.DataFrame, top_n: int = 30) -> list[tuple[str, int]]:
    """标题分词词频（jieba 可用时用 jieba，否则用正则切分兜底）。"""
    text = " ".join(df["title"].fillna(""))
    try:
        import jieba

        words = [w for w in jieba.cut(text) if len(w) >= 2]
    except ImportError:
        words = re.findall(r"[\u4e00-\u9fa5]{2,4}", text)
    stopwords = {"健身", "训练", "视频", "教程", "分钟", "每天", "如何", "这个", "一个"}
    counter = Counter(w for w in words if w not in stopwords)
    return counter.most_common(top_n)


def summary(df: pd.DataFrame) -> dict:
    return {
        "total_videos": int(len(df)),
        "total_play": int(df["play"].sum()),
        "avg_play": int(df["play"].mean()) if len(df) else 0,
        "top_author": df["author"].value_counts().idxmax() if len(df) else "",
        "median_play": int(df["play"].median()) if len(df) else 0,
    }


def engagement_stats(df: pd.DataFrame) -> pd.DataFrame:
    """互动率 = (点赞+收藏+弹幕)/播放，按部位聚合。"""
    df = add_body_part(df)
    df["engagement"] = (df["like"] + df["favorites"] + df["danmaku"]) / df["play"].replace(0, pd.NA)
    return (df.groupby("body_part")["engagement"].median().sort_values(ascending=False)
            .rename("median_engagement").reset_index())


def publish_year_stats(df: pd.DataFrame) -> pd.DataFrame:
    """按发布年份统计（剔除明显异常的时间戳）。"""
    ts = pd.to_numeric(df["pubdate"], errors="coerce")
    years = pd.to_datetime(ts, unit="s", errors="coerce").dt.year
    years = years[(years >= 2009) & (years <= 2026)]
    return years.value_counts().sort_index().rename_axis("year").reset_index(name="videos")

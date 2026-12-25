"""Python 绘图（matplotlib 离线图）；交互图表见 src/dashboard_charts.py。"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "SimHei", "Microsoft YaHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def body_part_chart(stats: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(stats["body_part"], stats["total_play"] / 10000, color="#fb7299")
    ax.set_xlabel("训练部位")
    ax.set_ylabel("总播放量（万）")
    ax.set_title("B 站健身视频各部位热度")
    for x, y in zip(stats["body_part"], stats["total_play"] / 10000):
        ax.text(x, y, f"{y:.0f}万", ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    return fig


def play_distribution_chart(df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(df["play"] / 10000, bins=20, color="#00a1d6", edgecolor="white")
    ax.set_xlabel("播放量（万）")
    ax.set_ylabel("视频数量")
    ax.set_title("健身视频播放量分布")
    fig.tight_layout()
    return fig


def keyword_chart(keywords):
    words = [w for w, _ in keywords[:15]][::-1]
    counts = [c for _, c in keywords[:15]][::-1]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(words, counts, color="#23ade5")
    ax.set_xlabel("出现次数"); ax.set_title("标题高频词 Top 15")
    fig.tight_layout(); return fig


def top_videos_chart(df: pd.DataFrame, n: int = 10):
    top = df.nlargest(n, "play").iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(top["author"], top["play"] / 10000, color="#fb7299")
    ax.set_xlabel("播放量（万）"); ax.set_title("播放量 Top 10（按UP主）")
    fig.tight_layout(); return fig

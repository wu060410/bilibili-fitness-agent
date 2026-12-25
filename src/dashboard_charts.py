"""仪表盘 Plotly 图表构建函数（纯函数，便于单测 figure data）。

播放量分布特别注意：不能先用 px.histogram 线性分箱再把 x 轴切成 log，
那样首个 bin 从 0 开始、宽度按线性尺度计算，对数轴下柱子会被吞掉/裁掉，
整图看起来是空的（2026-12-25 实测 bug）。这里改为手动分箱后用 Bar 绘制：
- 对数模式：按数量级等距的区间分箱（0 也计入最低区间，计数总和 = 条数）；
- 线性模式：等宽分箱，计数总和 = 条数。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src import analysis

COLORS = ["#ff6b35", "#ff4d7d", "#00b8a9", "#ffb703", "#7c5cff",
          "#00a8e8", "#8ac926", "#ff8fab"]
BODY_PART_COLORS = {
    "腿": "#ff6b35", "胸": "#ff4d7d", "综合": "#7c5cff", "有氧": "#00b8a9",
    "全身": "#ffb703", "背": "#00a8e8", "手臂": "#8ac926", "腹肌": "#ff8fab",
    "肩": "#f15bb5",
}


def style_fig(fig, height: int = 380):
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=10, r=10, t=52, b=10),
        paper_bgcolor="rgba(255,255,255,.92)",
        plot_bgcolor="rgba(255,255,255,0)",
        font=dict(color="#37474f", size=13),
        title_font=dict(color="#263238", size=16),
        xaxis=dict(gridcolor="#f1e4da", zerolinecolor="#e0cfc2"),
        yaxis=dict(gridcolor="#f1e4da", zerolinecolor="#e0cfc2"),
        legend_title_text="",
    )
    return fig


def _fmt_play_edge(value: float) -> str:
    if value >= 10000:
        wan = value / 10000
        return f"{wan:,.0f}万" if wan == int(wan) else f"{wan:,.1f}万"
    return f"{value:,.0f}"


# 对数分箱边界（原始播放量）：约半个数量级一个区间，覆盖 0 到头部视频
LOG_BIN_EDGES = [0, 100, 300, 1000, 3000, 10000, 30000, 100000,
                 300000, 1000000, 3000000, 10000000, np.inf]


def play_distribution_bins(df: pd.DataFrame, log_scale: bool = True):
    """返回 (区间标签列表, 每区间计数)。计数总和恒等于 len(df)（含 0 播放）。"""
    play = pd.to_numeric(df["play"], errors="coerce").fillna(0).clip(lower=0)
    if log_scale:
        edges = LOG_BIN_EDGES
        counts, _ = np.histogram(play, bins=edges)
        labels = []
        for lo, hi in zip(edges[:-1], edges[1:]):
            if np.isinf(hi):
                labels.append(f"{_fmt_play_edge(lo)}+")
            elif lo == 0:
                labels.append(f"0–{_fmt_play_edge(hi)}")
            else:
                labels.append(f"{_fmt_play_edge(lo)}–{_fmt_play_edge(hi)}")
        return labels, counts.astype(int)
    # 线性模式：等宽 24 箱（全为同一值时退化为 1 箱，避免空图）
    values_wan = (play / 10000).to_numpy(dtype=float)
    hi = float(values_wan.max()) if len(values_wan) else 0.0
    if hi <= 0:
        return ["0 万"], np.array([len(values_wan)], dtype=int)
    counts, edges = np.histogram(values_wan, bins=24, range=(0, hi))
    labels = [f"{lo:,.0f}–{hi_e:,.0f}万" for lo, hi_e in zip(edges[:-1], edges[1:])]
    return labels, counts.astype(int)


def play_distribution_fig(df: pd.DataFrame, log_scale: bool = True):
    labels, counts = play_distribution_bins(df, log_scale=log_scale)
    mode = "对数分箱" if log_scale else "线性分箱"
    fig = go.Figure(
        go.Bar(
            x=labels, y=counts,
            marker_color="#00b8a9", marker_line_width=0,
            hovertemplate="播放量区间：%{x}<br>视频数：%{y}<extra></extra>",
        )
    )
    fig.update_layout(
        title=f"播放量分布（头部效应明显 · {mode}）",
        xaxis_title="播放量区间",
        yaxis_title="视频数",
        bargap=0.08,
    )
    # 区间标签较长，倾斜显示避免重叠
    fig.update_xaxes(tickangle=-30)
    return style_fig(fig)


def body_part_heat_fig(df: pd.DataFrame):
    stats = analysis.body_part_stats(df)
    fig = px.bar(
        stats, x="body_part", y=stats["total_play"] / 10000,
        color="body_part", color_discrete_map=BODY_PART_COLORS,
        labels={"body_part": "训练部位", "y": "总播放量（万）"},
        title="各部位热度（总播放量）",
        custom_data=["videos", "avg_play"],
    )
    fig.update_traces(
        marker_line_width=0,
        hovertemplate="部位：%{x}<br>总播放：%{y:,.1f} 万<br>"
                      "视频数：%{customdata[0]}<br>平均播放：%{customdata[1]:,.0f}<extra></extra>",
    )
    fig.update_layout(showlegend=False)
    return style_fig(fig)


def year_trend_fig(df: pd.DataFrame):
    year_stats = analysis.publish_year_stats(df)
    fig = px.bar(
        year_stats, x="year", y="videos",
        color_discrete_sequence=["#ffb703"],
        labels={"year": "发布年份", "videos": "视频数"},
        title="发布年份趋势（样本内）",
    )
    fig.update_traces(hovertemplate="%{x} 年<br>视频数：%{y}<extra></extra>")
    fig.update_xaxes(dtick=1)
    return style_fig(fig, 320)


def engagement_fig(df: pd.DataFrame):
    eng = analysis.engagement_stats(df)
    fig = px.bar(
        eng, x="body_part", y=eng["median_engagement"] * 100,
        color="body_part", color_discrete_map=BODY_PART_COLORS,
        labels={"body_part": "训练部位", "y": "互动率中位数（%）"},
        title="各部位互动率中位数 (点赞+收藏+弹幕)/播放",
    )
    fig.update_traces(hovertemplate="部位：%{x}<br>互动率中位数：%{y:.2f}%<extra></extra>")
    fig.update_layout(showlegend=False)
    return style_fig(fig)


def scatter_fig(df: pd.DataFrame, log_scale: bool = True):
    """点赞-播放散点。对数模式下 play/like 为 0 的点无法落在对数轴上，剔除并在标题注明条数。"""
    if log_scale:
        plot_df = df[(df["play"] > 0) & (df["like"] > 0)]
    else:
        plot_df = df
    fig = px.scatter(
        plot_df, x=plot_df["play"] / 10000, y=plot_df["like"] / 10000,
        color="body_part", color_discrete_map=BODY_PART_COLORS,
        labels={"x": "播放量（万）", "y": "点赞量（万）", "body_part": "部位"},
        title=f"点赞量 vs 播放量（{len(plot_df)} 条）",
        custom_data=["title", "author"],
    )
    if log_scale:
        fig.update_xaxes(type="log")
        fig.update_yaxes(type="log")
    fig.update_traces(
        marker=dict(size=8, opacity=0.85),
        hovertemplate="%{customdata[0]}<br>UP 主：%{customdata[1]}<br>"
                      "播放：%{x:,.2f} 万<br>点赞：%{y:,.2f} 万<extra></extra>",
    )
    return style_fig(fig)


def top_videos_fig(df: pd.DataFrame, top_n: int = 10):
    top = df.sort_values("play", ascending=False).head(top_n).iloc[::-1]
    fig = px.bar(
        top, x=top["play"] / 10000, y="author", orientation="h",
        color_discrete_sequence=["#ff4d7d"],
        labels={"x": "播放量（万）", "author": "UP 主"},
        title=f"播放量 Top {top_n}（按 UP 主标注）",
        custom_data=["title"],
    )
    fig.update_traces(
        hovertemplate="%{customdata[0]}<br>UP 主：%{y}<br>播放：%{x:,.1f} 万<extra></extra>"
    )
    return style_fig(fig, max(340, top_n * 34))


def keyword_fig(keywords: list[tuple[str, int]]):
    kw_df = pd.DataFrame(keywords, columns=["关键词", "出现次数"]).iloc[::-1]
    fig = px.bar(
        kw_df, x="出现次数", y="关键词", orientation="h",
        color_discrete_sequence=["#7c5cff"],
        title="标题高频词 Top 20（已去停用词）",
    )
    fig.update_traces(hovertemplate="%{y}<br>出现 %{x} 次<extra></extra>")
    return style_fig(fig, 520)

"""仪表盘图表回归测试：python tests/test_dashboard_charts.py 或 pytest。

重点回归 2026-12-25 bug：播放分布对数模式空图。
断言分布柱子计数总和 = 筛选条数（含 0 播放），其余图表 figure data 非空。
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src import analysis, dashboard_charts, storage


def load_df():
    df = analysis.add_body_part(storage.load_videos())
    for col in ["play", "like", "danmaku", "favorites"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    return df


def trace_points(fig):
    total = 0
    for trace in fig.data:
        x = getattr(trace, "x", None)
        total += len(x) if x is not None else 0
    return total


def test_play_distribution_counts():
    df = load_df()
    for log_scale in (True, False):
        labels, counts = dashboard_charts.play_distribution_bins(df, log_scale=log_scale)
        assert int(counts.sum()) == len(df) == 110, (log_scale, counts)
        assert (counts > 0).sum() >= 5, (log_scale, list(zip(labels, counts)))
        fig = dashboard_charts.play_distribution_fig(df, log_scale=log_scale)
        assert int(sum(fig.data[0].y)) == 110
    # 筛腿 34 条
    leg = df[df["body_part"] == "腿"]
    assert len(leg) == 34
    for log_scale in (True, False):
        _, counts = dashboard_charts.play_distribution_bins(leg, log_scale=log_scale)
        assert int(counts.sum()) == 34
    # 空结果不崩、计数为 0
    _, counts = dashboard_charts.play_distribution_bins(df.iloc[0:0], log_scale=True)
    assert int(counts.sum()) == 0


def test_all_charts_nonempty():
    df = load_df()
    figs = {
        "body_part_heat": dashboard_charts.body_part_heat_fig(df),
        "year_trend": dashboard_charts.year_trend_fig(df),
        "engagement": dashboard_charts.engagement_fig(df),
        "top10": dashboard_charts.top_videos_fig(df, 10),
        "keywords": dashboard_charts.keyword_fig(analysis.title_keywords(df, 20)),
    }
    for name, fig in figs.items():
        assert len(fig.data) >= 1 and trace_points(fig) >= 1, name
    # 部位热度数值核对：有氧总播放最高
    heat = figs["body_part_heat"]
    assert max(heat.data[0].y) > 5000  # 万
    # Top1 播放 3247.5 万
    assert abs(max(figs["top10"].data[0].x) - 3247.5126) < 0.01


def test_scatter_log_points():
    df = load_df()
    fig_log = dashboard_charts.scatter_fig(df, log_scale=True)
    points_log = trace_points(fig_log)
    expected = int(((df["play"] > 0) & (df["like"] > 0)).sum())
    assert points_log == expected == 108  # 2 条 0 播放被对数轴剔除
    assert fig_log.layout.xaxis.type == "log"
    assert fig_log.layout.yaxis.type == "log"
    fig_lin = dashboard_charts.scatter_fig(df, log_scale=False)
    assert trace_points(fig_lin) == 110


def test_agent_without_key():
    os.environ.pop("DEEPSEEK_API_KEY", None)
    from src.agent import chat
    assert "DEEPSEEK_API_KEY" in chat("哪个部位最火？")


if __name__ == "__main__":
    test_play_distribution_counts()
    test_all_charts_nonempty()
    test_scatter_log_points()
    test_agent_without_key()
    df = load_df()
    labels, counts = dashboard_charts.play_distribution_bins(df, log_scale=True)
    print("对数分箱:", list(zip(labels, counts.tolist())), "总和", int(counts.sum()))
    print("仪表盘图表测试全部通过 ✅")

"""分析层单元测试：python -m pytest tests/ 或直接 python tests/test_analysis.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import analysis, storage


def test_classify():
    assert analysis.classify_body_part("深蹲练腿教程") == "腿"
    assert analysis.classify_body_part("30天腹肌马甲线") == "腹肌"
    assert analysis.classify_body_part("随便聊聊") == "综合"


def test_stats_on_sample():
    df = storage.load_videos()
    stats = analysis.body_part_stats(df)
    assert stats["videos"].sum() == len(df)
    assert analysis.summary(df)["total_videos"] == len(df)


def test_agent_tools_without_key():
    import os
    os.environ.pop("DEEPSEEK_API_KEY", None)
    from src.agent import chat, _run_tool
    assert "DEEPSEEK_API_KEY" in chat("哪个部位最火？")
    assert "total_videos" in _run_tool("data_summary", {})
    assert "error" in _run_tool("no_such_tool", {})


def test_top_videos_tool_body_part_consistent():
    """回归：top_videos 工具必须带 body_part 且与分组统计同口径。

    2026-12-25 真实联调发现 Agent 按标题把播放前三都说成有氧、
    合计 7156 万，超过有氧总播放 5545.5 万——Top3 统计分类实为「腿」
    （标题含「无深蹲」先命中腿类关键词）。工具返回 body_part 后，
    按 body_part 分组的排行播放合计不得超过该部位总播放。
    """
    import json
    from collections import defaultdict

    from src.agent import _run_tool

    records = json.loads(_run_tool("top_videos", {"n": 10}))
    assert records and all("body_part" in r and r["body_part"] for r in records)

    df = storage.load_videos()
    stats = analysis.body_part_stats(df).set_index("body_part")
    # Top1 分类与统计一致：与 add_body_part 后播放最高一条相同，
    # 且其播放不超过所属部位总播放
    expected_top1 = analysis.add_body_part(df).sort_values("play", ascending=False).iloc[0]
    assert records[0]["body_part"] == expected_top1["body_part"]
    assert records[0]["play"] == int(expected_top1["play"])
    assert records[0]["play"] <= stats.loc[records[0]["body_part"], "total_play"]
    # 排行内按 body_part 合计不得超过分组总和（防“前三全是有氧”式口径冲突）
    sums = defaultdict(int)
    for r in records:
        sums[r["body_part"]] += r["play"]
    for part, total in sums.items():
        assert total <= stats.loc[part, "total_play"], part


if __name__ == "__main__":
    test_classify()
    test_stats_on_sample()
    test_agent_tools_without_key()
    test_top_videos_tool_body_part_consistent()
    print("全部测试通过 ✅")

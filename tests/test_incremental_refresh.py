"""爬虫实时增量更新测试：merge 去重/新增/刷新、Agent 工具合并统计、
侧边栏更新按钮与冷却。全部用临时目录 + mock，不爬真实 B 站、
不改正式 data/ 的 110 条数据。"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import refresh, storage  # noqa: E402


def _row(bvid, play=100, like=10, title="标题", author="UP"):
    return {
        "bvid": bvid, "title": title, "author": author, "play": play,
        "like": like, "danmaku": 1, "favorites": 2, "pubdate": 1700000000,
        "duration": "10:00", "description": "简介",
    }


class _TempData:
    """把 storage 路径切到临时目录，退出时恢复。"""

    def __enter__(self):
        self._tmp = tempfile.TemporaryDirectory()
        d = Path(self._tmp.name)
        self._saved = (storage.CSV_PATH, storage.DB_PATH, storage.LOG_PATH)
        storage.CSV_PATH = d / "videos.csv"
        storage.DB_PATH = d / "videos.db"
        storage.LOG_PATH = d / "crawl_log.json"
        return d

    def __exit__(self, *exc):
        storage.CSV_PATH, storage.DB_PATH, storage.LOG_PATH = self._saved
        self._tmp.cleanup()


def test_merge_add_update_dedupe_no_loss():
    with _TempData():
        storage.save_videos([_row("BV1", play=100), _row("BV2", play=200),
                             _row("BV3", play=300)])
        # BV2 刷新播放、BV4 新增、BV4 重复一条取最后、空 bvid 丢弃
        stats = storage.merge_videos(
            [_row("BV2", play=999, like=88), _row("BV4", play=400),
             _row("BV4", play=401), _row("", play=1)],
            source="test",
        )
        assert stats == {"crawled": 2, "added": 1, "updated": 1, "total": 4}, stats
        df = storage.load_videos().set_index("bvid")
        assert len(df) == 4  # 原有 BV1/BV3 不丢失
        assert df.loc["BV2", "play"] == 999 and df.loc["BV2", "like"] == 88
        assert df.loc["BV4", "play"] == 401
        assert df.loc["BV1", "play"] == 100
        # SQLite 与 CSV 一致
        with sqlite3.connect(storage.DB_PATH) as conn:
            rows = conn.execute("SELECT bvid, play FROM videos").fetchall()
        assert dict(rows) == {"BV1": 100, "BV2": 999, "BV3": 300, "BV4": 401}
        # crawl_log 更新
        log = json.loads((storage.CSV_PATH.parent / "crawl_log.json")
                         .read_text(encoding="utf-8"))
        assert log["last_update"] and log["total_rows"] == 4
        assert log["updates"][-1]["added"] == 1
        assert storage.last_update_time() == log["last_update"]


def test_merge_into_empty_and_save_still_overwrites():
    with _TempData():
        stats = storage.merge_videos([_row("BV1"), _row("BV2")])
        assert stats["added"] == 2 and stats["total"] == 2
        storage.save_videos([_row("BV9")])  # 全量重建仍整表覆盖
        assert list(storage.load_videos()["bvid"]) == ["BV9"]


def test_refresh_default_data_mock_and_partial_failure():
    with _TempData():
        storage.save_videos([_row("BV1", play=100)])
        calls = []

        def fake_crawl(keyword, pages):
            calls.append((keyword, pages))
            if keyword == "练腿":
                raise RuntimeError("HTTP 412 限流/风控，已停止爬取")
            return [_row("BV1", play=500), _row("BV2", play=600)]

        result = refresh.refresh_default_data(crawl_fn=fake_crawl)
        # 健身成功合并，练腿 412 立即停，练胸不再爬
        assert calls == [("健身", 2), ("练腿", 2)], calls
        assert result["crawled"] == 2 and result["added"] == 1
        assert result["updated"] == 1 and result["total"] == 2
        assert result["errors"] and "412" in result["errors"][0]
        assert storage.load_videos().set_index("bvid").loc["BV1", "play"] == 500


def test_agent_crawl_tool_returns_merge_stats():
    with _TempData():
        storage.save_videos([_row("BV1", play=100), _row("BV2", play=200)])
        import src.crawler as crawler
        from src import agent

        original = crawler.crawl
        crawler.crawl = lambda kw, pages: [_row("BV2", play=777), _row("BV3")]
        try:
            out = json.loads(agent._run_tool(
                "crawl_videos", {"keyword": "健身", "pages": 1}))
        finally:
            crawler.crawl = original
        assert out["crawled"] == 2 and out["added"] == 1
        assert out["updated"] == 1 and out["total"] == 3, out
        assert len(storage.load_videos()) == 3  # 不再整表覆盖丢数据
        # 失败时如实返回错误 + 现有条数，不抛异常
        def boom(kw, pages):
            raise RuntimeError("HTTP 429 限流/风控，已停止爬取")
        crawler.crawl = boom
        try:
            out = json.loads(agent._run_tool(
                "crawl_videos", {"keyword": "健身", "pages": 1}))
        finally:
            crawler.crawl = original
        assert "429" in out["error"] and out["total"] == 3
        assert len(storage.load_videos()) == 3
        # 提示词口径：样本内排行、无播放上限
        assert "样本内" in agent.SYSTEM_PROMPT
        assert "不存在播放量上限过滤" in agent.SYSTEM_PROMPT


def test_sidebar_refresh_button_and_cooldown():
    os.environ.pop("DEEPSEEK_API_KEY", None)
    os.environ.pop("AGENT_ACCESS_PASSWORD", None)
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    btn = at.button(key="refresh_data_button")
    assert btn.label == "🔄 实时更新数据" and not btn.disabled
    texts = "\n".join(str(getattr(e, "value", ""))
                      for e in list(at.caption) + list(at.markdown))
    assert "数据最后更新" in texts

    # 冷却期内按钮禁用并提示
    at2 = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at2.session_state["last_refresh_at"] = time.time()
    at2.run()
    assert not at2.exception, at2.exception
    assert at2.button(key="refresh_data_button").disabled
    texts2 = "\n".join(str(getattr(e, "value", "")) for e in at2.caption)
    assert "防高频爬取" in texts2


if __name__ == "__main__":
    test_merge_add_update_dedupe_no_loss()
    test_merge_into_empty_and_save_still_overwrites()
    test_refresh_default_data_mock_and_partial_failure()
    test_agent_crawl_tool_returns_merge_stats()
    test_sidebar_refresh_button_and_cooldown()
    print("增量更新测试全部通过 ✅")

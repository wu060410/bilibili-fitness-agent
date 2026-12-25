"""实时增量更新：按默认采样口径爬取并合并进现有数据。

默认关键词与原采样一致（健身/练腿/练胸各 2 页），保证更新前后口径可比。
任一关键词触发限流/风控（412/429）立即停止后续爬取、不重试不绕过，
已成功合并的部分保留，失败信息如实返回给上层提示。
"""
from __future__ import annotations

from src import storage

DEFAULT_KEYWORDS = ["健身", "练腿", "练胸"]
DEFAULT_PAGES = 2


def refresh_default_data(crawl_fn=None) -> dict:
    """爬取默认关键词并逐个增量合并，返回汇总统计。

    返回 {crawled, added, updated, total, errors, last_update}；
    全部关键词都失败且无任何合并时 errors 非空、total 为现有条数，
    上层应提示失败并继续展示旧数据。
    """
    if crawl_fn is None:
        from src.crawler import crawl as crawl_fn

    totals = {"crawled": 0, "added": 0, "updated": 0, "total": 0}
    errors: list[str] = []
    merged_any = False
    for keyword in DEFAULT_KEYWORDS:
        try:
            rows = crawl_fn(keyword, DEFAULT_PAGES)
        except Exception as exc:  # 限流/风控/网络失败：停，不重试绕过
            errors.append(f"关键词「{keyword}」爬取失败：{exc}")
            break
        stats = storage.merge_videos(rows, source=f"refresh:{keyword}")
        merged_any = True
        totals["crawled"] += stats["crawled"]
        totals["added"] += stats["added"]
        totals["updated"] += stats["updated"]
        totals["total"] = stats["total"]
    if not merged_any:
        totals["total"] = int(len(storage.load_videos()))
    totals["errors"] = errors
    totals["last_update"] = storage.last_update_time()
    return totals

"""数据存储：SQLite + CSV 双写，读取时优先真实数据、回退示例数据。

两种写入方式的区别：
- ``save_videos(rows)``：整表覆盖（全量重建），供 CLI 从零爬取时使用，
  会丢弃现有数据中不在 ``rows`` 里的视频。
- ``merge_videos(rows)``：按 bvid 增量合并（upsert），供实时更新使用，
  新视频新增、已有视频刷新播放/点赞等字段，原有其他视频全部保留。
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "videos.db"
CSV_PATH = DATA_DIR / "videos.csv"
SAMPLE_PATH = DATA_DIR / "sample_videos.csv"
LOG_PATH = DATA_DIR / "crawl_log.json"

COLUMNS = [
    "bvid", "title", "author", "play", "like",
    "danmaku", "favorites", "pubdate", "duration", "description",
]
_NUMERIC = ["play", "like", "danmaku", "favorites", "pubdate"]


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in COLUMNS:
        if col not in df.columns:
            df[col] = ""
    df = df[COLUMNS]
    for c in _NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype("int64")
    df["bvid"] = df["bvid"].astype(str).str.strip()
    df = df[df["bvid"].str.len() > 0]
    return df.drop_duplicates("bvid", keep="last").reset_index(drop=True)


def _write(df: pd.DataFrame) -> None:
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CSV_PATH, index=False, encoding="utf-8-sig")
    with sqlite3.connect(DB_PATH) as conn:
        df.to_sql("videos", conn, if_exists="replace", index=False)


def _log_path() -> Path:
    return CSV_PATH.parent / "crawl_log.json"


def _append_crawl_log(entry: dict) -> None:
    path = _log_path()
    log: dict = {}
    if path.exists():
        try:
            log = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            log = {}
    if not isinstance(log, dict):
        log = {}
    updates = log.get("updates")
    if not isinstance(updates, list):
        updates = []
    updates.append(entry)
    log["updates"] = updates
    log["last_update"] = entry["time"]
    log["total_rows"] = entry["total"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")


def save_videos(rows: list[dict]) -> None:
    """整表覆盖写入（全量重建）。实时增量更新请用 merge_videos。"""
    _write(_normalize(pd.DataFrame(rows, columns=COLUMNS)))


def merge_videos(rows: list[dict], source: str = "") -> dict:
    """按 bvid 把新爬取结果增量合并进现有数据，返回合并统计。

    新 bvid 新增、已有 bvid 用新字段覆盖（play/like/danmaku/favorites/
    title/author 等全部刷新），未被本次爬取覆盖的原有视频保留。
    CSV 与 SQLite 双写保持一致，并更新 crawl_log.json 的 last_update。
    """
    incoming = _normalize(pd.DataFrame(rows, columns=COLUMNS))
    if CSV_PATH.exists():
        existing = _normalize(pd.read_csv(CSV_PATH))
    else:
        existing = _normalize(pd.DataFrame(columns=COLUMNS))

    existing_ids = set(existing["bvid"])
    incoming_ids = set(incoming["bvid"])
    added = len(incoming_ids - existing_ids)
    updated = len(incoming_ids & existing_ids)

    kept = existing[~existing["bvid"].isin(incoming_ids)]
    merged = pd.concat([kept, incoming], ignore_index=True)
    order = {bvid: i for i, bvid in enumerate(existing["bvid"])}
    merged["_order"] = merged["bvid"].map(lambda b: order.get(b, len(order)))
    merged = (
        merged.sort_values("_order", kind="stable")
        .drop(columns="_order")
        .reset_index(drop=True)
    )
    _write(merged)

    stats = {
        "crawled": int(len(incoming)),
        "added": int(added),
        "updated": int(updated),
        "total": int(len(merged)),
    }
    _append_crawl_log(
        {
            "time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "source": source,
            **stats,
        }
    )
    return stats


def last_update_time() -> str | None:
    """数据最后更新时间：优先 crawl_log.json 的 last_update，其次 CSV mtime。"""
    path = _log_path()
    if path.exists():
        try:
            log = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(log, dict) and log.get("last_update"):
                return str(log["last_update"])
        except (ValueError, OSError):
            pass
    if CSV_PATH.exists():
        mtime = datetime.fromtimestamp(CSV_PATH.stat().st_mtime).astimezone()
        return mtime.isoformat(timespec="seconds")
    return None


def load_videos() -> pd.DataFrame:
    """优先读爬取的真实数据，没有则读示例数据，保证演示可运行。"""
    if CSV_PATH.exists():
        return pd.read_csv(CSV_PATH)
    return pd.read_csv(SAMPLE_PATH)

"""数据存储：SQLite + CSV 双写，读取时优先真实数据、回退示例数据。"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "videos.db"
CSV_PATH = DATA_DIR / "videos.csv"
SAMPLE_PATH = DATA_DIR / "sample_videos.csv"

COLUMNS = [
    "bvid", "title", "author", "play", "like",
    "danmaku", "favorites", "pubdate", "duration", "description",
]


def save_videos(rows: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows, columns=COLUMNS)
    for c in ["play", "like", "danmaku", "favorites", "pubdate"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype("int64")
    df = df[df["bvid"].astype(str).str.len() > 0].drop_duplicates("bvid")
    df.to_csv(CSV_PATH, index=False, encoding="utf-8-sig")
    with sqlite3.connect(DB_PATH) as conn:
        df.to_sql("videos", conn, if_exists="replace", index=False)


def load_videos() -> pd.DataFrame:
    """优先读爬取的真实数据，没有则读示例数据，保证演示可运行。"""
    if CSV_PATH.exists():
        return pd.read_csv(CSV_PATH)
    return pd.read_csv(SAMPLE_PATH)

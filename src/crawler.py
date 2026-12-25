"""B 站健身视频爬虫。

使用 B 站公开 Web 接口按关键词搜索视频，解析 JSON 后返回结构化数据。
礼貌爬取：固定请求间隔、失败重试、只抓公开数据。
接口可能随 B 站更新而变化；爬取失败时上层会回退到示例数据。
"""
from __future__ import annotations

import argparse
import re
import time
from dataclasses import asdict, dataclass

import requests

SEARCH_URL = "https://api.bilibili.com/x/web-interface/search/type"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Referer": "https://www.bilibili.com/",
}
REQUEST_INTERVAL = 1.5  # 秒，礼貌间隔，避免给服务器造成压力
MAX_PAGES = 10


class RateLimitError(RuntimeError):
    """触发限流/风控时立即停止，不重试、不绕过。"""


def _safe_int(v) -> int:
    try:
        return int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return 0


@dataclass
class Video:
    bvid: str
    title: str
    author: str
    play: int
    like: int
    danmaku: int
    favorites: int
    pubdate: str
    duration: str
    description: str = ""


def _clean_title(raw: str) -> str:
    """搜索结果标题带 <em> 高亮标签，去掉。"""
    return re.sub(r"<[^>]+>", "", raw or "").strip()


def fetch_page(keyword: str, page: int, session: requests.Session) -> list[Video]:
    params = {
        "search_type": "video",
        "keyword": keyword,
        "page": page,
        "order": "totalrank",
    }
    resp = session.get(SEARCH_URL, params=params, headers=HEADERS, timeout=15)
    if resp.status_code in (429, 412):
        raise RateLimitError(f"HTTP {resp.status_code} 限流/风控，已停止爬取")
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("code") in (-412, -352, -799):
        raise RateLimitError(f"B 站风控/限流 code={payload.get('code')}，已停止爬取")
    if payload.get("code") != 0:
        raise RuntimeError(f"B 站接口返回异常: code={payload.get('code')} {payload.get('message')}")
    results = (payload.get("data") or {}).get("result") or []
    videos = []
    for item in results:
        videos.append(
            Video(
                bvid=item.get("bvid", ""),
                title=_clean_title(item.get("title", "")),
                author=item.get("author", ""),
                play=_safe_int(item.get("play")),
                like=_safe_int(item.get("like")),
                danmaku=_safe_int(item.get("video_review")),
                favorites=_safe_int(item.get("favorites")),
                pubdate=str(item.get("pubdate") or ""),
                duration=item.get("duration", ""),
                description=item.get("description", "") or "",
            )
        )
    return videos


def crawl(keyword: str = "健身", pages: int = 3, interval: float = REQUEST_INTERVAL) -> list[dict]:
    """爬取指定关键词的视频，返回 dict 列表。失败时抛出异常，由上层处理回退。"""
    pages = max(1, min(int(pages), MAX_PAGES))
    interval = max(float(interval), REQUEST_INTERVAL)
    session = requests.Session()
    all_videos: list[Video] = []
    seen: set[str] = set()
    for page in range(1, pages + 1):
        videos = None
        for attempt in range(3):
            try:
                videos = fetch_page(keyword, page, session)
                break
            except RateLimitError:
                if all_videos:
                    return [asdict(v) for v in all_videos]  # 已有限流：保留已抓到的部分并停止
                raise  # 限流/风控：立即停，不重试
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))
        for v in videos:
            if v.bvid and v.bvid not in seen:
                seen.add(v.bvid)
                all_videos.append(v)
        time.sleep(interval)
    return [asdict(v) for v in all_videos]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="爬取 B 站健身视频")
    parser.add_argument("--keyword", default="健身")
    parser.add_argument("--pages", type=int, default=3)
    parser.add_argument(
        "--merge", action="store_true",
        help="增量合并进现有数据（默认整表覆盖、全量重建）",
    )
    args = parser.parse_args()

    rows = crawl(args.keyword, args.pages)
    if args.merge:
        from src.storage import merge_videos

        stats = merge_videos(rows, source=f"cli:{args.keyword}")
        print(f"增量合并完成：{stats}，已更新 data/videos.db 与 data/videos.csv")
    else:
        from src.storage import save_videos

        save_videos(rows)
        print(f"爬取完成，共 {len(rows)} 条，已整表存入 data/videos.db 与 data/videos.csv")

"""DeepSeek Agent：function calling 工具调用循环。

核心流程：用户提问 → 模型决定调用哪个工具 → 本地执行工具 →
结果回传模型 → 模型组织最终回答（可多轮调用）。
"""
from __future__ import annotations

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from src import analysis, storage

load_dotenv()

SYSTEM_PROMPT = (
    "你是一个 B 站健身视频数据分析助手。你可以调用工具爬取数据、做统计分析。"
    "回答必须基于工具返回的真实数据，不要编造数字；没有数据时先调用爬取工具。"
    "涉及视频的部位归属时，只能使用工具返回的 body_part 字段（统计分类口径），"
    "不得根据标题或常识自行推断某条视频属于哪个部位；标题看起来像某部位、"
    "但 body_part 不是该部位时，以 body_part 为准，必要时说明这是关键词单标签分类口径。"
    "引用任何数字都必须来自工具结果；给出合计、占比等推导说法前，先核对它与"
    "对应分组的总和是否一致（例如某部位若干视频的播放合计不得超过该部位总播放），"
    "对不上就不要这样表述，改为只陈述工具直接返回的数字。"
    "数据边界：数据集是按关键词（健身/练腿/练胸等）搜索采样得到的样本，"
    "不是 B 站全站数据；所有排行、统计都是样本内结果，回答时要说明这一点，"
    "不要把样本内第一说成全站第一。系统不存在播放量上限过滤，"
    "仪表盘侧边栏的播放量区间只是用户筛选条件，不限制数据本身；"
    "某条视频不在排行里通常是因为它不在样本内，不要归因于播放量上限、"
    "筛选口径过期之类不存在的机制。用户问全站最火、最新、现在等"
    "时效性问题时，先调用 crawl_videos 实时抓取相关关键词（结果会增量"
    "合并进样本、不会覆盖原有数据），再基于合并后的样本分析，"
    "并说明这仍是关键词采样样本、不能代表全站。爬取失败（412/429 "
    "限流风控）时如实告知用户并改用已有数据，不要重试或绕过。"
    "回答用中文，简洁有条理，可以给出你的观察和结论。"
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "crawl_videos",
            "description": "按关键词实时爬取 B 站健身视频并按 bvid 增量合并进现有样本（新视频新增、已有视频刷新数据、不覆盖原有其他视频），返回 crawled/added/updated/total 合并统计。用户问全站最火/最新等时效性问题时先调用本工具再分析，并说明结果是关键词采样样本内排行、非全站排行；不存在播放量上限过滤",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string", "description": "搜索关键词，如 健身、练腿、腹肌"},
                    "pages": {"type": "integer", "description": "爬取页数，默认 3"},
                },
                "required": ["keyword"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "body_part_stats",
            "description": "统计各训练部位（胸/背/腿/手臂/肩/腹肌/有氧）的视频数与播放量",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "top_videos",
            "description": "获取播放量最高的健身视频排行，每条含 body_part 统计分类（部位归属以此为准，不要按标题推断）",
            "parameters": {
                "type": "object",
                "properties": {"n": {"type": "integer", "description": "返回条数，默认 10"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "title_keywords",
            "description": "统计健身视频标题高频关键词",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "data_summary",
            "description": "获取当前数据集总览（视频总数、总播放量、平均播放量、最活跃 UP 主）",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def _run_tool(name: str, args: dict) -> str:
    if name == "crawl_videos":
        from src.crawler import crawl

        try:
            keyword = str(args.get("keyword", "健身"))[:30]
            rows = crawl(keyword, max(1, min(int(args.get("pages", 3)), 10)))
            stats = storage.merge_videos(rows, source=f"agent:{keyword}")
            return json.dumps(
                {
                    **stats,
                    "note": "已增量合并进关键词采样样本；后续排行/统计为样本内结果，非全站排行",
                },
                ensure_ascii=False,
            )
        except Exception as exc:  # 限流/风控/网络失败：如实告知，不重试绕过，改用已有数据
            return json.dumps(
                {
                    "error": f"爬取失败：{exc}。不要重试或绕过，请如实告知用户并使用已有样本数据分析",
                    "total": int(len(storage.load_videos())),
                },
                ensure_ascii=False,
            )
    df = storage.load_videos()
    if name == "body_part_stats":
        return analysis.body_part_stats(df).to_json(orient="records", force_ascii=False)
    if name == "top_videos":
        # 先 add_body_part 再排行，确保每条返回带统计分类 body_part，
        # 与 body_part_stats 同一口径，模型无需（也不得）按标题猜部位。
        top = analysis.top_videos(
            analysis.add_body_part(df), max(1, min(int(args.get("n", 10)), 50))
        )
        return top.to_json(orient="records", force_ascii=False)
    if name == "title_keywords":
        return json.dumps(analysis.title_keywords(df), ensure_ascii=False)
    if name == "data_summary":
        return json.dumps(analysis.summary(df), ensure_ascii=False)
    return json.dumps({"error": f"未知工具 {name}"}, ensure_ascii=False)


def chat(user_message: str, history: list[dict] | None = None) -> str:
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        return "还没有配置 DEEPSEEK_API_KEY，请复制 .env.example 为 .env 并填入你的 Key。"
    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += history or []
    messages.append({"role": "user", "content": user_message})

    for _ in range(6):  # 最多 6 轮工具调用，防止死循环
        try:
            resp = client.chat.completions.create(model=model, messages=messages, tools=TOOLS)
        except Exception as exc:
            return f"调用 DeepSeek API 失败：{type(exc).__name__}: {exc}。请检查 Key、模型名与网络。"
        msg = resp.choices[0].message
        if not msg.tool_calls:
            return msg.content or ""
        messages.append(msg)
        for call in msg.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = _run_tool(call.function.name, args)
            messages.append(
                {"role": "tool", "tool_call_id": call.id, "content": result}
            )
    return "工具调用轮次过多，请换个问法试试。"

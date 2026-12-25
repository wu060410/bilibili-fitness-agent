"""Streamlit 仪表盘：B 站健身视频数据分析 + DeepSeek Agent 对话。

运行：streamlit run app.py
侧边栏筛选（部位 / UP 主 / 发布年份 / 播放量区间）与全部 KPI、图表、数据表联动。
"""
from __future__ import annotations

import hmac
import os
import time

import pandas as pd
import streamlit as st

from src import analysis, dashboard_charts, refresh, storage
from src.agent import chat


# ---------- Secrets 桥接（Streamlit Cloud） ----------
def _get_secret(name: str):
    """读取 st.secrets，本地无 secrets.toml 时返回 None，不报错。"""
    try:
        value = st.secrets.get(name)
    except Exception:
        return None
    return value if value else None


# 云端 Key 放 Streamlit Secrets，桥接到环境变量供 src/agent.py 读取；绝不打印/显示
if not os.getenv("DEEPSEEK_API_KEY"):
    _secret_key = _get_secret("DEEPSEEK_API_KEY")
    if _secret_key:
        os.environ["DEEPSEEK_API_KEY"] = str(_secret_key)
if not os.getenv("DEEPSEEK_MODEL"):
    _secret_model = _get_secret("DEEPSEEK_MODEL")
    if _secret_model:
        os.environ["DEEPSEEK_MODEL"] = str(_secret_model)

# Agent 访问密码：优先 Secrets，其次环境变量；未配置则本地模式直接可用
AGENT_ACCESS_PASSWORD = _get_secret("AGENT_ACCESS_PASSWORD") or os.getenv(
    "AGENT_ACCESS_PASSWORD"
)
AGENT_QUESTION_LIMIT = 10
REFRESH_COOLDOWN_SECONDS = 300  # 实时更新冷却：每会话 5 分钟最多一次，防公开访问高频刷爬虫

st.set_page_config(
    page_title="B 站健身视频分析仪表盘",
    page_icon="💪",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- 活泼健身风主题（浅色活力风） ----------
# 选浅色而非深色：暖白底在答辩投影上更清楚，活力橙/珊瑚粉/青绿
# 像健身房海报一样提气，又不至于花哨到显得幼稚。
st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(160deg, #fff7ed 0%, #fff1f2 45%, #ecfdf5 100%);
        color: #263238;
    }
    .block-container { padding-top: 1.2rem; }
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #ffffff 0%, #fff7ed 100%);
        border-right: 3px solid #ffd9c2;
    }
    section[data-testid="stSidebar"] h2 { color: #e65100; }
    h1, h2, h3 { color: #263238; letter-spacing: .02em; }

    /* 标题横幅 */
    .hero-banner {
        background: linear-gradient(100deg, #ff6b35 0%, #ff4d7d 55%, #00b8a9 130%);
        border-radius: 20px; padding: 22px 26px; margin-bottom: 14px;
        box-shadow: 0 10px 24px rgba(255, 107, 53, .28); color: #ffffff;
    }
    .hero-banner .hero-title {
        font-size: 2rem; font-weight: 800; line-height: 1.25; margin: 0;
    }
    .hero-banner .hero-sub { font-size: 1rem; opacity: .95; margin: 6px 0 0; }
    .hero-banner .hero-chips { margin-top: 12px; display: flex; flex-wrap: wrap; gap: 8px; }
    .hero-banner .chip {
        background: rgba(255,255,255,.22); border: 1px solid rgba(255,255,255,.55);
        border-radius: 999px; padding: 3px 12px; font-size: .85rem; font-weight: 600;
    }

    /* KPI 卡片：白卡 + 顶部活力色条 + hover 上浮 */
    div[data-testid="stMetric"] {
        background: #ffffff; border: 1px solid #ffe3d3; border-top: 5px solid #ff6b35;
        border-radius: 16px; padding: 14px 16px 10px;
        box-shadow: 0 4px 14px rgba(38, 50, 56, .08);
        transition: transform .18s ease, box-shadow .18s ease;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-4px);
        box-shadow: 0 10px 22px rgba(255, 107, 53, .22);
    }
    div[data-testid="column"]:nth-child(2) div[data-testid="stMetric"] { border-top-color: #ff4d7d; }
    div[data-testid="column"]:nth-child(3) div[data-testid="stMetric"] { border-top-color: #ffb703; }
    div[data-testid="column"]:nth-child(4) div[data-testid="stMetric"] { border-top-color: #00b8a9; }
    div[data-testid="column"]:nth-child(5) div[data-testid="stMetric"] { border-top-color: #7c5cff; }
    div[data-testid="stMetricLabel"] { color: #607d8b; font-weight: 700; }
    div[data-testid="stMetricValue"] {
        color: #263238; font-size: 1.6rem; font-weight: 800;
    }
    div[data-testid="stMetricDelta"] { color: #00897b; font-weight: 700; }

    /* 标签页：胶囊按钮 + 选中态渐变 */
    button[data-baseweb="tab"] {
        font-size: 1rem; font-weight: 700; border-radius: 999px;
        padding: 6px 16px; margin-right: 6px; color: #546e7a;
        background: rgba(255,255,255,.75); border: 1px solid #ffe3d3;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(90deg, #ff6b35, #ff4d7d);
        color: #ffffff; border-color: transparent;
        box-shadow: 0 6px 16px rgba(255, 77, 125, .35);
    }
    div[data-baseweb="tab-highlight"] { background: transparent; }

    /* 按钮（重置 / Agent 预设问题） */
    .stButton > button {
        background: #ffffff; color: #e65100; border: 2px solid #ffb38a;
        border-radius: 999px; font-weight: 700;
        white-space: normal; height: auto; min-height: 2.4rem;
        transition: all .15s ease;
    }
    .stButton > button:hover {
        background: linear-gradient(90deg, #ff6b35, #ff4d7d);
        color: #ffffff; border-color: transparent;
        transform: translateY(-2px);
        box-shadow: 0 8px 18px rgba(255, 107, 53, .3);
    }

    /* 侧边栏分组小标题 */
    .filter-group {
        font-weight: 800; color: #e65100; margin: 14px 0 2px;
        border-left: 4px solid #ff6b35; padding-left: 8px;
    }
    div[data-testid="stDataFrame"] {
        border-radius: 14px; overflow: hidden;
        box-shadow: 0 4px 14px rgba(38, 50, 56, .08);
    }
    @media (max-width: 640px) {
        div[data-testid="stMetricValue"] { font-size: 1.15rem; }
        .hero-banner .hero-title { font-size: 1.45rem; }
        .block-container { padding-left: .8rem; padding-right: .8rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

def fmt_wan(value: float) -> str:
    if value >= 10000:
        return f"{value / 10000:,.2f} 亿"
    if value >= 1:
        return f"{value:,.1f} 万"
    return f"{value * 10000:,.0f}"


@st.cache_data(show_spinner=False)
def load_data() -> pd.DataFrame:
    df = analysis.add_body_part(storage.load_videos())
    for col in ["play", "like", "danmaku", "favorites"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    ts = pd.to_numeric(df["pubdate"], errors="coerce")
    df["publish_date"] = pd.to_datetime(ts, unit="s", errors="coerce")
    df["year"] = df["publish_date"].dt.year
    df.loc[(df["year"] < 2009) | (df["year"] > 2026), "year"] = pd.NA
    df["url"] = "https://www.bilibili.com/video/" + df["bvid"].astype(str)
    return df


df_all = load_data()

_hero_total_play = float(df_all["play"].sum()) if len(df_all) else 0
_hero_median_play = float(df_all["play"].median()) if len(df_all) else 0
st.markdown(
    f"""
    <div class="hero-banner">
      <p class="hero-title">🏋️ B 站健身视频分析仪表盘</p>
      <p class="hero-sub">{len(df_all)} 条真实健身视频 · 总播放 {fmt_wan(_hero_total_play / 10000)} · 中位播放 {_hero_median_play:,.0f}——
      头部视频很猛，典型视频要看中位数。</p>
      <div class="hero-chips">
        <span class="chip">🕷️ 爬虫采集</span>
        <span class="chip">📊 交互筛选</span>
        <span class="chip">🤖 DeepSeek Agent</span>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------- 侧边栏筛选 ----------
with st.sidebar:
    st.markdown('<div class="filter-group">🔄 数据更新</div>', unsafe_allow_html=True)
    _last_update = getattr(storage, "last_update_time", lambda: None)()
    if _last_update:
        st.caption(f"数据最后更新：{_last_update[:16].replace('T', ' ')}")
    _refresh_result = st.session_state.pop("refresh_result", None)
    if _refresh_result:
        if _refresh_result.get("errors") and not _refresh_result.get("crawled"):
            st.error(
                "实时更新失败，已保留原有数据继续展示。"
                + "；".join(_refresh_result["errors"])
            )
        else:
            st.success(
                f"更新完成：爬取 {_refresh_result['crawled']} 条，"
                f"新增 {_refresh_result['added']} 条、刷新 {_refresh_result['updated']} 条，"
                f"样本共 {_refresh_result['total']} 条。"
            )
            if _refresh_result.get("errors"):
                st.warning("部分关键词未更新：" + "；".join(_refresh_result["errors"]))
    _last_refresh_at = float(st.session_state.get("last_refresh_at", 0) or 0)
    _cooldown_left = int(REFRESH_COOLDOWN_SECONDS - (time.time() - _last_refresh_at))
    if st.button(
        "🔄 实时更新数据",
        key="refresh_data_button",
        width="stretch",
        disabled=_cooldown_left > 0,
        help="按健身/练腿/练胸各 2 页重新爬取并增量合并（每会话 5 分钟最多一次）",
    ):
        st.session_state.last_refresh_at = time.time()
        with st.spinner("正在爬取 B 站最新健身视频并合并……"):
            try:
                _result = refresh.refresh_default_data()
            except Exception as exc:  # 兜底：失败保留旧数据
                _result = {"crawled": 0, "added": 0, "updated": 0,
                           "total": len(df_all), "errors": [str(exc)]}
        st.session_state.refresh_result = _result
        if _result.get("crawled"):
            st.cache_data.clear()
        st.rerun()
    if _cooldown_left > 0:
        st.caption(f"刚更新过，{_cooldown_left // 60 + 1} 分钟内可再次更新（防高频爬取）。")

    st.header("🔎 筛选训练")
    st.markdown('<div class="filter-group">🦵 练哪里</div>', unsafe_allow_html=True)
    parts = sorted(df_all["body_part"].dropna().unique().tolist())
    selected_parts = st.multiselect("训练部位", parts, default=parts, key="f_parts")

    st.markdown('<div class="filter-group">🎬 跟谁练</div>', unsafe_allow_html=True)
    authors = sorted(df_all["author"].dropna().unique().tolist())
    selected_authors = st.multiselect(
        "UP 主（不选 = 全部）", authors, default=[], key="f_authors"
    )

    st.markdown('<div class="filter-group">📅 什么时候</div>', unsafe_allow_html=True)
    years = sorted(int(y) for y in df_all["year"].dropna().unique())
    if years:
        year_range = st.slider(
            "发布年份", min(years), max(years), (min(years), max(years)), key="f_years"
        )
    else:
        year_range = None

    st.markdown('<div class="filter-group">🔥 多火</div>', unsafe_allow_html=True)
    max_play_wan = float(df_all["play"].max() / 10000)
    c_min, c_max = st.columns(2)
    play_min_wan = c_min.number_input(
        "播放量下限（万）", min_value=0.0, max_value=max_play_wan,
        value=0.0, step=1.0, key="f_play_min",
    )
    play_max_wan = c_max.number_input(
        "播放量上限（万）", min_value=0.0, max_value=max_play_wan,
        value=max_play_wan, step=10.0, key="f_play_max",
    )

    if st.button("↺ 重置筛选，重新开练", width="stretch"):
        for key in ["f_parts", "f_authors", "f_years", "f_play_min", "f_play_max"]:
            st.session_state.pop(key, None)
        st.rerun()


df = df_all[df_all["body_part"].isin(selected_parts)]
if selected_authors:
    df = df[df["author"].isin(selected_authors)]
if year_range is not None:
    df = df[df["year"].between(year_range[0], year_range[1])]
df = df[df["play"].between(play_min_wan * 10000, play_max_wan * 10000)]

st.caption(f"当前筛选后 **{len(df)}** 条视频（全量 {len(df_all)} 条），以下 KPI、图表与数据表均随筛选联动。")

# ---------- KPI ----------
info = analysis.summary(df) if len(df) else {
    "total_videos": 0, "total_play": 0, "avg_play": 0,
    "median_play": 0, "top_author": "—",
}
top_author_count = int(df["author"].value_counts().iloc[0]) if len(df) else 0
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("🎬 视频数", f"{info['total_videos']:,}")
k2.metric("🔥 总播放量", fmt_wan(info["total_play"] / 10000))
k3.metric("📈 平均播放量", fmt_wan(info["avg_play"] / 10000))
k4.metric("🎯 中位播放量", f"{info['median_play']:,}")
k5.metric("⭐ 最活跃 UP 主", info["top_author"] or "—",
          delta=f"{top_author_count} 条" if top_author_count else None,
          delta_color="off")

if df.empty:
    st.warning("当前筛选条件下没有视频，试试放宽部位、年份或播放量区间，或点侧边栏「重置筛选」。")

tab_overview, tab_part, tab_top, tab_kw, tab_data, tab_agent = st.tabs(
    ["📊 总览", "🏋️ 部位分析", "🏆 Top 视频", "🔑 标题词频", "🗂️ 数据表", "🤖 Agent"]
)

# ---------- 总览 ----------
with tab_overview:
    if not df.empty:
        left, right = st.columns(2)
        with left:
            st.plotly_chart(dashboard_charts.body_part_heat_fig(df), width="stretch")
        with right:
            log_scale = st.toggle("播放分布用对数分箱", value=True, key="log_dist")
            st.plotly_chart(
                dashboard_charts.play_distribution_fig(df, log_scale=log_scale),
                width="stretch",
            )
            st.caption("对数分箱按数量级划分区间（含 0 播放），柱高为该区间视频数；"
                       "关掉开关为线性等宽分箱，头部视频会把横轴拉得很长。")

        if not analysis.publish_year_stats(df).empty:
            st.plotly_chart(dashboard_charts.year_trend_fig(df), width="stretch")

        st.info(
            f"读数提示：平均播放 {info['avg_play']:,} 远高于中位播放 {info['median_play']:,}，"
            "说明少数头部视频拉高了均值，判断「典型视频」表现应优先看中位数。"
        )

# ---------- 部位分析 ----------
with tab_part:
    if not df.empty:
        stats = analysis.body_part_stats(df).rename(columns={
            "body_part": "训练部位", "videos": "视频数",
            "total_play": "总播放量", "avg_play": "平均播放量",
        })
        st.dataframe(
            stats, width="stretch", hide_index=True,
            column_config={
                "总播放量": st.column_config.NumberColumn(format="%,d"),
                "平均播放量": st.column_config.NumberColumn(format="%,d"),
            },
        )

        left, right = st.columns(2)
        with left:
            st.plotly_chart(dashboard_charts.engagement_fig(df), width="stretch")
        with right:
            log_scatter = st.toggle("散点用对数坐标", value=True, key="log_scatter")
            st.plotly_chart(
                dashboard_charts.scatter_fig(df, log_scale=log_scatter), width="stretch"
            )
            if log_scatter:
                excluded = int(((df["play"] <= 0) | (df["like"] <= 0)).sum())
                if excluded:
                    st.caption(f"对数坐标无法显示 0 值，已剔除 {excluded} 条播放或点赞为 0 的视频。")

# ---------- Top 视频 ----------
with tab_top:
    if not df.empty:
        top_n = st.select_slider("显示条数", options=[5, 10, 15, 20], value=10, key="top_n")
        top = df.sort_values("play", ascending=False).head(top_n).iloc[::-1]
        st.plotly_chart(dashboard_charts.top_videos_fig(df, top_n), width="stretch")

        top_table = top.iloc[::-1][["title", "author", "body_part", "play", "like", "url"]].rename(
            columns={"title": "标题", "author": "UP 主", "body_part": "部位",
                     "play": "播放量", "like": "点赞量", "url": "链接"}
        )
        st.dataframe(
            top_table, width="stretch", hide_index=True,
            column_config={
                "播放量": st.column_config.NumberColumn(format="%,d"),
                "点赞量": st.column_config.NumberColumn(format="%,d"),
                "链接": st.column_config.LinkColumn("原视频", display_text="打开 ↗"),
            },
        )

# ---------- 标题词频 ----------
with tab_kw:
    if not df.empty:
        kw = analysis.title_keywords(df, 20)
        if kw:
            st.plotly_chart(dashboard_charts.keyword_fig(kw), width="stretch")
            st.caption("、".join(f"{w}（{c}）" for w, c in kw))

# ---------- 数据表 ----------
with tab_data:
    if not df.empty:
        c_search, c_sort = st.columns([2, 1])
        keyword = c_search.text_input("搜索标题或 UP 主", key="table_search",
                                      placeholder="输入关键词，如 深蹲 / 帕梅拉")
        sort_by = c_sort.selectbox(
            "排序", ["播放量", "点赞量", "收藏量", "弹幕数", "发布日期"], key="table_sort"
        )
        table = df.copy()
        if keyword:
            mask = (table["title"].fillna("").str.contains(keyword, case=False, regex=False)
                    | table["author"].fillna("").str.contains(keyword, case=False, regex=False))
            table = table[mask]
        sort_col = {"播放量": "play", "点赞量": "like", "收藏量": "favorites",
                    "弹幕数": "danmaku", "发布日期": "publish_date"}[sort_by]
        table = table.sort_values(sort_col, ascending=False)
        st.caption(f"共 {len(table)} 条，点击表头也可排序，「原视频」可跳转 B 站。")
        display = table[["title", "author", "body_part", "play", "like",
                         "favorites", "danmaku", "publish_date", "duration", "url"]].rename(
            columns={"title": "标题", "author": "UP 主", "body_part": "部位",
                     "play": "播放量", "like": "点赞量", "favorites": "收藏量",
                     "danmaku": "弹幕数", "publish_date": "发布日期",
                     "duration": "时长", "url": "链接"}
        )
        st.dataframe(
            display, width="stretch", hide_index=True, height=520,
            column_config={
                "播放量": st.column_config.NumberColumn(format="%,d"),
                "点赞量": st.column_config.NumberColumn(format="%,d"),
                "收藏量": st.column_config.NumberColumn(format="%,d"),
                "弹幕数": st.column_config.NumberColumn(format="%,d"),
                "发布日期": st.column_config.DateColumn(format="YYYY-MM-DD"),
                "链接": st.column_config.LinkColumn("原视频", display_text="打开 ↗"),
            },
        )

# ---------- Agent ----------
with tab_agent:
    st.subheader("🤖 问 Agent")
    st.caption(
        "Agent 可调用爬取与分析工具回答问题；提问时会自动附带当前筛选上下文"
        f"（部位：{'、'.join(selected_parts) or '无'}；筛选后 {len(df)} 条）。"
    )

    agent_unlocked = True
    if AGENT_ACCESS_PASSWORD:
        agent_unlocked = bool(st.session_state.get("agent_unlocked"))
        if not agent_unlocked:
            st.info(
                "🔒 Agent 已加密码保护：请输入访问密码解锁后提问"
                f"（每会话最多 {AGENT_QUESTION_LIMIT} 次）。仪表盘其他功能可直接使用。"
            )
            entered_password = st.text_input(
                "访问密码", type="password", key="agent_password_input"
            )
            if st.button("解锁 Agent", key="agent_unlock_button"):
                if hmac.compare_digest(
                    entered_password or "", str(AGENT_ACCESS_PASSWORD)
                ):
                    st.session_state.agent_unlocked = True
                    st.rerun()
                else:
                    st.error("密码不正确，请重试。")
    else:
        st.caption(
            "本地模式：未设置 Agent 访问密码，可直接提问。"
            "云端部署建议在 Secrets 设置 AGENT_ACCESS_PASSWORD 给 Agent 加密码门。"
        )

    if agent_unlocked:
        if not os.getenv("DEEPSEEK_API_KEY"):
            st.info(
                "尚未配置 DeepSeek API Key：本地复制 `.env.example` 为 `.env` 填入 Key 后重启；"
                "云端在 Streamlit Secrets 填入 `DEEPSEEK_API_KEY`。"
                "无 Key 时仪表盘的筛选、图表与数据表仍可正常使用。"
            )

        if "history" not in st.session_state:
            st.session_state.history = []
        if "agent_question_count" not in st.session_state:
            st.session_state.agent_question_count = 0

        limit_reached = bool(AGENT_ACCESS_PASSWORD) and (
            st.session_state.agent_question_count >= AGENT_QUESTION_LIMIT
        )
        if AGENT_ACCESS_PASSWORD:
            st.caption(
                f"本会话已提问 {st.session_state.agent_question_count}"
                f" / {AGENT_QUESTION_LIMIT} 次。"
            )
            if limit_reached:
                st.warning(
                    "已达本会话提问上限，感谢体验；本地演示不限次数。"
                )

        preset_questions = [
            "哪个训练部位最热？",
            "播放量最高的视频有什么特点？",
            "标题里最常出现哪些关键词？",
            "帮我爬一下练腿的视频再分析",
        ]
        preset_cols = st.columns(len(preset_questions))
        clicked_question = None
        for col, preset in zip(preset_cols, preset_questions):
            if col.button(preset, width="stretch", disabled=limit_reached):
                clicked_question = preset

        for item in st.session_state.history:
            with st.chat_message(item["role"]):
                st.write(item["content"])

        question = st.chat_input("向 Agent 提问……", disabled=limit_reached) or clicked_question
        if question:
            if AGENT_ACCESS_PASSWORD and (
                st.session_state.agent_question_count >= AGENT_QUESTION_LIMIT
            ):
                st.warning("已达本会话提问上限，感谢体验；本地演示不限次数。")
            else:
                if AGENT_ACCESS_PASSWORD:
                    st.session_state.agent_question_count += 1
                context = (
                    f"\n\n[当前仪表盘筛选上下文：部位={','.join(selected_parts)}；"
                    f"UP主={','.join(selected_authors) if selected_authors else '全部'}；"
                    f"年份={year_range}；播放量区间={play_min_wan}-{play_max_wan}万；"
                    f"筛选后视频数={len(df)}。注意播放量区间只是侧边栏筛选条件、"
                    f"不是数据上限，排行是关键词采样样本内排行。请结合此上下文回答，"
                    f"数字以工具返回为准。]"
                )
                with st.chat_message("user"):
                    st.write(question)
                with st.chat_message("assistant"):
                    with st.spinner("Agent 思考中（可能正在爬取/分析数据）……"):
                        answer = chat(question + context, st.session_state.history)
                    st.write(answer)
                st.session_state.history += [
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": answer},
                ]

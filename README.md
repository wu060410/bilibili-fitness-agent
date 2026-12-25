# B 站健身视频分析 Agent

爬虫课程课题：Python 爬取 B 站健身区公开视频数据，接入 DeepSeek Agent 做自然语言问答与自动分析，Streamlit 交互式仪表盘展示，MATLAB 出图。

## 功能

1. **爬虫层**：按关键词爬取 B 站健身视频（标题、UP 主、播放量、点赞、弹幕数、发布时间等），存入 SQLite / CSV。带请求间隔与重试，遵守礼貌爬取原则。
2. **分析层**：部位热度统计（胸/背/腿/手臂/肩/腹肌）、播放量排行、发布时间分布、弹幕关键词词频。
3. **Agent 层**：DeepSeek API（OpenAI 兼容格式 + function calling）。用户用自然语言提问，Agent 自主决定调用爬取、统计、绘图等工具并组织回答。
4. **网页层**：Streamlit 浅色活力健身风交互式仪表盘（暖白底，活力橙/珊瑚粉/青绿，渐变横幅与圆角 KPI 卡片）。侧边栏按部位 / UP 主 / 发布年份 / 播放量区间筛选，KPI（含中位播放）、Plotly 交互图表（部位热度、播放分布可切对数分箱、点赞-播放散点、年份趋势、标题词频、Top 排行）与可搜索排序的数据表（可跳转 B 站原视频）全部联动；六个标签页：总览 / 部位分析 / Top 视频 / 标题词频 / 数据表 / Agent。Agent 标签页有预设问题按钮，提问自动附带当前筛选上下文。页面标注数据来源与样本局限（110 条关键词采样，不可外推全站）。
5. **MATLAB**：读取导出的 CSV 绘制播放量分布、Top10 与点赞-播放散点图（`matlab/make_charts.m`，`matlab/run_and_save.m` 保存图片）。已于 2026-12-24 在 MATLAB R2025a 上用真实数据（110 条）实跑验证，图在 `deliverables/matlab_figures/`。

## 快速开始

```bash
pip install -r requirements.txt
cp .env.example .env   # 填入你的 DEEPSEEK_API_KEY
python -m src.crawler --keyword 健身 --pages 3
streamlit run app.py
```

没有网络或爬取失败时，程序会自动回退到 `data/sample_videos.csv` 示例数据，保证演示可运行。仓库已附带 2026-12-24 实测的真实数据 `data/videos.csv` / `data/videos.db`（110 条）。

MATLAB 出图：在 MATLAB 命令行 `cd` 到项目根目录后运行 `run('matlab/run_and_save.m')`，3 张图保存到 `deliverables/matlab_figures/`。

DeepSeek 真实联调已于 2026-12-25 在 Barbara 本机完成（Agent 回答与真实数据一致；Key 只存本地 `.env`，未进交付包）。复现需使用者本人的 API Key：复制 `.env.example` 为 `.env` 并填入 Key（只放本地，不要提交）；无 Key 时仪表盘筛选、图表与数据表可正常运行，Agent 标签页给出配置提示。

## 目录结构

```
bilibili-fitness-agent/
├── app.py              # Streamlit 交互式仪表盘入口（筛选联动 + Plotly + Agent）
├── requirements.txt
├── .env.example        # DeepSeek API Key 配置示例
├── src/
│   ├── crawler.py      # B 站爬虫
│   ├── storage.py      # SQLite / CSV 存储
│   ├── analysis.py     # 数据分析（部位分类、统计、词频）
│   ├── charts.py       # Python 绘图
│   └── agent.py        # DeepSeek Agent（工具定义 + 工具调用循环）
├── matlab/
│   ├── make_charts.m   # MATLAB 读 CSV 出图
│   └── run_and_save.m  # 运行并保存 3 张图到 deliverables/matlab_figures/
├── deliverables/       # 报告、验证记录、统计 CSV、Python/MATLAB 图
├── data/
│   ├── videos.csv / videos.db  # 2026-12-24 实测真实数据（110 条）
│   └── sample_videos.csv       # 示例数据（演示回退）
└── tests/
    └── test_analysis.py
```

## 报告写作提示

- 背景：短视频平台健身内容增长，数据分析价值
- 架构：爬虫层 → 存储层 → 分析层 → Agent 层 → 展示层（画架构图）
- 爬虫原理：HTTP 请求、JSON 解析、分页、请求间隔与反爬应对、robots 与合规说明
- Agent 原理：function calling 工具调用循环（模型决策 → 执行工具 → 回传结果 → 生成回答）
- 结果分析：部位热度、播放量分布、弹幕关键词，结合图表讨论
- 问题与改进：接口变动、数据清洗、Agent 幻觉控制（工具结果为准）

**在线仪表盘**：https://bilibili-fitness.streamlit.app/ （Streamlit Community Cloud 部署，代码仓库 https://github.com/wu060410/bilibili-fitness-agent ；云端 Key 与 Agent 访问密码放 Streamlit Secrets，仪表盘筛选/图表/数据表可直接阅览，Agent 需输入访问密码解锁（每会话最多 10 次提问，密码只告诉老师）；本地演示不设密码、不限次数。免费版闲置会休眠，打开后等待唤醒即可。）

### 云端 Agent 密码门（Streamlit Secrets）

公开链接下 Agent 不直接开放：在 Streamlit Community Cloud 应用的 Settings → Secrets 中填入（占位符版，替换为真实值，不要写进代码/报告/仓库）：

```toml
DEEPSEEK_API_KEY = "sk-xxxx"
AGENT_ACCESS_PASSWORD = "请设置一个访问密码"
```

仪表盘其他功能可直接阅览；Agent 标签页需输入访问密码解锁，密码用恒定时间比较校验，解锁状态只存当前会话，解锁后每会话最多提问 10 次（预设问题与自由输入都计数），达到上限后提示本地演示不限次数。访问密码只告诉老师，不要公开。本地运行时不设置 `AGENT_ACCESS_PASSWORD`（或在本地 `.env` 留空）即可直接提问、不限次数；本地也可设置该变量自测密码门。

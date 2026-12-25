# B 站健身视频分析 Agent — 课程报告（草稿）

> 数据采集日期：2026-12-24。截止要求：2027-01-01 前交付报告与代码。
> 本报告所有数字均来自本次实际爬取并保存的数据（`data/videos.csv` / `data/videos.db`），未使用示例数据充数。

## 1. 背景与目标

短视频平台上健身跟练内容增长迅速。本课题用 Python 爬取 B 站公开搜索接口中的健身视频元数据，做部位热度、播放量排行、标题词频等分析，并在此基础上构建一个可调用工具的 DeepSeek Agent（function calling），最后用 Streamlit 做交互式数据仪表盘、MATLAB 脚本做离线出图，形成「爬虫 → 存储 → 分析 → Agent → 展示」的完整链路。

## 2. 系统架构

| 层 | 文件 | 职责 |
|---|---|---|
| 爬虫层 | `src/crawler.py` | 按关键词请求 B 站公开 Web 搜索接口，解析 JSON，清洗标题高亮标签，去重 |
| 存储层 | `src/storage.py` | SQLite + CSV 双写；数值字段强制转换；按 bvid 去重 |
| 分析层 | `src/analysis.py` | 部位关键词分类、部位热度、播放排行、标题词频（jieba）、互动率、发布年份分布 |
| Agent 层 | `src/agent.py` | DeepSeek（OpenAI 兼容格式）function calling 工具循环，5 个工具 |
| 展示层 | `app.py` / `src/charts.py` | Streamlit 交互式仪表盘（筛选联动 + Plotly 图表 + Agent 标签页）；matplotlib 离线图表 |
| 离线出图 | `matlab/make_charts.m` / `matlab/run_and_save.m` | MATLAB 读 CSV 绘制并保存播放分布、Top10、点赞-播放散点（已在 MATLAB R2025a 实跑验证） |

## 3. 爬虫方法与合规

- 接口：`https://api.bilibili.com/x/web-interface/search/type`（公开搜索接口，只取公开元数据：bvid、标题、UP 主、播放/点赞/弹幕/收藏数、发布时间、时长、简介）。
- 礼貌爬取：请求间隔 2 秒（代码下限 1.5 秒），单关键词最多 10 页，失败最多重试 2 次；遇到 HTTP 429/412 或接口风控码（-412/-352/-799）立即停止、不重试、不绕过，已抓到的部分数据保留。
- 本次实测：关键词「健身」「练腿」「腹肌训练」「练胸」各爬 2 页。其中「腹肌训练」第 2 页返回 HTTP 412，该关键词数据未计入；其余 3 个关键词成功，合并去重后共 **110 条**真实视频。爬取日志见 `data/crawl_log.json`。
- 说明：搜索结果排序为综合排序，样本受关键词选择影响明显（见第 6 节局限），不能代表 B 站健身区全貌。

## 4. 数据与结果

- 数据集：110 条视频，总播放量约 1.11 亿（111,057,836），平均播放量约 101.0 万，中位播放量仅 21,827——分布极度右偏，少数爆款贡献了绝大部分播放量。
- 部位热度（按标题/简介关键词分类）：有氧类仅 8 条却贡献约 5,545 万播放（平均约 693 万/条），主要由韩小四、周六野 Zoey 的有氧燃脂操爆款拉动；腿（34 条，约 2,481 万）与胸（33 条，约 1,891 万）条数最多，与本次关键词包含「练腿」「练胸」直接相关。详见 `figures/body_part_heat.png` 与 `body_part_stats.csv`。
- 播放量 Top 1：《【每天一遍，想不瘦都难！】30分钟站立无跑跳有氧暴汗燃脂操》（韩小四AprilHan），约 3,248 万播放。Top 10 见 `top10_videos.csv` 与 `figures/top10_videos.png`。
- 标题高频词：练腿（17）、新手（13）、胸肌（13）、器械（11）、胸部（11）、运动（10）、燃脂（9）、居家（9）。「新手/居家/友好」类词汇频繁出现，说明低门槛、居家跟练是标题营销的常见卖点。见 `figures/title_keywords.png`。
- 互动率（(点赞+收藏+弹幕)/播放，中位数）：全身约 10.7%、有氧约 9.1%、综合约 9.0%、腿约 8.3%、胸约 7.8%。样本量小的类别（全身仅 2 条）结论不可靠，仅作方法演示。
- 发布年份：110 条中 67 条为 2026 年发布，说明综合排序结果明显偏向近期内容；做趋势分析需改用按时间排序并扩大样本。

### 网页仪表盘（Streamlit + Plotly）

`app.py` 为浅色活力健身风交互式仪表盘（暖白底 + 活力橙/珊瑚粉/青绿 accent，渐变标题横幅、圆角 KPI 卡片 hover 上浮、胶囊标签页选中态渐变、部位固定颜色映射；选浅色是为答辩投影清晰）：侧边栏可按训练部位、UP 主、发布年份、播放量区间筛选，全部 KPI（视频数、总播放、平均播放、**中位播放**、最活跃 UP 主）、图表与数据表随筛选联动，并显示筛选后条数，空结果有友好提示。页面分六个标签页：总览（部位热度、播放量分布可切对数分箱、发布年份趋势）、部位分析（部位统计表、互动率中位数、点赞-播放散点，悬停显示标题与 UP 主）、Top 视频（条数可调的排行图与带原视频链接的表）、标题词频（Top 20 交互柱状图）、数据表（标题/UP 主搜索、多字段排序、中文列名、播放/点赞格式化、点击跳转 B 站原视频）、Agent（预设问题按钮 + 对话历史，提问自动附带当前筛选上下文；无 Key 时显示配置提示而非报错）。样本局限在报告中说明（110 条关键词采样、部位分布受采样影响、不可外推全站），仪表盘页面不重复提示。

### MATLAB 出图（已实跑验证）

2026-12-24 在 MATLAB R2025a 上实跑 `matlab/run_and_save.m`：读取 `data/videos.csv` 共 110 条，成功生成 3 张图，中文标题与坐标轴显示正常，运行日志见 `matlab_figures/matlab_run_log.txt`。三张图与 Python 分析结论一致：绝大多数视频播放量集中在低位、少数爆款拉高总量，点赞量随播放量增长但头部视频的点赞/播放比并不更高。

![MATLAB 播放量分布直方图](matlab_figures/matlab_play_distribution.png)

![MATLAB 播放量 Top10（按 UP 主标注）](matlab_figures/matlab_top10.png)

![MATLAB 点赞量 vs 播放量散点图](matlab_figures/matlab_like_vs_play.png)

## 5. Agent 设计

- 模型：DeepSeek API（`base_url=https://api.deepseek.com`，默认模型 `deepseek-flash`，可用环境变量 `DEEPSEEK_MODEL` 覆盖），OpenAI 兼容 SDK。
- 工具（function calling）：`crawl_videos`、`body_part_stats`、`top_videos`、`title_keywords`、`data_summary`。模型决定调用哪个工具，本地执行后把 JSON 结果回传，模型再组织回答；最多 6 轮工具调用防死循环。
- 幻觉控制：系统提示要求回答必须基于工具返回的真实数据；工具参数做范围钳制（页数 1–10、排行条数 1–50）；未知工具、参数 JSON 解析失败、API 调用失败都有明确错误返回。
- 验证状态：无 Key 环境下已验证工具层全部可运行（5 个工具中 4 个分析工具对真实数据返回正确结果，未知工具返回错误），且无 Key 时给出配置提示。**真实 DeepSeek 联调已于 2026-12-25 在 Barbara 本机完成**：Agent 回答「哪个部位最火」时表格数字与真实数据一致（有氧 8 条/5545.5 万、腿 34 条/2480.6 万、胸 33 条/1890.8 万）；Key 只存本地 `.env`，未进代码、报告与交付包。联调还发现一处口径不一致并已修复（见第 6 节第 5 点）。

## 6. 局限与改进

1. 样本偏差：关键词只有 4 个且「腹肌训练」因 412 未采到，部位分布（腿/胸条数多、腹肌仅 1 条）是采样方式造成的，不能推断平台整体热度。改进：每个部位等量采样、增加关键词、记录每条数据的来源关键词。
2. 分类方法：关键词词典单标签分类会误判（如「丰胸运动」归入胸类）；可升级为多标签或文本分类模型。
3. 接口稳定性：公开搜索接口可能变更或触发风控（本次已遇到 412）；代码已做限流即停与部分数据保留，演示时可回退示例数据，但报告结论只应基于真实数据。
4. 时间维度：综合排序偏近期，播放量又随时间累积，两者叠加使「热度」解释需谨慎；可引入播放量/发布天数做归一化。
5. Agent 口径一致性（联调发现并已修复）：2026-12-25 真实联调中，Agent 曾按标题把播放量前三都归为有氧、称合计 7156 万，超过有氧总播放 5545.5 万——因为分类是关键词单标签取首个命中，Top3（周六野站立有氧操，标题含「无深蹲」）统计分类实为「腿」。修复：`top_videos` 工具返回每条视频的 `body_part` 统计分类，系统提示约束部位归属只能用 `body_part`、不得按标题推断，合计类说法须先与分组总和核对；分类口径与全部统计数字不变，并新增回归测试断言排行按 `body_part` 合计不超过分组总播放。MATLAB 出图已于 2026-12-24 在 MATLAB R2025a 上实跑验证（110 条、3 张图，见第 4 节）。

## 7. 运行方式

```bash
pip install -r requirements.txt
python -m src.crawler --keyword 健身 --pages 3   # 爬取并存入 data/（礼貌爬取，限流即停）
streamlit run app.py                            # 打开仪表盘（侧边栏筛选、KPI、交互图表、Agent 标签页）
python tests/test_analysis.py                   # 单元测试（无需 Key）
```

DeepSeek Agent 联调（已于 2026-12-25 在 Barbara 本机完成；复现需使用者本人的 Key）：

```bash
cp .env.example .env   # 然后编辑 .env，把 DEEPSEEK_API_KEY 改为 Axia 本人的 Key
streamlit run app.py   # 在仪表盘「🤖 Agent」标签页提问，如「哪个部位最热？」「播放量前五是哪些？」
```

Key 只保存在本地 `.env`（已被 `.gitignore` 排除），不要写进代码、报告或提交到仓库；无 Key 时仪表盘与分析功能仍可运行，Agent 对话会给出配置提示。

MATLAB 出图（已在 MATLAB R2025a 验证）：在 MATLAB 命令行窗口先 `cd` 到项目根目录，再运行：

```matlab
run('matlab/run_and_save.m')
```

脚本用 `mfilename` 定位项目根、读取 `data/videos.csv`，把 3 张图保存到 `deliverables/matlab_figures/`（`matlab_play_distribution.png`、`matlab_top10.png`、`matlab_like_vs_play.png`）并写运行日志。

## 8. 交付清单

- 代码：`src/`（crawler/storage/analysis/charts/agent）、`app.py`、`matlab/make_charts.m`、`matlab/run_and_save.m`、`tests/`
- 真实数据：`data/videos.csv`、`data/videos.db`（110 条）、`data/crawl_log.json`
- 分析产出：`deliverables/` 下 Python 图 4 张（`figures/`）、MATLAB 图 3 张（`matlab_figures/`，含运行日志）、4 份统计 CSV、`analysis_summary.json`、本报告与 `VERIFICATION.md`
- 剩余事项：无联调剩余项。爬虫、存储、分析、Streamlit、MATLAB、DeepSeek Agent 真实联调、测试均已实测通过；正式提交前按学校模板调整报告格式并补个人信息。

**在线仪表盘**：https://bilibili-fitness.streamlit.app/ （Streamlit Community Cloud 部署，代码仓库 https://github.com/wu060410/bilibili-fitness-agent ；云端 Key 与 Agent 访问密码放 Streamlit Secrets，仪表盘筛选/图表/数据表可直接阅览，Agent 需输入访问密码解锁（每会话最多 10 次提问，密码只告诉老师）；本地演示不设密码、不限次数。免费版闲置会休眠，打开后等待唤醒即可。）

### 云端 Agent 密码门（Streamlit Secrets）

公开链接下 Agent 不直接开放：在 Streamlit Community Cloud 应用的 Settings → Secrets 中填入（占位符版，替换为真实值，不要写进代码/报告/仓库）：

```toml
DEEPSEEK_API_KEY = "sk-xxxx"
AGENT_ACCESS_PASSWORD = "请设置一个访问密码"
```

仪表盘其他功能可直接阅览；Agent 标签页需输入访问密码解锁，密码用恒定时间比较校验，解锁状态只存当前会话，解锁后每会话最多提问 10 次（预设问题与自由输入都计数），达到上限后提示本地演示不限次数。访问密码只告诉老师，不要公开。本地运行时不设置 `AGENT_ACCESS_PASSWORD`（或在本地 `.env` 留空）即可直接提问、不限次数；本地也可设置该变量自测密码门。

实时增量更新（2026-12-25 补充）：存储层新增 `merge_videos` 按 bvid upsert 合并（新视频新增、已有视频刷新播放/点赞等字段、原有其他视频保留，CSV/SQLite 双写一致并更新 `crawl_log.json`），与 CLI 整表覆盖的 `save_videos` 区分（CLI 加 `--merge` 开关）。仪表盘侧边栏「🔄 实时更新数据」按原采样口径（健身/练腿/练胸各 2 页）爬取合并，成功后清缓存刷新全部 KPI/图表并显示新增/刷新/总条数与最后更新时间；每会话 5 分钟冷却防高频刷取，412/429 风控立即停止不绕过、失败保留旧数据。Agent 的 `crawl_videos` 工具改走增量合并并返回合并统计，系统提示明确：排行是关键词采样样本内排行、非全站排行，不存在播放量上限过滤（侧边栏播放量区间只是筛选条件），问全站最火/最新时先实时抓取再分析并说明样本边界。云端注意：Streamlit Cloud 文件系统临时，云端更新在重启/重新部署后可能回退到仓库数据，本地更新持久；云端 IP 可能被 B 站风控，失败不影响已有数据展示。

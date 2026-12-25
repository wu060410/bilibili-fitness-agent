# 验证记录（2026-12-24）

## 安全检查
- 压缩包 18 个条目，无路径穿越（无绝对路径/..）、无符号链接、无可执行文件；SHA256: 6667de5f0c7d92b5d739a134de47f0bee60fbc2b65850a197bf7f0e0cee0e320
- 代码审查：无 os.system/subprocess/eval/exec/pickle/删文件等危险调用；网络仅访问 api.bilibili.com 与 api.deepseek.com；无真实凭据（.env.example 为占位符）
- 修复：HTTP 412/429 与风控码立即停止不重试、参数钳制、数值安全解析、去重、乱码修复、图表中文字体

## 实测结果
- 爬虫：健身/练腿/练胸各2页成功，腹肌训练第2页 HTTP 412 未计入；合并去重 110 条真实数据，SQLite 与 CSV 各 110 行
- 分析：部位统计/排行/词频/互动率/年份分布均对真实数据跑通，4 张 PNG 图表生成并目检中文正常
- Streamlit 仪表盘（升级后复验）：本地启动 HTTP 200；AppTest 无异常，默认全量 KPI 为 110 条 / 总播放 1.11 亿 / 平均 101.0 万 / 中位播放 21,827 / 最活跃 UP 主 ALEX健身频道；6 个标签页（总览/部位分析/Top 视频/标题词频/数据表/Agent）齐全
- 筛选联动验证：仅选「腿」时 KPI 变为 34 条 / 总播放 2,480.6 万 / 中位播放 1,020；播放量下限拉满时为空结果，KPI 归零并显示友好提示，无异常
- Agent 无 Key 验证：预设问题按钮可点，返回「还没有配置 DEEPSEEK_API_KEY…」配置提示，聊天历史正常保留，页面不崩溃
- Agent：无 Key 提示正确；4 个分析工具对真实数据返回正确，未知工具返回错误；真实 DeepSeek 联调已于 2026-12-25 在 Barbara 本机成功（见文末）
- MATLAB：2026-12-24 在 Barbara 的 Windows 电脑 MATLAB R2025a 上实跑成功，读取 data/videos.csv 共 110 条，生成 3 张图（matlab_figures/matlab_play_distribution.png 播放分布、matlab_top10.png Top10、matlab_like_vs_play.png 点赞-播放散点），中文显示正常，日志 matlab_figures/matlab_run_log.txt。期间修复 run_and_save.m 的路径 bug：run() 会切到脚本目录，改用 mfilename 定位项目根、addpath 后调用 make_charts，并按图名保存有意义的文件名
- 测试：tests/test_analysis.py 全部通过（含新增无 Key Agent 测试）；2026-12-24 收尾时重新运行 `python3 tests/test_analysis.py`，输出「全部测试通过 ✅」，退出码 0

## 剩余事项
- 无剩余联调事项：DeepSeek 真实联调已于 2026-12-25 完成（见文末）；正式提交前 Axia 按学校模板改报告格式、补个人信息

- 仪表盘美观升级复验（2026-12-25，活泼健身风）：浅色活力风（暖白渐变底、活力橙/珊瑚粉/青绿、渐变标题横幅、KPI 白卡色条 hover 上浮、胶囊标签页、部位固定颜色映射、侧边栏分组）。AppTest 无异常，默认 KPI 110 条 / 总播放 1.11 亿 / 平均 101.0 万 / 中位 21,827 / ALEX健身频道；筛选「腿」34 条 / 总播放 2,480.6 万 / 中位 1,020；本地启动 HTTP 200；tests 全部通过。无可用截图工具（headless Chrome 被策略拦截），以 AppTest + HTTP 记录代替，未生成 dashboard_preview.png。

- 播放分布对数空图 bug 修复复验（2026-12-25）：Barbara 截图发现总览「播放量分布」开对数坐标后无柱形。原因：原代码先用 px.histogram 线性等宽分箱（24 箱、首箱 0–135万 含绝大多数视频），再把 x 轴切成 log，首箱从 0 开始被对数轴吞掉/裁剪，整图近空。修复：图表构建抽到 src/dashboard_charts.py，分布图改手动分箱后 Bar 绘制——对数模式按数量级区间分箱（0–100 / 100–300 / … / 1000万+，0 播放计入最低区间），线性模式等宽 24 箱；开关文案改为「播放分布用对数分箱」。验证：新增 tests/test_dashboard_charts.py 断言分布柱计数总和默认 110、筛腿 34（对数/线性均成立，对数分箱计数 [12,15,11,10,4,6,10,12,17,8,2,3] 总和 110）；部位热度/年份趋势/互动率/Top10/标题词频 figure data 均非空且 Top1=3247.5万；散点对数模式 108 点（2 条 0 播放剔除，页面加注说明）、线性 110 点；AppTest 默认/关对数/筛腿34/筛UP主/筛年份/空结果警告/数据表搜索排序/Top20/重置/Agent 预设问题无 Key 均无异常，KPI 不变；本地启动 HTTP 200；tests/test_analysis.py 与 tests/test_dashboard_charts.py 全部通过。本机无浏览器/Chrome（kaleido 亦需 Chrome），未生成截图，以 figure data 计数断言为据。

- DeepSeek 真实联调（2026-12-25，Barbara 本机）：Key 只存 Barbara 电脑本地 `.env`，未进代码、报告与交付包（本项目目录无真实 `.env`）。仪表盘 Agent 标签页提问「哪个训练部位最热？」回答成功，表格数字与真实数据一致：有氧 8 条 / 5545.5 万、腿 34 条 / 2480.6 万、胸 33 条 / 1890.8 万，结论为有氧总播放最高但靠少数热门视频带动。至此爬虫→存储→分析→仪表盘→MATLAB→Agent 全链路均已实测。
  - 联调发现的问题：Agent 回答称「播放量前三名全是有氧视频，合计 7156 万」，与有氧总播放 5545.5 万矛盾。原因：部位分类为关键词单标签取首个命中（词典顺序腿在有氧之前），Top3 周六野「30分钟全程站立有氧燃脂操｜无跳跃 无深蹲…」因「深蹲」统计分类实为「腿」；而 `top_videos` 工具此前不返回分类，模型按标题自行推断部位，与统计口径冲突。
  - 修复（不改变分类口径与全部统计数字）：`src/agent.py` 的 `top_videos` 工具先 `analysis.add_body_part` 再排行，返回含 `body_part`（`analysis.top_videos` 同步带该列）；工具描述注明部位归属以 `body_part` 为准；系统提示新增约束——部位归属只能用工具返回的 `body_part`、不得按标题推断，引用数字必须来自工具结果，合计/占比等推导说法先核对与分组总和一致。其余工具核对：`body_part_stats` 本就带部位，`title_keywords`/`data_summary`/`crawl_videos` 不返回单条视频、无需补。
  - 复验（无真实 Key）：新增回归测试 `test_top_videos_tool_body_part_consistent`，断言 `top_videos` 工具结果每条含 `body_part`、Top1 分类与统计一致（有氧，32475126），且排行按 `body_part` 合计不超过各分组总播放；`tests/test_analysis.py` 与 `tests/test_dashboard_charts.py` 全部通过；无 Key 时仍返回「还没有配置 DEEPSEEK_API_KEY…」提示。修复后建议在 Barbara 本机再问一次 Agent 确认表述口径（不影响已完成的联调结论）。

- Agent 密码门（2026-12-25）：云端公开链接下 Agent 不直接开放。`app.py` 启动时把 Streamlit Secrets 的 `DEEPSEEK_API_KEY`/`DEEPSEEK_MODEL` 桥接到环境变量供 `src/agent.py` 读取（不打印/显示，本地无 secrets.toml 时 try/except 不报错）；访问密码优先读 Secrets `AGENT_ACCESS_PASSWORD`、其次环境变量，未解锁时 Agent 标签页只显示密码输入框与解锁按钮（不显示预设问题/对话输入），密码用 `hmac.compare_digest` 校验、解锁状态存 session_state；解锁后每会话最多提问 10 次（预设与自由输入都计数，达上限禁用输入并提示本地演示不限次数）；未配置密码的本地模式直接可用、不限次，页面小字提示云端建议设置密码。`.env.example` 增加 `AGENT_ACCESS_PASSWORD` 占位说明，README/report 补充 Secrets 填法（占位符版）与「密码只告诉老师」。标题横幅胶囊标签保留爬虫采集/交互筛选/DeepSeek Agent 三个。
  - 复验：新增 `tests/test_agent_password_gate.py` AppTest 覆盖无密码无 Key（提示正常、预设与输入可见）、有密码未解锁（看不到预设/提问输入）、输错不解锁、输对解锁可提问且计数 +1（无 Key 返回配置提示）、达 10 次上限禁用预设与输入并提示，全部通过；`tests/test_analysis.py`、`tests/test_dashboard_charts.py` 全部通过；本地启动（带测试密码环境变量）HTTP 200。未使用任何真实 Key/密码测试。

- 爬虫实时增量更新（2026-12-25）：修复 `crawl_videos` 整表覆盖丢数据与仪表盘缓存不刷新问题。`storage.merge_videos` 按 bvid upsert（新增/刷新/去重计数，CSV+SQLite 双写一致，更新 crawl_log last_update），`save_videos` 保留为 CLI 全量重建并注明区别，CLI 新增 `--merge`。新增 `src/refresh.py` 按默认口径（健身/练腿/练胸各 2 页）爬取合并，任一关键词 412/429 立即停止后续爬取、已合并部分保留。`app.py` 侧边栏新增「🔄 实时更新数据」按钮与数据最后更新时间，成功后 `st.cache_data.clear()` + rerun 显示新增/刷新/总条数，失败友好提示保留旧数据；会话内 5 分钟冷却防公开访问高频刷取；标题横幅数字改动态计算。Agent 工具改用 merge 并返回 crawled/added/updated/total，系统提示与工具描述明确样本内排行口径、无播放量上限过滤、时效性问题先实时抓取、风控如实告知不绕过；仪表盘给 Agent 的筛选上下文同步注明播放量区间只是筛选条件。
  - 复验（mock，未真实爬 B 站、未改正式 data/）：新增 `tests/test_incremental_refresh.py`——临时目录验证 merge 新增/更新/去重计数与整表不丢失、SQLite 与 CSV 一致、crawl_log 更新、空库合并与 save 覆盖区别、refresh mock 部分失败（412 停后续）汇总、Agent 工具 mock 返回合并统计与 429 错误返回、AppTest 更新按钮存在/最后更新时间显示/冷却期禁用提示，全部通过；`tests/test_analysis.py`、`tests/test_dashboard_charts.py`、`tests/test_agent_password_gate.py` 全部通过；本地启动 HTTP 200。正式 `data/` 文件 md5 前后一致（videos.csv 0a9893f95009d2c27b0338ef51c868a1、crawl_log.json aa94682a8db3261af40c3ad727790cc3），110 条数据未改动。云端临时文件系统与 IP 风控注意事项已写入 README/report。

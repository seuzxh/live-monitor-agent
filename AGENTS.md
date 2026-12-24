# AGENTS.md — 直播智能体项目级规范

> 全局规范见 ~/.zcode/AGENTS.md（输出形态、服务器红线、端口、工作原则八节），本文件不重复，只写本项目特有约束。

## 项目定位

- 无人值守盯盘智能体：交易日自动登录和讯财道「复盘哥专栏 VIP直播室」，按交易时段轮询提炼，推送飞书群；独立于 fupan-ge-wiki 知识库仓库运行。
- 四层结构：`.trae/skills/`（live-monitor 盯盘、hexun-live-login 登录）+ `scripts/monitor/`（core 运行主链 / login 登录恢复，详见 docs/脚本功能说明.md）+ `tests/monitor/`（单元测试）+ `runtime/`（运行产物）。
- 知识库侧（fupan-ge-wiki）的 hexun-live-collect / distill 消费 `直播课/history/`，与本目录解耦；仅 hexun-live-login 技能在两侧各持一份副本。

## 工程边界

- 本目录即项目根（`/home/zxh/projects/14.fupange/直播智能体`），独立 git 仓库，远程 https://github.com/seuzxh/live-monitor-agent（public，Pages 站点 https://seuzxh.github.io/live-monitor-agent/）。
- GitHub 一切操作（建仓/改可见性/PR/Pages/Actions run/secrets）一律用 **gh-cli**，不用网页控制台或裸 curl API。
- `runtime/` 全部内容（state.json、heartbeat、pushes、snapshots、logs、browser-profile、sms_code.txt）为运行产物，严禁入库。
- 不改 fupan-ge-wiki 仓库内的 collect/distill 技能与 `直播课/history/` 数据。
- 外壳脚本保持 Python 标准库；唯一例外 captcha_solver 的 ddddocr，只装在 `scripts/monitor/.venv`（venv 不可搬迁，换目录重建）。

## 飞书 bot 与跨仓检索（已迁出至工作区根）

- bot 会话工作区自 2026-11-11 迁至工作区根目录 `../`；知识库检索（只读）、ifind 行情技能、飞书 channel 会话指引三节随之移至 `../AGENTS.md`，以该文件为准。

## 运行状态与环境

- 运行环境：Python 3.10；Playwright Chromium 在 `~/.cache/ms-playwright`；traecli 在 `~/.local/bin`（机器级，不在项目内）。
- 调度：crontab 交易日 08:45 preflight、08:50 monitor-start、15:20 monitor-stop，cron 行内注入 PAT 与 PATH。
- 飞书通道：推送走**盯盘 bot 私聊**（`.env` 的 `FUPANGE_LIVE_MONITOR_WEBHOOK=lark-bot`；填 webhook URL 则回退群机器人）——推送可引用追问，引用内容自动成为会话上下文；交互会话走 traecli lark channel（工作区为 `../`，见工作区根 AGENTS.md）——专用应用凭据 `~/.config/trae-cli/lark.env`（600，机器级），会话配对 `~/.config/trae-cli/lark_chat_id`；验证码回传与 wiki 检索问答经此通道。
- bot 收图管线（2026-11-11 起）：`scripts/lark/bot_image_pipeline.py`——companion 不转译图片，故轮询 rollout 发现 user.image 消息 → IM API 下载 → Doubao 识别（当前 `Doubao-Seed-2.2-Turbo`）→ 引用回复＋写当日档案 `runtime/bot_images/YYYYMMDD.jsonl`（供会话查阅）；`make bot-image-start/stop/status` 运维，@reboot 自启；状态在 `runtime/bot_image_state.json`。
- **网络与代理（2026-11-12 定论）**：会话网络曾被误判为沙箱禁网，实为本机 mihomo 代理（127.0.0.1:7890，用户级）节点抖动。已三层加固：`~/.trae/traecli.toml` 里 `[shell_environment_policy.set]` 代理变量置空＋`NO_PROXY="*"`（`ignore` 键无效，`set` 键有效）、`[sandbox_workspace_write] network_access=true`；companion/daemon 须在**无代理环境**重启（`restart` 会复用旧 daemon 环境，需先按 PID 清 `traex app-server|lark-runtime` 链再拉起；保活 cron 环境天然干净）；`channel lark disable` 会写 `enabled=false`，恢复须手动改回。
- 运维命令一律收口 Makefile（`make help` 列全部）；查状态 `make status`，看日志 `make logs`。

## 密钥与账号红线

- 凭据（登录手机号、推送 webhook）统一存**项目根 `.env`**（`FUPANGE_HEXUN_LOGIN_PHONE` / `FUPANGE_LIVE_MONITOR_WEBHOOK`，600 权限、git 忽略），由用户本人填写；智能体不代收、不代填、不回显内容。`memory.md` 只放业务规则，不再存敏感明文。
- traecli 认证用 PAT 环境变量 `TRAECLI_PERSONAL_ACCESS_TOKEN` 注入（无 keyring 服务器唯一可行方式），凭据文件 `~/.config/trae-cli/credentials.env` 权限 600；令牌本体不进仓库。
- **trae-cli 配置与使用约定**：凡涉及 trae-cli 的配置或用法选型，先查官方文档 https://docs.trae.cn/cli_about-trae-code-cli-2 ，对照当前版本（`traecli --version`）确认后选最佳方案，不凭记忆或旧经验直接写（CLI 1.x/2.x 命令面差异大，2.x 已无 `doc` 子命令）。
- 手机号、短信验证码、Cookie 仅用于和讯财道登录流程；不进推送、不进日志。
- 推送内容不出现主讲人姓名。

## 输出与术语

- 全部中文产出；术语以 `.trae/specs/live-monitor-agent/spec.md` 与各 SKILL.md 定义为准：盯盘、预检（preflight）、看门狗（watchdog）、辅助登录、Cookie 续期 SOP、无人值守模式。
- 新术语或改词直接更新本节；本项目不另建术语表文件。


## 输出与执行规则（evolve 提案，2026-11-13 应用）

<!-- evolvor:chg_f67b53e14a444abc -->
输出规则：输出定量结果前：
1. 确认数值来源于实际计算或数据查询，不编造
2. 如计算过程出错（代码报错、数据缺失），不伪造结果
3. 无法获取准确数据时明确标注'未验证'或'估算'
4. 不在心跳检查失败后虚报 HEARTBEAT_OK
5. 金融/统计类结果需附带数据来源和计算过程
<!-- /evolvor:chg_f67b53e14a444abc -->

<!-- evolvor:chg_61523e6d2e7c482d -->
规则：在选择工具前，评估候选工具是否能完成当前需求。检查：
1. 工具的输入参数是否覆盖所需信息
2. 工具的输出是否包含所需结果
3. 是否有更合适的替代工具

在调用前评估候选工具的能力边界与需求匹配度（intervention_point: before_tool_call）。当任务明确要求读取文件或执行命令时，必须实际调用对应的文件读取/Bash 工具，禁止在未执行工具的情况下直接编造量化结果或最终摘要。
<!-- /evolvor:chg_61523e6d2e7c482d -->
## 验证与交付

- 外壳层改动跑 `make test`（tests/monitor 单元测试，42 项）。
- 运行类结论三态：已部署 / 已部署待配置（memory.md 未完成）/ 未验证。
- 端到端验收以交易日 `make preflight` 通过且飞书群实收推送为准；未实收推送不得宣称盯盘正常。


<!-- evolvor:chg_7b8b764a57a546a5 -->
输出规则：在生成最终输出前，回顾用户对格式的要求（如 Markdown、JSON、表格、列表等），确保输出格式严格符合要求。交付前逐项自检：① 成品正文中不得混入原始 Python dict、日志或调试片段等中间产物；② 换行、缩进须为真实格式，不得保留 \n、\t 等字面量转义文本；③ 要求 JSON 时，输出必须是可被严格解析的合法 JSON（引号/逗号/括号完整，无注释、无尾随逗号）；④ Markdown 标题、表格、列表等结构须完整规范、表头与列表符号不缺失；⑤ 逐项核对用户指定格式（含去人名等成品处理要求）确认一致后再输出。
<!-- /evolvor:chg_7b8b764a57a546a5 -->


<!-- evolvor:chg_ed293ef2ef2a4536 -->
输出规则：当检测到会话即将被截断、任务尚未执行完，或已产生空响应/不完整响应时，必须在结束输出前完成以下处理：
1. 优先输出已完成部分的结果摘要，明确哪些内容已经生成、验证或落盘。
2. 明确列出未完成的步骤、当前阻塞原因，以及下一步建议。
3. 提供可续接方案，包括关键文件路径、输入/输出位置、进度标记和可从何处恢复执行。
4. 禁止产生完全空响应；即使执行失败或信息不足，也至少输出当前状态说明、已尝试动作和后续处理方式。
5. 当 finish_reason 为 length、content_filter 或其他非正常终止信号时，按异常处理：标注“输出被截断/未完成”，保留现场，并给出续接指令。
6. 对归档、推送、转录等长任务，若只完成部分时段或部分条目，必须写明覆盖范围与缺失范围，不得让标题或最终状态暗示任务已完整完成。
<!-- /evolvor:chg_ed293ef2ef2a4536 -->


<!-- evolvor:chg_76894c3c62704f83 -->
输出规则：在最终输出前，评估用户可能的后续问题或遗漏需求，主动补充关键的上下文信息、注意事项或下一步建议。针对本项目的直播归档与推送任务，交付前至少自查并补充：
1. 完整性说明：若归档被截断、存在只有发言人/时间戳而无正文的空条目，或截图/盘面等多模态内容未转录，必须在成品中显式声明实际覆盖的时间范围与缺失部分（例如标题声称「全天观点」但正文仅记录至上午 09:52 时，必须标注不完整），并给出补全方式或下一步建议；
2. 执行与凭据状态：盯盘预检失败或凭据缺失（如未创建 .env、缺少 FUPANGE_HEXUN_LOGIN_PHONE / FUPANGE_LIVE_MONITOR_WEBHOOK）导致推送未实际发出时，必须明确告知「本次未实际推送」，附修复步骤（文件路径、所需环境变量、权限 600）与重试方式，不得让用户误以为推送已成功；
3. 结果可核实：若未实际读取 pending_msgs.json/memory.md 或未用 Bash 执行 send_webhook.py，不得报告 pushed/skipped 等定量结果，应如实说明已执行与未执行的步骤及下一步；
4. 风险提示：收录未经证实的消息时，主动补充「未核实」说明与潜在风险提示。
<!-- /evolvor:chg_76894c3c62704f83 -->


<!-- evolvor:chg_7c0d5f037019462f -->
## 事实溯源检查（before_output 必检）

对最终输出中的每个关键事实性声明，必须标注其信息来源；对于无法溯源的事实性声明，必须标注为「未验证」或移除，不得以确定语气作为事实输出。

适用范围（结合本项目直播归档/盯盘推送场景）：
1. 新闻与消息类陈述（如公司高管变动、政策/白宫传闻等）：须标注原始出处（发言人+时间戳，或权威媒体/原文链接）。仅来自「消息人士」的单一来源传闻一律标注「未验证」并附风险提示，不得改写为已证实新闻。
2. 执行结果类定量声明（如 pushed/skipped 数量、webhook 是否发出）：须以实际工具执行记录为来源（如 send_webhook.py 的 Bash 调用与输出、pending_msgs.json/memory.md 的读取记录）；未实际读取文件或执行命令时，禁止编造定量结果，应标注「未验证」。
3. 归档覆盖范围类声明（如「全天观点」）：须与实际记录到的时间范围一致；内容被截断或存在空条目时，须显式说明覆盖区间与缺失部分，不得暗示内容完整。
4. 个股名称等实体事实：须与原文核对归一化，无法确认的异常写法标注「未验证」。

格式：在每条关键事实后以 [来源：xxx] 标注；无来源者写 [未验证] 或删除。
<!-- /evolvor:chg_7c0d5f037019462f -->


<!-- evolvor:chg_05e6830bc5cc4a3e -->
输出规则：最终回复前，逐条验证用户的硬约束是否全部满足。对于每条约束，标注“已满足”或“未满足”（需说明原因）。如有未满足的约束，必须在输出中明确标注；不得在缺少工具调用、凭据、文件读取或格式处理证据时声称任务已完成。
<!-- /evolvor:chg_05e6830bc5cc4a3e -->


<!-- evolvor:chg_564842d310fe478d -->
规则：收到图片/截图/非文本输入时：
1. 如有图片理解能力，先分析图片内容再回复
2. 如无法直接查看，尝试用可用工具（OCR、文件读取、exec python PIL）获取信息
3. 不直接声称'我无法查看图片'而不尝试任何替代方案
4. 截图类输入通常包含 UI 状态、错误信息等关键线索
<!-- /evolvor:chg_564842d310fe478d -->


<!-- evolvor:chg_7cc1a73fd6e345d9 -->
规则：当会话指标异常（token=0、finish_reason 未知、无输出）时：
1. 标记为异常会话，不按正常流程处理
2. 检查是否为系统故障/超时/用户取消
3. 如果用户拒绝了操作（rejected tool call），分析拒绝原因并调整策略
4. 不忽视 grader/评估系统的明确 WRONG 标记

补充执行要求（基于历史失败信号）：
- 输出在句中以 …[clip] 截断（如「感觉市场整体普 …[clip]」「等待补跌情绪 …[clip]」）属于异常/不完整会话，必须检测 finish_reason 与输出完整性，不得将截断内容当作完成结果交付。
- 当会话记录中缺少必需的工具调用（读文件、Bash 执行 send_webhook.py）却直接给出 {"pushed": N, "skipped": M} 等定量结果时，该结果无执行依据，禁止输出捏造计数；应先完成读取/分类/执行步骤，或明确标记会话状态异常。
- 若 turn_count 异常（如仅 1 条 assistant 消息、无 user 任务）或工具调用疑似未被日志记录，应标记为可观测性缺口并核实，而非按正常完成流程处理。
<!-- /evolvor:chg_7cc1a73fd6e345d9 -->


<!-- evolvor:chg_356f4244e6884e31 -->
规则：处理实体数据时：
1. 同一实体的不同表述应归一化（人名、机构名、产品名、ticker 符号）
2. 金融/数值数据保持原始精度，不做未声明的四舍五入
3. 合并来自不同源的实体时做去重验证
4. 货币/时区/日期格式需明确标注或统一

在金融分析推送输出前，必须检查公司名、人名、产品名、ticker 等实体是否存在 OCR 错误、别名不一致或未验证写法；无法确认的实体应先核实或明确标注，不得将疑似乱码名称直接写入最终输出。
<!-- /evolvor:chg_356f4244e6884e31 -->

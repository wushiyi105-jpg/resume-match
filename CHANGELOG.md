# Changelog

## 0.4.4 - 2026-12-16

- L3：README、`docs/AI_CAPABILITIES.md` 与助手页同步实际 8 步 Agent 预算（0.4.3 起；0.4.0–0.4.2 为 5 步），并加页面文案回归。
- L3：`doctor` 在非仓库目录运行时回退读取当前目录 `examples/resume-match-case.json`，支持隔离安装后的正式入口检查。
- L3：新增 `scripts/isolated_install_check.py` 与远端 `isolated-install` CI job：全新 venv `pip install .` 后从仓库外以正式 CLI 走完 `doctor → intake → agent → confirm → show → export → history`，记录解释器/依赖/命令/退出码/耗时/哈希，校验导出 0 CRLF 且与数据库逐字节一致。

## 0.4.3 - 2026-12-15

- L3：提示词明确 `probes` 条数尽量等于 `gaps` 条数、每条对应不同缺口并以问号结尾；`reasons` 每条必须逐字包含命中必备关键词或「N 年」/学历原文，不得只引用加分项。
- L3：CLI 的 `intake`、`run`/`agent` 成稿和 `export` 统一以 `newline="\n"` 写 UTF-8，Windows 不再把 LF 转成 CRLF，导出字节与 `markdown_sha256` 一致。
- L3：单步决策允许模型附带 `reason_note` 等无害元数据，只持久化 `action/tool/args/reason/output` 协议字段；缺字段仍拒绝。
- L3：单步预算从 5 提到 8，兼容真实模型把多个工具记录拼在一条回复、系统只执行首个对象时仍能在预算内完成终稿。
- L3：Agent 指令列出每个工具的精确参数（4 个无参工具必须传 `{}`，`experience_detail` 一次只传一个 `exp_id`），避免真实模型给无参工具塞 `job_id`/`candidate_id` 或传数组导致全部工具失败。
- L3：提示词要求 `summary` 或 `gaps` 逐字包含 `facts.problems` 的全部阻断 token，不能只写「学历与年限为阻断项」；终稿自检再次提示加分项不算必备锚点。
- L3：提示词明确 `checkpoints` 每条必须包含「确认/核实/核对/复核/验证/回访/致电/面谈」之一，不能只写「评估」。
- L3：每次 Agent 决策附上当前 `gap_keywords` 与 `hit_keywords` 自检清单，要求终稿的每条 probes/reasons 逐字锚定，减少真实模型临场遗漏。
- L3：代码围栏内 JSON 在去除围栏后再次去空白，兼容 `allow_trailing` 的首个对象解析。

## 0.4.2 - 2026-12-15

- L3：`agent` 单步决策兼容模型把多个工具/终稿记录拼在一个回复里的情况，只解析并执行首个 JSON 对象；其余推测步骤不执行，实际观察仍由工具逐次产生。
- L3：CLI `run`/`agent` 改为在输入校验通过后再创建 SQLite，缺参异常不再留下空数据库。
- 新增 `parse_envelope(..., allow_trailing=True)` 与缺参无空库回归测试。

## 0.4.1 - 2026-12-15

- RM-R1：确认前从原始 case 重建 draft/facts/gate，核对完整 facts 正文、原模型稿/模型稿摘要、编辑日志和 Markdown 字节；编辑保留 Agent 计划与原模型稿，记录逐字段 before/after 与前后摘要。
- RM-R2：模型配置改为每次实时逐字段解析，非空外部环境优先；停止全局环境注入；清空 Key 后不再续用旧 Bearer，也不删除显式外部 Key。
- RM-R3：新增 `tests/test_hardening.py` 与 `tests/test_evidence.py`，用 loopback 合成 HTTP 生成 15 个核心证据文件、manifest 和单字节篡改校验。

## 0.4.0 - 2026-12-12

- 阶段 C：新增 Agent 工具循环，7 个只读工具、5 步上限、tool-or-final、观察值 SHA 与确认重放。
- 新增 `run_agent_card` 与 `POST /agent/cards`；确认时重算计划摘要、逐工具重放并重跑 19 项门禁。
- 新增 BYOK 设置（`domain/ai_settings.py`）：单行 SQLite、nonce 封印、末四位掩码、Web/CLI 共用。
- 新增七页 Web（落地/工作台/详情/方法/助手/设置/可靠性）、静态资源与 9 张截图。
- CLI 新增 `agent` 与 `settings-show/set/clear/probe`，共 12 命令。
- 新增 `tests/test_agent.py` 9 例（总 106 例）；CI 新增 agent evidence artifact。

## 0.2.0 - 2026-12-11

- 阶段 B：接入运行时模型，产出「岗位经历证据对照卡」。
- 新增确定性硬匹配：必备/加分关键词命中、覆盖率、年限差、学历层级差、
  硬匹配分（0-100）、推荐结论与 8 类问题码。
- 新增七族 19 项门禁：结构、覆盖、数字照抄、证据原文、确认动作、追问指向、禁用话术。
- 新增 SQLite 多版本存储、修订重跑门禁、确认前摘要复核与篡改拦截。
- CLI 扩展到 8 命令，Web 扩展到 11 端点并新增工作台与对照卡详情页。
- 合成样例换成可算分的 JD + 候选人 + 5 条经历；合成 HTTP 证据纳入 CI 双版本比对。

## 0.1.0 - 2026-12-10

- 阶段 A 原创骨架、输入样例、契约测试与基础 CI。

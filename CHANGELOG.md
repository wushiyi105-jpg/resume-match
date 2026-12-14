# Changelog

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

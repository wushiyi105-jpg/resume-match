# 构建状态

- 阶段：C 阶段 C 完成（Agent 工具循环、BYOK、七页 UI、截图与 85 分自检）
- 建仓时间：2026-12-10T01:12:32+08:00
- 版本：0.4.4
- 基础模型闭环：已完成（合成 HTTP 单请求 `model_validated`，19 项门禁全过）
- 最终自检：已完成（3.10/3.12 双版本 CI，详见 L3 交付报告）
- 当前可运行：CLI 12 命令、Web 七页 + 旧端点、Agent 7 工具、SQLite 多版本存储、修订与确认
- L3 真实验证：0.4.4 同步文档/助手页 8 步预算（代码自 0.4.3 起为 8 步），`doctor` 在仓库外安装时回退读取当前目录 `examples/resume-match-case.json`；新增隔离安装 CI 检查（全新 venv `pip install .` → 正式 CLI doctor/intake/agent/confirm/show/export/history）；真实 DeepSeek T1/T2 证据见 `reviews/next40-l3-20261215/projects/resume-match/`
- 已知边界：样例为合成数据；未接真实简历与真实 JD；真实模型仅验证 `deepseek-flash`，未验证 `deepseek-v4-pro`

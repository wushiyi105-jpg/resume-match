# 页面清单

| # | 路径 | 页面 | 内容 | 截图 |
| --- | --- | --- | --- | --- |
| 1 | `/` | 落地 | 定位、19 项门禁说明、已有对照卡列表 | `01-landing.png` |
| 2 | `/workbench` | 工作台 | 案例 JSON、载入样例、运行模型、计数与阻断结果 | `02-workbench.png` |
| 3 | `/reviews/{id}` | 对照详情 | 摘要、必备/加分命中、硬匹配分、证据行、匹配理由、缺口、追问、四层摘要、确认 | `03-detail.png` |
| 4 | `/method` | 方法 | 硬条件、关键词计分、年限/学历门槛、阻断/提醒 | `04-method.png` |
| 5 | `/assistant` | 模型助手 | 7 个工具说明与 tool-or-final 协议 | `05-assistant.png` |
| 6 | `/settings` | 设置 | BYOK 地址/模型/Key、掩码状态、试连通、清除 | `06-settings.png` |
| 7 | `/about` | 可靠性 | 门禁、摘要、确认重放与边界 | `07-about.png` |

响应式：`08-landing-390.png`、`09-method-390.png` 为 390 宽移动视口，无横向滚动。

截图来源：`.tmp/rm_seed.py` 用合成 HTTP 生成 `RM-D9487A025255` 写入 `.tmp/rm-shot.sqlite3`，
uvicorn 35749 + Edge 截图。所有候选人、岗位与经历均为合成占位，不含真实简历。

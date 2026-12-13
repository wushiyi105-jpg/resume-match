# 简历对照

B 端筛人，非 C 端改简历。本仓从「HR/招聘」场景的独立任务出发：给一份岗位 JD 和一位候选人的经历，
先由程序算清关键词、年限、学历的硬匹配分，再由运行时模型在给定经历里挑选证据、写匹配理由、
写缺口与面试追问，产出「岗位经历证据对照卡」。

不做选人聊天助手，不做简历改写工具，也不替 HR 下录用决定。

## 当前阶段

阶段 C：七页 Web、运行时 Agent 工具循环、BYOK 设置、确认重放与 19 项门禁全部就绪。
`POST /agent/cards` / `python -m resume_match agent` 会先调用模型选择只读工具取证（总览、关键词、
经历、缺口、来源），再输出六键结论；`POST /cards` / `run` 保留同步单请求路径。无模型配置、超时、
非 2xx、坏 JSON、越权引用都会显式失败，不会伪造成功。

## 核心模型任务

> 结合岗位与经历证据选择匹配理由及需追问差距

正式产物：岗位经历证据对照卡

分工是硬的：

- 程序算：必备/加分关键词命中、覆盖率、年限差、学历层级差、硬匹配分（0-100，1 位小数）、
  推荐结论（推荐/待定/不推荐）、证据归属（哪个关键词出自哪条经历）、问题码（阻断/提醒）。
- 模型写：综述、逐条证据行（关键词 + 经历编号 + 原文引文）、匹配理由、缺口清单、面试追问、
  待确认事项。分数、结论、命中数必须逐字照抄，引文必须是经历原文的连续子串，改写即失败。

## 硬事实与来源

关键词命中按「技能标签或经历描述里出现该关键词」判定；年限差 = 候选人年限 − 岗位最低年限；
学历按 高中 < 大专 < 本科 < 硕士 < 博士 比较层级；覆盖率低于 75% 或年限、学历不达标即判阻断。
样例为合成数据（虚构公司与院校），只用于契约与合成 HTTP 冒烟，不代表真实业务记录。

## 快速开始

```bash
python -m venv .venv
. .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# 1. 只校验输入，写草稿
python -m resume_match intake --input examples/resume-match-case.json --out draft.json

# 2. 配置模型端点后跑正式对照卡（可用 settings-set 写入 BYOK，免环境变量）
export LLM_BASE_URL=https://your-endpoint/v1
export LLM_MODEL=your-model
export LLM_API_KEY=...
python -m resume_match run --input examples/resume-match-case.json --sheet card.md

# 2b. 让模型先读工具再出结论（推荐）
python -m resume_match agent --input examples/resume-match-case.json --sheet card.md

# 3. Web 工作台
uvicorn resume_match.iface.web:app --reload
```

CLI 共 12 个命令：`intake` / `run` / `agent` / `show` / `export` / `revise` / `confirm` / `history` /
`doctor` / `settings-show` / `settings-set` / `settings-clear`（另有 `settings-probe`）。
退出码：2 输入无效、3 模型未配置、4 模型输出不合法、5 门禁未通过。

Web 端点：七页 `/`、`/workbench`、`/reviews/{id}`、`/method`、`/assistant`、`/settings`、`/about`，
以及 `POST /intake`、`POST /cards`、`GET /cards`、`GET /cards/{id}`、`GET /cards/{id}/card`、
`GET /cards/{id}/sheet`、`POST /cards/{id}/edits`、`POST /cards/{id}/confirm`、`POST /agent/cards`、
`GET|POST|DELETE /api/settings`、`POST /api/settings/probe`、`GET /sample`、`GET /healthz`。
Agent 工具共 7 个、单次最多 5 步：`resume_overview`、`job_detail`、`candidate_detail`、
`keyword_detail`、`experience_detail`、`gap_detail`、`source_lookup`。

## 19 项门禁

| 族 | 项 | 说明 |
| --- | --- | --- |
| G1 结构 | 6 | 综述长度、证据行、理由、缺口、追问、待确认的键与长度 |
| G2 覆盖 | 3 | 阻断问题全覆盖、命中必备项都有证据行、未命中必备项进缺口 |
| G3 数字 | 3 | 命中数、硬匹配分与结论、年限与学历逐字照抄 |
| G4 证据 | 3 | 关键词真实、经历编号属于该关键词、引文为原文子串 |
| G5 可执行 | 1 | 待确认事项含确认动作 |
| G6 指向 | 2 | 追问指向缺口关键词、理由有事实锚点 |
| G7 禁用 | 1 | 不得出现保证录用、包过、百分百匹配等话术 |

## 数据与存储

SQLite 表 `cards`，按 `case_id + input_sha256` 递增版本；校验和覆盖输入、事实、模型输出与门禁结果，
确认时重算，篡改会被拦截。数据库路径由 `RESUME_MATCH_DB` 指定，默认 `build/resume-match.sqlite3`。

## 目录

```text
resume_match/
  domain/
    spec.py     产物名、权重、阈值、问题码、长度上限、禁用话术
    facts.py    关键词命中、年限/学历比较、打分、问题码、证据归属
    model.py    运行时模型客户端与输出解析
    gate.py     七族 19 项门禁
    render.py   8 节 Markdown 成稿
    store.py    SQLite 多版本存储
    engine.py   校验、调用、门禁、落库、修订、确认
  iface/        Typer CLI / FastAPI Web
  templates/    工作台与对照卡详情
examples/       合成输入
tests/          契约、事实、模型、门禁、端到端
docs/           商用标准、AI 能力边界、构建状态
```

## 开发边界

- Python 3.10+；依赖用途与运行/开发区分见 `pyproject.toml`。
- 不在仓库内提交真实 Key；`.env.example` 仅列变量名。
- 合成 HTTP 端点用于跑通真实模型路径；真实模型效果另行记录。
- 商用标准全文见 `docs/PRODUCT_STANDARD.md`，能力边界见 `docs/AI_CAPABILITIES.md`。

## 作者

Lucian Vale · GitHub @wushiyi105-jpg · LoretaKlohs@outlook.com

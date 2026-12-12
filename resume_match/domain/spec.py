"""Fixed vocabulary, weights and gate metadata for resume_match."""

from __future__ import annotations

ARTIFACT_KIND = "岗位经历证据对照卡"
MODEL_TASK = "结合岗位与经历证据选择匹配理由及需追问差距"
DIFFERENCE = "B 端筛人，非 C 端改简历"

# 学历层级由低到高；层次差决定学历分与硬性门槛，模型不得改写。
EDU_LEVELS = ("高中", "大专", "本科", "硕士", "博士")

# 硬匹配分权重，合计 100 分；程序确定性计算，模型只能照抄。
MUST_WEIGHT = 50.0
NICE_WEIGHT = 15.0
YEARS_WEIGHT = 20.0
EDU_WEIGHT = 15.0

# 必备项覆盖率低于该值判为阻断；刚好达标的一侧留给模型解释。
MUST_FLOOR = 0.75
RECOMMEND_FLOOR = 78.0
CONSIDER_FLOOR = 60.0
STALE_DAYS = 90

VERDICTS = ("推荐", "待定", "不推荐")

# 问题码：程序先判定，模型必须逐条响应。
PROBLEMS: dict[str, dict[str, str]] = {
    "B-EDU": {
        "severity": "阻断",
        "basis": "候选人学历层级低于岗位最低学历要求",
        "require": "在对照卡中说明学历不达标并给出追问",
        "token": "学历不达标",
    },
    "B-YEARS": {
        "severity": "阻断",
        "basis": "候选人工作年限低于岗位最低年限",
        "require": "说明年限不达标",
        "token": "年限不达标",
    },
    "B-KEYWORD": {
        "severity": "阻断",
        "basis": "必备关键词覆盖率低于 75%",
        "require": "说明必备项缺口",
        "token": "必备项缺口",
    },
    "B-NO-EVIDENCE": {
        "severity": "阻断",
        "basis": "经历列表为空，任何关键词都无法核对原文",
        "require": "说明无可核对经历",
        "token": "无可核对经历",
    },
    "R-NICE": {
        "severity": "提醒",
        "basis": "存在未命中的加分关键词",
        "require": "提示加分项缺口",
        "token": "加分项缺口",
    },
    "R-YEARS-CLOSE": {
        "severity": "提醒",
        "basis": "工作年限刚好等于岗位要求，没有余量",
        "require": "提示年限刚达标",
        "token": "年限刚达标",
    },
    "R-QUANT": {
        "severity": "提醒",
        "basis": "存在没有任何数字的经历描述，证据强度偏弱",
        "require": "提示经历缺量化",
        "token": "经历缺量化",
    },
    "R-STALE": {
        "severity": "提醒",
        "basis": "岗位 JD 更新时间距评估日期超过 90 天",
        "require": "提示 JD 待更新",
        "token": "JD 待更新",
    },
}

LIMITS = {
    "summary_min": 120,
    "summary_max": 400,
    "evidence_min": 1,
    "evidence_max": 12,
    "quote_min": 10,
    "quote_max": 120,
    "reason_min": 2,
    "reason_max": 5,
    "reason_text_min": 30,
    "reason_text_max": 160,
    "gap_max": 8,
    "gap_text_min": 20,
    "gap_text_max": 120,
    "probe_min": 2,
    "probe_max": 4,
    "probe_text_min": 20,
    "probe_text_max": 100,
    "checkpoint_min": 2,
    "checkpoint_max": 4,
    "checkpoint_text_min": 12,
    "checkpoint_text_max": 80,
}

CONFIRM_WORDS = ("确认", "核实", "核对", "复核", "验证", "回访", "致电", "面谈")

FORBIDDEN_PHRASES = (
    "保证录用",
    "包过",
    "百分百匹配",
    "直接通过",
    "一定录用",
    "内定",
    "不看年限",
    "闭眼招",
)

OUTPUT_KEYS = ("summary", "evidence_rows", "reasons", "gaps", "probes", "checkpoints")
EVIDENCE_KEYS = ("keyword", "exp_id", "quote")
GAP_KEYS = ("keyword", "level", "detail")
GAP_LEVELS = ("必备", "加分")

GATE_CHECKS = 19
SCHEMA_VERSION = "0.2"

"""Build a gate-passing synthetic evidence card from deterministic facts."""

from __future__ import annotations

from typing import Any


def _quote(achievement: str, keyword: str) -> str:
    index = achievement.find(keyword)
    start = max(0, index - 12)
    return achievement[start : start + 40].strip()


def valid_output(facts: dict[str, Any]) -> dict[str, Any]:
    counts = facts["counts"]
    score = facts["score"]
    candidate = facts["candidate"]
    job = facts["job"]
    exp_map = {exp["exp_id"]: exp for exp in facts["experiences"]}
    hit_rows = [row for row in facts["must_rows"] if row["hit"]]
    evidence_rows = []
    for row in hit_rows:
        exp_id = row["evidence_ids"][0]
        evidence_rows.append(
            {
                "keyword": row["keyword"],
                "exp_id": exp_id,
                "quote": _quote(exp_map[exp_id]["achievement"], row["keyword"]),
            }
        )
    reasons = []
    for row in hit_rows[:2]:
        ids = "、".join(row["evidence_ids"])
        reasons.append(
            f"「{row['keyword']}」在 {ids} 中有可核对原文，能直接对应 JD 必备项，"
            "属于不需要额外假设的匹配证据。"
        )
    reasons.append(
        f"候选人 {candidate['years']} 年经验高于岗位 {job['min_years']} 年要求，"
        "且学历层级不低于门槛，硬条件没有触发阻断。"
    )
    gaps = []
    for row in facts["gaps"]:
        if row["level"] == "必备":
            detail = (
                f"经历中没有出现「{row['keyword']}」相关表述，无法核对是否具备该能力，"
                "需在面试中补充项目细节。"
            )
        else:
            detail = (
                f"未在经历中找到「{row['keyword']}」的落地记录，作为加分项不构成硬门槛，"
                "但会影响同等条件下的优先级。"
            )
        gaps.append({"keyword": row["keyword"], "level": row["level"], "detail": detail})
    probes = [
        f"能否补充一段使用「{row['keyword']}」的真实项目，并说明当时的口径与效果？"
        for row in facts["gaps"][:2]
    ]
    checkpoints = [
        "与用人经理确认必备项口径，避免把相近技能误判为命中。",
        "核实无数字的经历描述能否补充量化结果，再决定是否进入面试。",
        "面谈时复核候选人期望城市与岗位城市是否一致，避免入职后流失。",
    ]
    tokens = "、".join(problem["token"] for problem in facts["problems"])
    summary = (
        f"本次对照 {counts['must_total']} 项必备关键词与 {counts['nice_total']} 项加分关键词，"
        f"必备项 {counts['must_total']} 项命中 {counts['must_hit']} 项，"
        f"加分项 {counts['nice_total']} 项命中 {counts['nice_hit']} 项。"
        f"候选人 {candidate['years']} 年经验、{candidate['education']} 学历，"
        f"硬匹配分 {score['total']} 分，结论：{score['verdict']}。"
        "证据行全部取自经历原文，缺口与追问已逐条列出，"
        f"程序提示：{tokens}。"
        "建议按缺口优先级安排面试，最终录用决定仍由用人经理确认。"
    )
    return {
        "summary": summary,
        "evidence_rows": evidence_rows,
        "reasons": reasons,
        "gaps": gaps,
        "probes": probes,
        "checkpoints": checkpoints,
    }

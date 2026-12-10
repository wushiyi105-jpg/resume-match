"""Deterministic hard-match scoring, evidence indexing and problem detection."""
from __future__ import annotations

import re
from datetime import date
from typing import Any

from resume_match.domain.spec import (
    CONSIDER_FLOOR,
    EDU_LEVELS,
    EDU_WEIGHT,
    MUST_FLOOR,
    MUST_WEIGHT,
    NICE_WEIGHT,
    RECOMMEND_FLOOR,
    STALE_DAYS,
    YEARS_WEIGHT,
)

PERIOD = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class FactsError(ValueError):
    """Raised when the program cannot derive deterministic matching facts."""


def _require(mapping: Any, field: str, label: str) -> Any:
    if not isinstance(mapping, dict) or field not in mapping:
        raise FactsError(f"{label} must contain {field}")
    return mapping[field]


def _text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FactsError(f"{label} must be a non-empty string")
    return value.strip()


def _int(value: Any, label: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise FactsError(f"{label} must be an integer")
    if not low <= value <= high:
        raise FactsError(f"{label} must be between {low} and {high}")
    return value


def _str_list(value: Any, label: str, allow_empty: bool = False) -> list[str]:
    if not isinstance(value, list) or (not value and not allow_empty):
        raise FactsError(f"{label} must be a non-empty array")
    items = [_text(item, f"{label}[]") for item in value]
    if len(set(items)) != len(items):
        raise FactsError(f"{label} must not contain duplicates")
    return items


def _education(value: Any, label: str) -> str:
    level = _text(value, label)
    if level not in EDU_LEVELS:
        raise FactsError(f"{label} must be one of {list(EDU_LEVELS)}")
    return level


def _period(value: Any, label: str) -> str:
    text = _text(value, label)
    if text == "至今" or PERIOD.match(text):
        return text
    raise FactsError(f"{label} must be YYYY-MM or 至今")


def _job(raw: Any) -> dict[str, Any]:
    updated = _text(_require(raw, "updated_at", "job"), "job.updated_at")
    try:
        date.fromisoformat(updated)
    except ValueError as exc:
        raise FactsError("job.updated_at must be an ISO date") from exc
    return {
        "job_id": _text(_require(raw, "job_id", "job"), "job.job_id"),
        "title": _text(_require(raw, "title", "job"), "job.title"),
        "department": _text(_require(raw, "department", "job"), "job.department"),
        "city": _text(_require(raw, "city", "job"), "job.city"),
        "min_years": _int(_require(raw, "min_years", "job"), "job.min_years", 0, 50),
        "education": _education(_require(raw, "education", "job"), "job.education"),
        "headcount": _int(_require(raw, "headcount", "job"), "job.headcount", 1, 99),
        "must_have": _str_list(_require(raw, "must_have", "job"), "job.must_have"),
        "nice_to_have": _str_list(
            raw.get("nice_to_have", []), "job.nice_to_have", allow_empty=True
        ),
        "updated_at": updated,
    }


def _candidate(raw: Any) -> dict[str, Any]:
    return {
        "candidate_id": _text(_require(raw, "candidate_id", "candidate"), "candidate.id"),
        "name": _text(_require(raw, "name", "candidate"), "candidate.name"),
        "years": _int(_require(raw, "years", "candidate"), "candidate.years", 0, 50),
        "education": _education(
            _require(raw, "education", "candidate"), "candidate.education"
        ),
        "current_title": _text(
            _require(raw, "current_title", "candidate"), "candidate.current_title"
        ),
        "current_company": _text(
            _require(raw, "current_company", "candidate"), "candidate.current_company"
        ),
        "expected_city": _text(
            _require(raw, "expected_city", "candidate"), "candidate.expected_city"
        ),
    }


def _experience(raw: Any, index: int) -> dict[str, Any]:
    label = f"experiences[{index}]"
    if not isinstance(raw, dict):
        raise FactsError(f"{label} must be an object")
    return {
        "exp_id": _text(_require(raw, "exp_id", label), f"{label}.exp_id"),
        "company": _text(_require(raw, "company", label), f"{label}.company"),
        "title": _text(_require(raw, "title", label), f"{label}.title"),
        "start": _period(_require(raw, "start", label), f"{label}.start"),
        "end": _period(_require(raw, "end", label), f"{label}.end"),
        "skills": _str_list(
            _require(raw, "skills", label), f"{label}.skills", allow_empty=True
        ),
        "achievement": _text(_require(raw, "achievement", label), f"{label}.achievement"),
    }


def _hits(keywords: list[str], experiences: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for keyword in keywords:
        ids = [
            exp["exp_id"]
            for exp in experiences
            if keyword in exp["skills"] or keyword in exp["achievement"]
        ]
        rows.append({"keyword": keyword, "hit": bool(ids), "evidence_ids": ids})
    return rows


def _score(
    must_rows: list[dict[str, Any]],
    nice_rows: list[dict[str, Any]],
    job: dict[str, Any],
    candidate: dict[str, Any],
) -> dict[str, Any]:
    must_hit = sum(1 for row in must_rows if row["hit"])
    nice_hit = sum(1 for row in nice_rows if row["hit"])
    must_ratio = must_hit / len(must_rows) if must_rows else 0.0
    nice_ratio = nice_hit / len(nice_rows) if nice_rows else 0.0
    must_score = round(MUST_WEIGHT * must_ratio, 1)
    nice_score = round(NICE_WEIGHT * nice_ratio, 1)
    min_years = job["min_years"]
    if min_years == 0 or candidate["years"] >= min_years:
        years_score = YEARS_WEIGHT
    else:
        years_score = round(YEARS_WEIGHT * candidate["years"] / min_years, 1)
    edu_gap = EDU_LEVELS.index(candidate["education"]) - EDU_LEVELS.index(job["education"])
    if edu_gap >= 0:
        edu_score = EDU_WEIGHT
    elif edu_gap == -1:
        edu_score = 6.0
    else:
        edu_score = 0.0
    total = round(must_score + nice_score + years_score + edu_score, 1)
    missing_must = len(must_rows) - must_hit
    hard_fail = edu_gap < 0 or candidate["years"] < min_years or must_ratio < MUST_FLOOR
    if hard_fail:
        verdict = "不推荐"
    elif total >= RECOMMEND_FLOOR and missing_must == 0:
        verdict = "推荐"
    elif total >= CONSIDER_FLOOR:
        verdict = "待定"
    else:
        verdict = "不推荐"
    return {
        "must_score": must_score,
        "nice_score": nice_score,
        "years_score": years_score,
        "edu_score": edu_score,
        "total": total,
        "must_ratio": round(must_ratio, 4),
        "nice_ratio": round(nice_ratio, 4),
        "years_gap": candidate["years"] - min_years,
        "edu_gap": edu_gap,
        "verdict": verdict,
    }


def _problems(
    job: dict[str, Any],
    candidate: dict[str, Any],
    must_rows: list[dict[str, Any]],
    nice_rows: list[dict[str, Any]],
    experiences: list[dict[str, Any]],
    score: dict[str, Any],
    as_of: date,
) -> list[dict[str, str]]:
    problems: list[dict[str, str]] = []
    must_hit = sum(1 for row in must_rows if row["hit"])
    nice_missing = [row["keyword"] for row in nice_rows if not row["hit"]]
    if score["edu_gap"] < 0:
        problems.append(
            {
                "code": "B-EDU",
                "severity": "阻断",
                "anchor": "EDU",
                "detail": f"候选人学历 {candidate['education']} 低于岗位要求 {job['education']}",
                "basis": f"学历层级差为 {score['edu_gap']}",
                "token": "学历不达标",
            }
        )
    if candidate["years"] < job["min_years"]:
        problems.append(
            {
                "code": "B-YEARS",
                "severity": "阻断",
                "anchor": "YEARS",
                "detail": (
                    f"候选人 {candidate['years']} 年经验低于岗位要求 {job['min_years']} 年"
                ),
                "basis": f"年限差为 {score['years_gap']} 年",
                "token": "年限不达标",
            }
        )
    if not experiences:
        problems.append(
            {
                "code": "B-NO-EVIDENCE",
                "severity": "阻断",
                "anchor": "ALL",
                "detail": "经历列表为空，所有关键词都没有可核对原文",
                "basis": "对照卡要求每条命中都有原文证据",
                "token": "无可核对经历",
            }
        )
    elif score["must_ratio"] < MUST_FLOOR:
        problems.append(
            {
                "code": "B-KEYWORD",
                "severity": "阻断",
                "anchor": "MUST",
                "detail": (
                    f"必备项 {len(must_rows)} 项仅命中 {must_hit} 项，"
                    f"覆盖率 {round(score['must_ratio'] * 100)}%"
                ),
                "basis": "必备项覆盖率下限为 75%",
                "token": "必备项缺口",
            }
        )
    if nice_missing:
        problems.append(
            {
                "code": "R-NICE",
                "severity": "提醒",
                "anchor": "NICE",
                "detail": "未命中加分项：" + "、".join(nice_missing),
                "basis": "加分项不参与硬门槛，只影响优先级",
                "token": "加分项缺口",
            }
        )
    if candidate["years"] == job["min_years"]:
        problems.append(
            {
                "code": "R-YEARS-CLOSE",
                "severity": "提醒",
                "anchor": "YEARS",
                "detail": f"年限刚好等于岗位要求 {job['min_years']} 年，没有余量",
                "basis": "年限差为 0",
                "token": "年限刚达标",
            }
        )
    weak = [
        exp["exp_id"]
        for exp in experiences
        if not any(char.isdigit() for char in exp["achievement"])
    ]
    if weak:
        problems.append(
            {
                "code": "R-QUANT",
                "severity": "提醒",
                "anchor": ",".join(weak),
                "detail": f"{len(weak)} 条经历描述没有任何数字：" + "、".join(weak),
                "basis": "无数字描述难以核对贡献大小",
                "token": "经历缺量化",
            }
        )
    updated = date.fromisoformat(job["updated_at"])
    if (as_of - updated).days > STALE_DAYS:
        problems.append(
            {
                "code": "R-STALE",
                "severity": "提醒",
                "anchor": "JD",
                "detail": f"JD 更新于 {job['updated_at']}，距今 {(as_of - updated).days} 天",
                "basis": f"超过 {STALE_DAYS} 天视为待更新",
                "token": "JD 待更新",
            }
        )
    return problems


def build_facts(case: dict[str, Any]) -> dict[str, Any]:
    facts = case.get("facts")
    if not isinstance(facts, dict):
        raise FactsError("facts must be an object")
    as_of_raw = _text(_require(facts, "as_of", "facts"), "facts.as_of")
    try:
        as_of = date.fromisoformat(as_of_raw)
    except ValueError as exc:
        raise FactsError("facts.as_of must be an ISO date") from exc
    job = _job(_require(facts, "job", "facts"))
    candidate = _candidate(_require(facts, "candidate", "facts"))
    raw_experiences = _require(facts, "experiences", "facts")
    if not isinstance(raw_experiences, list) or len(raw_experiences) > 30:
        raise FactsError("facts.experiences must be an array of at most 30 items")
    experiences = [_experience(raw, index) for index, raw in enumerate(raw_experiences)]
    ids = [exp["exp_id"] for exp in experiences]
    if len(set(ids)) != len(ids):
        raise FactsError("exp_id must be unique")

    must_rows = _hits(job["must_have"], experiences)
    nice_rows = _hits(job["nice_to_have"], experiences)
    score = _score(must_rows, nice_rows, job, candidate)
    problems = _problems(job, candidate, must_rows, nice_rows, experiences, score, as_of)

    hit_keywords = {row["keyword"] for row in must_rows if row["hit"]}
    enriched: list[dict[str, Any]] = []
    for exp in experiences:
        found = sorted(
            keyword
            for keyword in hit_keywords
            if keyword in exp["skills"] or keyword in exp["achievement"]
        )
        quantified = any(char.isdigit() for char in exp["achievement"])
        enriched.append({**exp, "keywords_hit": found, "quantified": quantified})
    newest_first = sorted(enriched, key=lambda item: item["start"], reverse=True)
    newest_first.sort(key=lambda item: -len(item["keywords_hit"]))
    ranking = [item["exp_id"] for item in newest_first]

    gap_rows = [
        {"keyword": row["keyword"], "level": "必备", "evidence_ids": row["evidence_ids"]}
        for row in must_rows
        if not row["hit"]
    ] + [
        {"keyword": row["keyword"], "level": "加分", "evidence_ids": row["evidence_ids"]}
        for row in nice_rows
        if not row["hit"]
    ]
    by_code: dict[str, int] = {}
    for problem in problems:
        by_code[problem["code"]] = by_code.get(problem["code"], 0) + 1
    counts = {
        "must_total": len(must_rows),
        "must_hit": sum(1 for row in must_rows if row["hit"]),
        "must_missing": sum(1 for row in must_rows if not row["hit"]),
        "nice_total": len(nice_rows),
        "nice_hit": sum(1 for row in nice_rows if row["hit"]),
        "nice_missing": sum(1 for row in nice_rows if not row["hit"]),
        "experiences": len(enriched),
        "evidence_rows": sum(1 for row in must_rows if row["hit"]),
        "gaps": len(gap_rows),
        "problems": len(problems),
        "blocking": sum(1 for item in problems if item["severity"] == "阻断"),
        "reminders": sum(1 for item in problems if item["severity"] == "提醒"),
        "by_code": by_code,
    }
    return {
        "as_of": as_of.isoformat(),
        "job": job,
        "candidate": candidate,
        "must_rows": must_rows,
        "nice_rows": nice_rows,
        "experiences": enriched,
        "score": score,
        "gaps": gap_rows,
        "ranking": ranking,
        "problems": problems,
        "counts": counts,
    }

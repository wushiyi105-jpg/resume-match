"""Seven families of gates that verify the model evidence card against program facts."""
from __future__ import annotations

from typing import Any

from resume_match.domain.spec import (
    CONFIRM_WORDS,
    EVIDENCE_KEYS,
    FORBIDDEN_PHRASES,
    GAP_KEYS,
    GAP_LEVELS,
    LIMITS,
)


def _texts(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _check(checks: list[dict[str, Any]], cid: str, name: str, ok: bool, detail: str = "") -> None:
    checks.append({"id": cid, "name": name, "ok": bool(ok), "detail": detail})


def _experiences(facts: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {exp["exp_id"]: exp for exp in facts["experiences"]}


def _hit_keywords(facts: dict[str, Any]) -> dict[str, list[str]]:
    return {
        row["keyword"]: row["evidence_ids"] for row in facts["must_rows"] if row["hit"]
    }


def _missed_must(facts: dict[str, Any]) -> list[str]:
    return [row["keyword"] for row in facts["must_rows"] if not row["hit"]]


def check_output(output: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    counts = facts["counts"]
    score = facts["score"]
    candidate = facts["candidate"]
    summary = _texts(output.get("summary")).strip()
    evidence = output.get("evidence_rows") if isinstance(output.get("evidence_rows"), list) else []
    reasons = output.get("reasons") if isinstance(output.get("reasons"), list) else []
    gaps = output.get("gaps") if isinstance(output.get("gaps"), list) else []
    probes = output.get("probes") if isinstance(output.get("probes"), list) else []
    checkpoints = output.get("checkpoints") if isinstance(output.get("checkpoints"), list) else []

    # G1 structure
    _check(
        checks,
        "G1-1",
        "summary 长度",
        LIMITS["summary_min"] <= len(summary) <= LIMITS["summary_max"],
        f"len={len(summary)}",
    )
    evidence_ok = LIMITS["evidence_min"] <= len(evidence) <= LIMITS["evidence_max"]
    evidence_detail = f"items={len(evidence)}"
    for item in evidence:
        if not isinstance(item, dict) or set(item) != set(EVIDENCE_KEYS):
            evidence_ok = False
            evidence_detail = "bad evidence keys"
            break
        if not all(_texts(item.get(key)).strip() for key in EVIDENCE_KEYS):
            evidence_ok = False
            evidence_detail = "empty evidence field"
            break
        quote = _texts(item.get("quote")).strip()
        if not (LIMITS["quote_min"] <= len(quote) <= LIMITS["quote_max"]):
            evidence_ok = False
            evidence_detail = f"quote len={len(quote)}"
            break
    _check(checks, "G1-2", "evidence_rows 结构", evidence_ok, evidence_detail)
    reasons_ok = LIMITS["reason_min"] <= len(reasons) <= LIMITS["reason_max"]
    reasons_detail = f"items={len(reasons)}"
    for item in reasons:
        if not isinstance(item, str):
            reasons_ok = False
            reasons_detail = "non-string reason"
            break
        if not (LIMITS["reason_text_min"] <= len(item.strip()) <= LIMITS["reason_text_max"]):
            reasons_ok = False
            reasons_detail = f"reason len={len(item.strip())}"
            break
    _check(checks, "G1-3", "reasons 结构", reasons_ok, reasons_detail)
    gaps_ok = len(gaps) <= LIMITS["gap_max"]
    gaps_detail = f"items={len(gaps)}"
    for item in gaps:
        if not isinstance(item, dict) or set(item) != set(GAP_KEYS):
            gaps_ok = False
            gaps_detail = "bad gap keys"
            break
        if item.get("level") not in GAP_LEVELS:
            gaps_ok = False
            gaps_detail = f"bad level {item.get('level')}"
            break
        detail = _texts(item.get("detail")).strip()
        if not (LIMITS["gap_text_min"] <= len(detail) <= LIMITS["gap_text_max"]):
            gaps_ok = False
            gaps_detail = f"detail len={len(detail)}"
            break
        if not _texts(item.get("keyword")).strip():
            gaps_ok = False
            gaps_detail = "empty gap keyword"
            break
    _check(checks, "G1-4", "gaps 结构", gaps_ok, gaps_detail)
    probes_ok = LIMITS["probe_min"] <= len(probes) <= LIMITS["probe_max"]
    probes_detail = f"items={len(probes)}"
    for item in probes:
        if not isinstance(item, str):
            probes_ok = False
            probes_detail = "non-string probe"
            break
        text = item.strip()
        if not (LIMITS["probe_text_min"] <= len(text) <= LIMITS["probe_text_max"]):
            probes_ok = False
            probes_detail = f"probe len={len(text)}"
            break
        if not text.endswith("？") and not text.endswith("?"):
            probes_ok = False
            probes_detail = "probe must end with a question mark"
            break
    _check(checks, "G1-5", "probes 结构", probes_ok, probes_detail)
    _check(
        checks,
        "G1-6",
        "checkpoints 结构",
        LIMITS["checkpoint_min"] <= len(checkpoints) <= LIMITS["checkpoint_max"]
        and all(
            isinstance(item, str)
            and LIMITS["checkpoint_text_min"]
            <= len(item.strip())
            <= LIMITS["checkpoint_text_max"]
            for item in checkpoints
        ),
        f"items={len(checkpoints)}",
    )

    # G2 coverage
    gap_blob = " ".join(_texts(item.get("detail")) for item in gaps if isinstance(item, dict))
    probe_blob = " ".join(_texts(item) for item in probes)
    blob = summary + " " + gap_blob + " " + probe_blob
    missing_blocking = [
        problem["code"]
        for problem in facts["problems"]
        if problem["severity"] == "阻断" and problem["token"] not in blob
    ]
    _check(checks, "G2-1", "阻断问题全覆盖", not missing_blocking, ",".join(missing_blocking))
    hits = _hit_keywords(facts)
    evidence_keys = {
        _texts(item.get("keyword")).strip() for item in evidence if isinstance(item, dict)
    }
    missing_evidence = sorted(set(hits) - evidence_keys)
    _check(checks, "G2-2", "命中必备项都有证据行", not missing_evidence, ",".join(missing_evidence))
    gap_keys = {
        _texts(item.get("keyword")).strip() for item in gaps if isinstance(item, dict)
    }
    uncovered = sorted(set(_missed_must(facts)) - gap_keys)
    _check(checks, "G2-3", "未命中必备项进入缺口", not uncovered, ",".join(uncovered))

    # G3 numbers
    must_sentence = f"必备项 {counts['must_total']} 项命中 {counts['must_hit']} 项"
    nice_sentence = f"加分项 {counts['nice_total']} 项命中 {counts['nice_hit']} 项"
    _check(
        checks,
        "G3-1",
        "summary 命中数照抄",
        must_sentence in summary and nice_sentence in summary,
        f"expect {must_sentence} / {nice_sentence}",
    )
    score_sentence = f"硬匹配分 {score['total']} 分"
    verdict_sentence = f"结论：{score['verdict']}"
    _check(
        checks,
        "G3-2",
        "summary 分数与结论照抄",
        score_sentence in summary and verdict_sentence in summary,
        f"expect {score_sentence} / {verdict_sentence}",
    )
    years_sentence = f"{candidate['years']} 年"
    edu_sentence = candidate["education"]
    _check(
        checks,
        "G3-3",
        "summary 年限与学历照抄",
        years_sentence in summary and edu_sentence in summary,
        f"expect {years_sentence} / {edu_sentence}",
    )

    # G4 evidence fidelity
    row_map = _experiences(facts)
    stray = sorted(evidence_keys - set(hits))
    _check(checks, "G4-1", "证据关键词须为命中必备项", not stray, ",".join(stray))
    wrong_exp = []
    for item in evidence:
        if not isinstance(item, dict):
            continue
        keyword = _texts(item.get("keyword")).strip()
        if keyword in hits and _texts(item.get("exp_id")).strip() not in hits[keyword]:
            wrong_exp.append(f"{keyword}:{item.get('exp_id')}")
    _check(checks, "G4-2", "证据编号须属于该关键词", not wrong_exp, ",".join(wrong_exp))
    bad_quote = []
    for item in evidence:
        if not isinstance(item, dict):
            continue
        exp = row_map.get(_texts(item.get("exp_id")).strip())
        quote = _texts(item.get("quote")).strip()
        if exp is None or quote not in exp["achievement"]:
            bad_quote.append(_texts(item.get("exp_id")).strip() or "unknown")
    _check(checks, "G4-3", "引文须为经历原文", not bad_quote, ",".join(bad_quote))

    # G5 actionable
    confirm_bad = [
        str(index + 1)
        for index, item in enumerate(checkpoints)
        if isinstance(item, str) and not any(word in item for word in CONFIRM_WORDS)
    ]
    _check(checks, "G5-1", "待确认事项须含确认动作", not confirm_bad, ",".join(confirm_bad))

    # G6 targeting
    if gap_keys:
        probe_bad = [
            str(index + 1)
            for index, item in enumerate(probes)
            if not any(keyword in _texts(item) for keyword in gap_keys)
        ]
    else:
        probe_bad = []
    _check(checks, "G6-1", "追问须指向缺口关键词", not probe_bad, ",".join(probe_bad))
    reason_bad = []
    for index, item in enumerate(reasons):
        text = _texts(item)
        anchored = (
            any(keyword in text for keyword in hits)
            or years_sentence in text
            or edu_sentence in text
        )
        if not anchored:
            reason_bad.append(str(index + 1))
    _check(checks, "G6-2", "匹配理由须有事实锚点", not reason_bad, ",".join(reason_bad))

    # G7 forbidden
    forbid_blob = summary + " " + " ".join(
        _texts(item) for item in reasons + probes + checkpoints
    )
    hits_forbidden = [phrase for phrase in FORBIDDEN_PHRASES if phrase in forbid_blob]
    _check(checks, "G7-1", "禁用话术", not hits_forbidden, ",".join(hits_forbidden))

    failed = [item["id"] for item in checks if not item["ok"]]
    return {
        "passed": not failed,
        "checks": checks,
        "checks_count": len(checks),
        "failed": failed,
        "counts": {
            "evidence_rows": len(evidence),
            "reasons": len(reasons),
            "gaps": len(gaps),
            "probes": len(probes),
            "checkpoints": len(checkpoints),
            "blocking": counts["blocking"],
            "reminders": counts["reminders"],
        },
    }

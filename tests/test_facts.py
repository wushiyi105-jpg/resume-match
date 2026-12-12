"""Deterministic facts tests: keyword hits, scoring, gates and problem codes."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from resume_match.domain.facts import FactsError, build_facts
from tests.conftest import sample_case


def _rows(facts: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {row["keyword"]: row for row in facts["must_rows"]}


def _case() -> dict[str, Any]:
    return copy.deepcopy(sample_case())


def test_sample_counts() -> None:
    counts = build_facts(sample_case())["counts"]
    assert counts["must_total"] == 5
    assert counts["must_hit"] == 4
    assert counts["must_missing"] == 1
    assert counts["nice_total"] == 3
    assert counts["nice_hit"] == 1
    assert counts["nice_missing"] == 2
    assert counts["experiences"] == 5
    assert counts["evidence_rows"] == 4
    assert counts["gaps"] == 3


def test_must_have_evidence_ids() -> None:
    rows = _rows(build_facts(sample_case()))
    assert rows["SQL"]["evidence_ids"] == ["E01"]
    assert rows["Python"]["evidence_ids"] == ["E02"]
    assert rows["指标体系"]["evidence_ids"] == ["E03"]
    assert rows["供应链"]["evidence_ids"] == ["E01"]
    assert rows["数据可视化"]["hit"] is False
    assert rows["数据可视化"]["evidence_ids"] == []


def test_score_composition() -> None:
    score = build_facts(sample_case())["score"]
    assert score["must_score"] == 40.0
    assert score["nice_score"] == 5.0
    assert score["years_score"] == 20
    assert score["edu_score"] == 15.0
    assert score["total"] == 80.0
    assert score["verdict"] == "待定"
    assert score["years_gap"] == 1
    assert score["edu_gap"] == 0
    assert score["must_ratio"] == 0.8


def test_problems_codes_and_counts() -> None:
    facts = build_facts(sample_case())
    codes = [problem["code"] for problem in facts["problems"]]
    assert codes == ["R-NICE", "R-QUANT"]
    assert facts["counts"]["blocking"] == 0
    assert facts["counts"]["reminders"] == 2
    assert facts["counts"]["by_code"] == {"R-NICE": 1, "R-QUANT": 1}


def test_ranking_prefers_evidence_then_recency() -> None:
    facts = build_facts(sample_case())
    assert facts["ranking"] == ["E01", "E03", "E02", "E04", "E05"]


def test_gap_rows_cover_missing_items() -> None:
    gaps = build_facts(sample_case())["gaps"]
    assert [(row["keyword"], row["level"]) for row in gaps] == [
        ("数据可视化", "必备"),
        ("A/B 测试", "加分"),
        ("英文汇报", "加分"),
    ]


def test_education_below_requirement_blocks() -> None:
    case = _case()
    case["facts"]["candidate"]["education"] = "大专"
    facts = build_facts(case)
    assert facts["score"]["edu_score"] == 6.0
    assert facts["score"]["verdict"] == "不推荐"
    assert [problem["code"] for problem in facts["problems"]][0] == "B-EDU"


def test_years_below_requirement_blocks() -> None:
    case = _case()
    case["facts"]["candidate"]["years"] = 2
    facts = build_facts(case)
    assert facts["score"]["years_score"] == 13.3
    assert facts["score"]["verdict"] == "不推荐"
    assert "B-YEARS" in {problem["code"] for problem in facts["problems"]}


def test_keyword_coverage_below_floor_blocks() -> None:
    case = _case()
    case["facts"]["job"]["must_have"] = ["SQL", "Python", "数据可视化", "Rust"]
    facts = build_facts(case)
    assert facts["score"]["must_ratio"] == 0.5
    assert "B-KEYWORD" in {problem["code"] for problem in facts["problems"]}
    assert facts["score"]["verdict"] == "不推荐"


def test_empty_experiences_block() -> None:
    case = _case()
    case["facts"]["experiences"] = []
    facts = build_facts(case)
    assert facts["counts"]["must_hit"] == 0
    assert facts["counts"]["experiences"] == 0
    assert "B-NO-EVIDENCE" in {problem["code"] for problem in facts["problems"]}


def test_years_close_reminder() -> None:
    case = _case()
    case["facts"]["candidate"]["years"] = 3
    facts = build_facts(case)
    assert facts["score"]["years_gap"] == 0
    assert "R-YEARS-CLOSE" in {problem["code"] for problem in facts["problems"]}


def test_stale_jd_reminder() -> None:
    case = _case()
    case["facts"]["job"]["updated_at"] = "2026-06-01"
    facts = build_facts(case)
    assert "R-STALE" in {problem["code"] for problem in facts["problems"]}


def test_all_must_hit_recommends() -> None:
    case = _case()
    case["facts"]["experiences"][2]["skills"] = ["指标体系", "数据可视化"]
    facts = build_facts(case)
    assert facts["counts"]["must_hit"] == 5
    assert facts["score"]["total"] == 90.0
    assert facts["score"]["verdict"] == "推荐"


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda c: c["facts"]["job"].update({"min_years": 60}), "between"),
        (lambda c: c["facts"]["experiences"][1].update({"exp_id": "E01"}), "unique"),
        (lambda c: c["facts"]["job"].update({"education": "MBA"}), "must be one of"),
        (lambda c: c["facts"].pop("as_of"), "as_of"),
        (lambda c: c["facts"].update({"as_of": "2026/12/11"}), "ISO date"),
        (lambda c: c["facts"]["job"].update({"updated_at": "昨天"}), "ISO date"),
        (lambda c: c["facts"]["experiences"][0].update({"skills": "SQL"}), "array"),
        (lambda c: c["facts"]["experiences"][0].update({"start": "2023-13"}), "YYYY-MM"),
        (lambda c: c["facts"]["job"].update({"must_have": []}), "non-empty array"),
    ],
)
def test_validation_errors(mutate, message: str) -> None:
    case = _case()
    mutate(case)
    with pytest.raises(FactsError, match=message):
        build_facts(case)

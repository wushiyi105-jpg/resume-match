"""Gate tests: every one of the 19 checks must fail on a targeted mutation."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from resume_match.domain.facts import build_facts
from resume_match.domain.gate import check_output
from tests.conftest import sample_case
from tests.fixture_model import valid_output


def base() -> tuple[dict[str, Any], dict[str, Any]]:
    facts = build_facts(sample_case())
    return facts, valid_output(facts)


def blocking_base() -> tuple[dict[str, Any], dict[str, Any]]:
    case = copy.deepcopy(sample_case())
    case["facts"]["candidate"]["education"] = "大专"
    facts = build_facts(case)
    return facts, valid_output(facts)


def test_all_checks_pass_on_fixture() -> None:
    facts, output = base()
    gate = check_output(output, facts)
    assert gate["passed"] is True, gate["failed"]
    assert gate["checks_count"] == 19
    assert [item["id"] for item in gate["checks"]][:3] == ["G1-1", "G1-2", "G1-3"]


def test_g1_1_summary_length() -> None:
    facts, output = base()
    output["summary"] = "太短"
    assert "G1-1" in check_output(output, facts)["failed"]


def test_g1_2_evidence_structure() -> None:
    facts, output = base()
    output["evidence_rows"][0]["extra"] = 1
    assert "G1-2" in check_output(output, facts)["failed"]


def test_g1_3_reasons_structure() -> None:
    facts, output = base()
    output["reasons"] = output["reasons"][:1]
    assert "G1-3" in check_output(output, facts)["failed"]


def test_g1_4_gap_detail_length() -> None:
    facts, output = base()
    output["gaps"][0]["detail"] = "太短"
    assert "G1-4" in check_output(output, facts)["failed"]


def test_g1_5_probe_must_be_a_question() -> None:
    facts, output = base()
    output["probes"][0] = output["probes"][0].rstrip("？") + "。"
    assert "G1-5" in check_output(output, facts)["failed"]


def test_g1_6_checkpoints_structure() -> None:
    facts, output = base()
    output["checkpoints"] = output["checkpoints"][:1]
    assert "G1-6" in check_output(output, facts)["failed"]


def test_g2_1_blocking_issue_unanswered() -> None:
    facts, output = blocking_base()
    output["summary"] = output["summary"].replace("学历不达标", "")
    assert "G2-1" in check_output(output, facts)["failed"]


def test_g2_2_hit_keyword_without_evidence_row() -> None:
    facts, output = base()
    output["evidence_rows"] = output["evidence_rows"][1:]
    assert "G2-2" in check_output(output, facts)["failed"]


def test_g2_3_missing_must_not_in_gaps() -> None:
    facts, output = base()
    output["gaps"] = [item for item in output["gaps"] if item["keyword"] != "数据可视化"]
    assert "G2-3" in check_output(output, facts)["failed"]


def test_g3_1_hit_counts_mismatch() -> None:
    facts, output = base()
    output["summary"] = output["summary"].replace("命中 4 项", "命中 5 项", 1)
    assert "G3-1" in check_output(output, facts)["failed"]


def test_g3_2_score_or_verdict_mismatch() -> None:
    facts, output = base()
    output["summary"] = output["summary"].replace("硬匹配分 80.0 分", "硬匹配分 88.0 分")
    assert "G3-2" in check_output(output, facts)["failed"]
    facts, output = base()
    output["summary"] = output["summary"].replace("结论：待定", "结论：推荐")
    assert "G3-2" in check_output(output, facts)["failed"]


def test_g3_3_years_mismatch() -> None:
    facts, output = base()
    output["summary"] = output["summary"].replace("4 年经验", "5 年经验")
    assert "G3-3" in check_output(output, facts)["failed"]


def test_g4_1_unknown_keyword() -> None:
    facts, output = base()
    output["evidence_rows"][0]["keyword"] = "Rust"
    assert "G4-1" in check_output(output, facts)["failed"]


def test_g4_2_wrong_experience_id() -> None:
    facts, output = base()
    output["evidence_rows"][0]["exp_id"] = "E05"
    assert "G4-2" in check_output(output, facts)["failed"]


def test_g4_3_paraphrased_quote() -> None:
    facts, output = base()
    output["evidence_rows"][0]["quote"] = "把库存数据做了更完整的可视化呈现"
    assert "G4-3" in check_output(output, facts)["failed"]


def test_g5_1_checkpoint_without_action() -> None:
    facts, output = base()
    output["checkpoints"][0] = "关注后续面试安排与流程进展"
    assert "G5-1" in check_output(output, facts)["failed"]


def test_g6_1_probe_not_targeting_gap() -> None:
    facts, output = base()
    output["probes"][0] = "能否介绍一下你在数据治理方面的整体经验与思考？"
    assert "G6-1" in check_output(output, facts)["failed"]


def test_g6_2_reason_without_anchor() -> None:
    facts, output = base()
    output["reasons"][0] = "整体经历与岗位匹配度较好，建议进入下一轮面试进一步了解。"
    assert "G6-2" in check_output(output, facts)["failed"]


def test_g7_1_forbidden_phrase() -> None:
    facts, output = base()
    output["reasons"][0] = output["reasons"][0] + "保证录用"
    assert "G7-1" in check_output(output, facts)["failed"]


@pytest.mark.parametrize(
    "check_id",
    [
        "G1-1",
        "G1-2",
        "G1-3",
        "G1-4",
        "G1-5",
        "G1-6",
        "G2-1",
        "G2-2",
        "G2-3",
        "G3-1",
        "G3-2",
        "G3-3",
        "G4-1",
        "G4-2",
        "G4-3",
        "G5-1",
        "G6-1",
        "G6-2",
        "G7-1",
    ],
)
def test_gate_ids_are_unique_and_stable(check_id: str) -> None:
    facts, output = base()
    ids = [item["id"] for item in check_output(output, facts)["checks"]]
    assert ids.count(check_id) == 1

"""Stage-A contract tests for resume_match."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from resume_match.domain.engine import CaseValidationError, build_draft, canonical_digest
from resume_match.iface.cli import app
from resume_match.iface.web import app as web_app

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = ROOT / "examples" / "resume-match-case.json"
runner = CliRunner()
client = TestClient(web_app)


def sample() -> dict[str, Any]:
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def test_sample_is_synthetic_and_complete() -> None:
    case = sample()
    assert case["case_id"] == "resume-match-synthetic-001"
    assert case["facts"]["synthetic"] is True
    assert len(case["facts"]["experiences"]) == 5
    assert case["sources"]


def test_draft_is_model_pending_and_keeps_source_refs() -> None:
    draft = build_draft(sample())
    assert draft["status"] == "model_pending"
    assert draft["artifact_kind"] == "岗位经历证据对照卡"
    assert draft["source_refs"]
    assert len(draft["input_sha256"]) == 64


def test_draft_carries_hard_fact_summary() -> None:
    summary = build_draft(sample())["hard_fact_summary"]
    assert summary["must_total"] == 5
    assert summary["must_hit"] == 4
    assert summary["score"] == 80.0
    assert summary["verdict"] == "待定"
    assert summary["experiences"] == 5


def test_missing_sources_is_rejected() -> None:
    case = sample()
    case["sources"] = []
    try:
        build_draft(case)
    except CaseValidationError as exc:
        assert "sources" in str(exc)
    else:
        raise AssertionError("empty sources must be rejected")


def test_digest_is_stable() -> None:
    case = sample()
    assert canonical_digest(case) == canonical_digest(sample())


def test_cli_writes_draft(tmp_path: Path) -> None:
    out = tmp_path / "draft.json"
    result = runner.invoke(app, ["intake", "--input", str(SAMPLE_PATH), "--out", str(out)])
    assert result.exit_code == 0, result.output
    assert json.loads(out.read_text(encoding="utf-8"))["status"] == "model_pending"


def test_web_intake_rejects_empty_sources() -> None:
    case = sample()
    case["sources"] = []
    response = client.post("/intake", json=case)
    assert response.status_code == 422
    assert "sources" in response.json()["detail"]

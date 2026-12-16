"""Agent tool-or-final, replay, BYOK and multi-page UI tests."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from resume_match.domain.ai_settings import (
    apply_env,
    effective_config,
    save_settings,
    seal,
    settings_view,
    unseal,
)
from resume_match.domain.engine import TamperError, confirm_card, run_agent_card
from resume_match.domain.facts import build_facts
from resume_match.domain.model import HttpTransport, ModelConfig
from resume_match.domain.plan import PlanError
from resume_match.domain.plan import run_agent_plan as plan_steps
from resume_match.domain.store import Store
from resume_match.domain.tools import ToolArgumentError, ToolRegistry
from resume_match.iface.web import app
from tests.conftest import sample_case
from tests.fixture_model import valid_output


def _config(base: str) -> ModelConfig:
    return ModelConfig(base_url=base, model="synthetic", api_key="synthetic-key")


def _refs(case):
    return [
        {"name": item["name"].strip(), "version": item["version"].strip()}
        for item in case["sources"]
    ]


def test_tools_are_disjoint_and_reject_unknown():
    case = sample_case()
    reg = ToolRegistry(build_facts(case), _refs(case))
    assert len(reg.describe()) == 7
    with pytest.raises(ToolArgumentError):
        reg.call("experience_detail", {"exp_id": "NOPE"})
    with pytest.raises(ToolArgumentError):
        reg.call("keyword_detail", {"keyword": "不存在"})
    with pytest.raises(ToolArgumentError):
        reg.call("resume_overview", {"extra": 1})


def test_unknown_tool_aborts_plan():
    case = sample_case()

    def decide(state, trace):
        return {"action": "tool", "tool": "drop_table", "args": {}, "reason": "probe"}

    with pytest.raises(PlanError):
        plan_steps(build_facts(case), _refs(case), decide)


def test_final_before_any_tool_aborts_plan():
    case = sample_case()
    facts = build_facts(case)

    def decide(state, trace):
        return {"action": "final", "output": valid_output(facts), "reason": "直接给答案"}

    with pytest.raises(PlanError):
        plan_steps(facts, _refs(case), decide)


def test_agent_requires_two_distinct_tools():
    case = sample_case()
    facts = build_facts(case)
    calls = {"n": 0}

    def decide(state, trace):
        calls["n"] += 1
        if calls["n"] <= 2:
            return {"action": "tool", "tool": "resume_overview", "args": {}, "reason": "总览"}
        return {"action": "final", "output": valid_output(facts), "reason": "结论"}

    with pytest.raises(PlanError):
        run_agent_card(case, decide=decide, store=Store(":memory:"))


def test_agent_http_happy_path_and_plan_digest(model_state, model_server, tmp_path):
    case = sample_case()
    output = valid_output(build_facts(case))
    model_state.enqueue(
        {
            "action": "tool",
            "tool": "resume_overview",
            "args": {},
            "reason": "先看总览",
            "reason_note": "允许模型附带无害元数据",
        }
    )
    model_state.enqueue(
        {
            "action": "tool",
            "tool": "keyword_detail",
            "args": {"keyword": "SQL"},
            "reason": "看必备命中",
        }
    )
    model_state.enqueue(
        {"action": "final", "output": output, "reason": "组织理由", "debug": "ignored"}
    )
    db = tmp_path / "agent.sqlite3"
    result = run_agent_card(case, transport=HttpTransport(_config(model_server)), store=Store(db))
    plan = result["record"]["payload"]["plan"]
    assert plan["tool_calls"] == 2
    assert plan["step_count"] == 3
    assert plan["tools"] == ["resume_overview", "keyword_detail"]
    assert result["digests"]["plan_sha256"]
    assert result["http_requests"] == 3
    confirmed = confirm_card(result["digests"]["review_id"], store=Store(db))
    assert confirmed["status"] == "confirmed"


def test_confirm_replays_tools_and_rejects_tamper(model_state, model_server, tmp_path):
    case = sample_case()
    output = valid_output(build_facts(case))
    model_state.enqueue({"action": "tool", "tool": "gap_detail", "args": {}, "reason": "看缺口"})
    model_state.enqueue(
        {
            "action": "tool",
            "tool": "experience_detail",
            "args": {"exp_id": "E01"},
            "reason": "看原文",
        }
    )
    model_state.enqueue({"action": "final", "output": output, "reason": "成稿"})
    db = tmp_path / "tamper.sqlite3"
    result = run_agent_card(case, transport=HttpTransport(_config(model_server)), store=Store(db))
    record = Store(db).get(result["digests"]["review_id"])
    assert record is not None
    record["payload"]["plan"]["trace"][0]["observation_sha256"] = "0" * 64
    Store(db).upsert(record, record["markdown"], record["edits"])
    with pytest.raises(TamperError):
        confirm_card(result["digests"]["review_id"], store=Store(db))


def test_byok_seal_save_and_effective_config(tmp_path, monkeypatch):
    monkeypatch.setenv("RESUME_MATCH_DB", str(tmp_path / "settings.sqlite3"))
    monkeypatch.setenv("RESUME_MATCH_SETTINGS_SECRET", "unit-test-secret")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    token = seal("sk-unit-12345678")
    assert unseal(token) == "sk-unit-12345678"
    view = save_settings("https://api.example.com/v1", "glm-4.6", "sk-unit-12345678")
    assert view["key_masked"].endswith("5678")
    assert "sk-unit" not in json.dumps(settings_view(), ensure_ascii=False)
    config = effective_config()
    assert config.base_url == "https://api.example.com/v1"
    assert config.model == "glm-4.6"
    assert config.api_key == "sk-unit-12345678"
    import os

    apply_env()
    assert "LLM_API_KEY" not in os.environ


def test_seven_pages_and_static(tmp_path, monkeypatch):
    monkeypatch.setenv("RESUME_MATCH_DB", str(tmp_path / "web.sqlite3"))
    client = TestClient(app)
    for path in ("/", "/workbench", "/method", "/assistant", "/settings", "/about"):
        response = client.get(path)
        assert response.status_code == 200, path
    assistant = client.get("/assistant").text
    assert "最多 8 步" in assistant
    assert "最多 5 步" not in assistant
    assert client.get("/static/app.css").status_code == 200
    assert client.get("/healthz").json()["status"] == "ok"


def test_agent_endpoint_maps_model_errors(tmp_path, monkeypatch):
    monkeypatch.setenv("RESUME_MATCH_DB", str(tmp_path / "web2.sqlite3"))
    client = TestClient(app)
    response = client.post("/agent/cards", json=sample_case())
    assert response.status_code in (409, 503)
    assert "detail" in response.json()


def test_detail_and_confirm_routes(model_state, model_server, tmp_path, monkeypatch):
    monkeypatch.setenv("RESUME_MATCH_DB", str(tmp_path / "web3.sqlite3"))
    case = sample_case()
    output = valid_output(build_facts(case))
    model_state.enqueue(
        {"action": "tool", "tool": "candidate_detail", "args": {}, "reason": "看候选人"}
    )
    model_state.enqueue({"action": "tool", "tool": "job_detail", "args": {}, "reason": "看岗位"})
    model_state.enqueue({"action": "final", "output": output, "reason": "成稿"})
    result = run_agent_card(case, transport=HttpTransport(_config(model_server)), store=Store())
    client = TestClient(app)
    assert client.get(f"/reviews/{result['digests']['review_id']}").status_code == 200
    assert "证据行" in client.get(f"/reviews/{result['digests']['review_id']}").text
    confirmed = client.post(
        f"/reviews/{result['digests']['review_id']}/confirm", follow_redirects=False
    )
    assert confirmed.status_code == 303

"""Isolated-install CLI evidence: installed package -> agent -> confirm/show/export/history."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import resume_match
from resume_match.domain.facts import build_facts

ROOT = Path(__file__).resolve().parents[1]
REVIEW_RE = re.compile(r"RM-[0-9A-F]{12}")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _quote(achievement: str, keyword: str) -> str:
    index = achievement.find(keyword)
    start = max(0, index - 12)
    return achievement[start : start + 40].strip()


def _fixture_output(facts: dict[str, Any]) -> dict[str, Any]:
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


def _build_steps(case: dict[str, Any]) -> list[dict[str, Any]]:
    output = _fixture_output(build_facts(case))
    return [
        {"action": "tool", "tool": "resume_overview", "args": {}, "reason": "先看总览"},
        {
            "action": "tool",
            "tool": "keyword_detail",
            "args": {"keyword": "SQL"},
            "reason": "看必备命中",
        },
        {"action": "tool", "tool": "gap_detail", "args": {}, "reason": "看缺口"},
        {"action": "final", "output": output, "reason": "组织匹配理由与追问"},
    ]


class _ModelHandler(BaseHTTPRequestHandler):
    steps: list[dict[str, Any]] = []
    counter: dict[str, int] = {"n": 0}

    def do_POST(self) -> None:  # noqa: N802
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        index = min(self.counter["n"], len(self.steps) - 1)
        self.counter["n"] += 1
        content = json.dumps(self.steps[index], ensure_ascii=False)
        body = json.dumps(
            {"choices": [{"message": {"content": content}}]}, ensure_ascii=False
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: object) -> None:
        return


def _run(
    step: str,
    argv: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout: int = 60,
) -> tuple[dict[str, Any], subprocess.CompletedProcess[str]]:
    start = time.perf_counter()
    proc = subprocess.run(
        argv,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    elapsed = round((time.perf_counter() - start) * 1000, 1)
    record = {
        "step": step,
        "argv": argv,
        "cwd": str(cwd),
        "exit_code": proc.returncode,
        "duration_ms": elapsed,
        "stdout_bytes": len(proc.stdout.encode("utf-8")),
        "stdout_sha256": _sha(proc.stdout.encode("utf-8")),
        "stderr_bytes": len(proc.stderr.encode("utf-8")),
        "stderr_sha256": _sha(proc.stderr.encode("utf-8")),
        "stdout_head": proc.stdout[:800],
        "stderr_head": proc.stderr[:400],
    }
    return record, proc


def main() -> int:
    started = time.perf_counter()
    repo = ROOT.resolve()
    workdir = Path(tempfile.mkdtemp(prefix="resume-match-isolated-"))
    sample_dir = workdir / "examples"
    sample_dir.mkdir(parents=True)
    sample = sample_dir / "resume-match-case.json"
    shutil.copyfile(repo / "examples" / "resume-match-case.json", sample)
    case = json.loads(sample.read_text(encoding="utf-8"))
    _ModelHandler.steps = _build_steps(case)
    _ModelHandler.counter = {"n": 0}
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ModelHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"

    cli = Path(sys.executable).with_name("resume_match")
    if not cli.exists():
        found = shutil.which("resume_match")
        cli = Path(found) if found else cli
    if not cli.is_file():
        print("resume_match console script not found", file=sys.stderr)
        return 2

    db = workdir / "cards.sqlite3"
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    for key in list(env):
        if key.startswith("LLM_") or key.startswith("RESUME_MATCH_"):
            env.pop(key, None)
    env.update(
        {
            "RESUME_MATCH_DB": str(db),
            "RESUME_MATCH_SETTINGS_SECRET": "synthetic-isolated-check",
            "LLM_BASE_URL": base_url,
            "LLM_API_KEY": "synthetic-key",
            "LLM_MODEL": "synthetic-model",
            "LLM_TIMEOUT_SECONDS": "30",
        }
    )
    commands: list[dict[str, Any]] = []
    review_id = ""
    try:
        doctor_rec, doctor = _run("doctor", [str(cli), "doctor"], cwd=workdir, env=env)
        commands.append(doctor_rec)
        intake_rec, intake = _run(
            "intake",
            [str(cli), "intake", "--input", str(sample), "--out", str(workdir / "draft.json")],
            cwd=workdir,
            env=env,
        )
        commands.append(intake_rec)
        agent_sheet = workdir / "agent-card.md"
        agent_rec, agent = _run(
            "agent",
            [str(cli), "agent", "--input", str(sample), "--sheet", str(agent_sheet)],
            cwd=workdir,
            env=env,
        )
        commands.append(agent_rec)
        match = REVIEW_RE.search(agent.stdout)
        review_id = match.group(0) if match else ""
        confirm_rec, confirm = _run(
            "confirm", [str(cli), "confirm", review_id], cwd=workdir, env=env
        )
        commands.append(confirm_rec)
        show_rec, show = _run("show", [str(cli), "show", review_id], cwd=workdir, env=env)
        commands.append(show_rec)
        export_path = workdir / "export.md"
        export_rec, export = _run(
            "export",
            [str(cli), "export", review_id, "--out", str(export_path)],
            cwd=workdir,
            env=env,
        )
        commands.append(export_rec)
        history_rec, history = _run("history", [str(cli), "history"], cwd=workdir, env=env)
        commands.append(history_rec)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    export_bytes = export_path.read_bytes() if export_path.exists() else b""
    export_text = export_bytes.decode("utf-8", errors="replace")
    agent_sheet_bytes = agent_sheet.read_bytes() if agent_sheet.exists() else b""
    draft = json.loads((workdir / "draft.json").read_text(encoding="utf-8"))
    stored_markdown = ""
    db_status = ""
    stored_markdown_sha256 = ""
    if db.exists():
        conn = sqlite3.connect(db)
        row = conn.execute(
            "SELECT status, markdown, payload FROM cards WHERE review_id = ?", (review_id,)
        ).fetchone()
        conn.close()
        if row:
            db_status, stored_markdown, payload_raw = row[0], row[1], row[2]
            stored_markdown_sha256 = json.loads(payload_raw).get("digests", {}).get(
                "markdown_sha256", ""
            )

    module_file = Path(resume_match.__file__).resolve()
    module_text = str(module_file)
    editable = module_text.startswith(str(repo)) or "site-packages" not in module_text
    dist = importlib.metadata.distribution("resume_match")
    try:
        direct_url = dist.read_text("direct_url.json") or ""
    except (FileNotFoundError, OSError):
        direct_url = ""
    freeze = subprocess.run(
        [sys.executable, "-m", "pip", "freeze"],
        cwd=str(workdir),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    checks = {
        "console_script_found": True,
        "installed_outside_repo": not editable,
        "package_version_0_4_4": resume_match.__version__ == "0.4.4" == dist.version,
        "doctor_exit_0": doctor.returncode == 0,
        "intake_exit_0": intake.returncode == 0,
        "agent_exit_0": agent.returncode == 0,
        "confirm_exit_0": confirm.returncode == 0,
        "show_exit_0": show.returncode == 0,
        "export_exit_0": export.returncode == 0,
        "history_exit_0": history.returncode == 0,
        "review_id_present": bool(REVIEW_RE.fullmatch(review_id)),
        "draft_model_pending": draft.get("status") == "model_pending",
        "http_requests_4": _ModelHandler.counter["n"] == 4,
        "confirm_reports_confirmed": (
            "已确认" in confirm.stdout and review_id in confirm.stdout
        ),
        "show_non_empty": bool(show.stdout.strip()) and review_id in show.stdout,
        "history_lists_confirmed": (
            review_id in history.stdout and "confirmed" in history.stdout
        ),
        "agent_sheet_matches_export": agent_sheet_bytes == export_bytes,
        "export_lf_only": b"\r\n" not in export_bytes and export_bytes.count(b"\n") > 0,
        "export_bytes_gt_3000": len(export_bytes) > 3000,
        "export_hash_matches_payload": _sha(export_bytes) == stored_markdown_sha256,
        "db_status_confirmed": db_status == "confirmed",
        "db_matches_export": stored_markdown == export_text,
        "freeze_exit_0": freeze.returncode == 0,
    }
    evidence = {
        "synthetic": True,
        "mode": "isolated-install-cli-agent",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_commit_env": os.environ.get("GITHUB_SHA"),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "runner_os": os.environ.get("RUNNER_OS"),
        "python": {
            "executable": sys.executable,
            "version": sys.version,
            "prefix": sys.prefix,
            "base_prefix": sys.base_prefix,
        },
        "package": {
            "name": "resume_match",
            "version": resume_match.__version__,
            "distribution_version": dist.version,
            "module_file": module_text,
            "editable": editable,
            "direct_url": direct_url.strip(),
            "install_method": "fresh venv + pip install --no-cache-dir .",
        },
        "pip_freeze": freeze.stdout.splitlines(),
        "workdir": str(workdir),
        "db": {
            "path": str(db),
            "bytes": db.stat().st_size if db.exists() else 0,
            "sha256": _sha(db.read_bytes()) if db.exists() else "",
        },
        "model": {
            "mode": "loopback synthetic OpenAI-compatible HTTP",
            "base_url": base_url,
            "model": "synthetic-model",
            "http_requests": _ModelHandler.counter["n"],
            "api_key": "synthetic-key (not a real credential)",
        },
        "commands": commands,
        "review_id": review_id,
        "artifacts": {
            "draft": {
                "path": "draft.json",
                "bytes": (workdir / "draft.json").stat().st_size,
                "sha256": _sha((workdir / "draft.json").read_bytes()),
            },
            "agent_sheet": {
                "path": "agent-card.md",
                "bytes": len(agent_sheet_bytes),
                "sha256": _sha(agent_sheet_bytes),
            },
            "export_markdown": {
                "path": "export.md",
                "bytes": len(export_bytes),
                "sha256": _sha(export_bytes),
                "lf": export_bytes.count(b"\n"),
                "crlf": export_bytes.count(b"\r\n"),
                "payload_markdown_sha256": stored_markdown_sha256,
            },
            "show_stdout": {
                "bytes": len(show.stdout.encode("utf-8")),
                "sha256": _sha(show.stdout.encode("utf-8")),
            },
            "history_stdout": {
                "bytes": len(history.stdout.encode("utf-8")),
                "sha256": _sha(history.stdout.encode("utf-8")),
            },
        },
        "checks": checks,
        "all_checks_passed": all(checks.values()),
        "human_interventions": 0,
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
    }
    target = Path(
        os.environ.get("RESUME_MATCH_ISOLATED_EVIDENCE")
        or (workdir / "isolated-install-evidence.json")
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "all_checks_passed": evidence["all_checks_passed"],
                "review_id": review_id,
                "evidence": str(target),
                "export_sha256": evidence["artifacts"]["export_markdown"]["sha256"],
            },
            ensure_ascii=False,
        )
    )
    return 0 if evidence["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
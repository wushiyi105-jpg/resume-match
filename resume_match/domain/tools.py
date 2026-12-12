"""Read-only evidence tools for resume-match."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

TOOL_VERSION = "1.0"
TOOL_STEP_LIMIT = 5


class ToolError(ValueError):
    """Unknown tool, bad arguments or unavailable object."""


class ToolNotFoundError(ToolError):
    """The requested tool is not registered."""


class ToolArgumentError(ToolError):
    """Arguments do not match the tool contract."""


def _sha(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _require_str(args: dict[str, Any], key: str) -> str:
    if key not in args:
        raise ToolArgumentError(f"missing argument: {key}")
    value = args[key]
    if not isinstance(value, str) or not value.strip():
        raise ToolArgumentError(f"argument {key} must be a non-empty string")
    return value.strip()


def _only(args: dict[str, Any], keys: tuple[str, ...]) -> None:
    extra = [key for key in args if key not in keys]
    if extra:
        raise ToolArgumentError(f"unexpected arguments: {sorted(extra)}")


class ToolRegistry:
    """Deterministic read-only view over the resume/job facts."""

    def __init__(self, facts: dict[str, Any], source_refs: list[dict[str, Any]]) -> None:
        self.facts = facts
        self.source_refs = source_refs
        self._experiences = {row["exp_id"]: row for row in facts["experiences"]}
        self._tools: dict[str, tuple[str, Callable[[dict[str, Any]], dict[str, Any]]]] = {
            "resume_overview": (
                "总览：岗位、候选人、必备/加分命中、硬匹配分、问题码与证据顺序",
                self._resume_overview,
            ),
            "job_detail": (
                "岗位 JD：必备/加分关键词、学历年限、城市与更新时间",
                self._job_detail,
            ),
            "candidate_detail": (
                "候选人：学历、年限、城市、当前岗位与期望",
                self._candidate_detail,
            ),
            "keyword_detail": (
                "按关键词读取必备/加分命中情况与证据经历编号",
                self._keyword_detail,
            ),
            "experience_detail": (
                "按经历编号读取原文、技能、时间与命中关键词",
                self._experience_detail,
            ),
            "gap_detail": (
                "读取全部缺口（必备/加分）及证据编号",
                self._gap_detail,
            ),
            "source_lookup": (
                "按 S 序号读取来源名称与版本",
                self._source_lookup,
            ),
        }

    def describe(self) -> list[dict[str, Any]]:
        return [
            {"name": name, "description": desc} for name, (desc, _) in sorted(self._tools.items())
        ]

    def call(self, name: Any, args: Any) -> dict[str, Any]:
        if not isinstance(name, str) or name not in self._tools:
            raise ToolNotFoundError(f"unknown tool: {name!r}")
        if not isinstance(args, dict):
            raise ToolArgumentError("arguments must be an object")
        _, handler = self._tools[name]
        observation = handler(args)
        return {
            "tool": name,
            "args": args,
            "observation": observation,
            "observation_sha256": _sha(observation),
        }

    def _resume_overview(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        facts = self.facts
        return {
            "as_of": facts["as_of"],
            "job": {
                "title": facts["job"]["title"],
                "department": facts["job"]["department"],
                "city": facts["job"]["city"],
                "min_years": facts["job"]["min_years"],
                "education": facts["job"]["education"],
            },
            "candidate": facts["candidate"],
            "score": facts["score"],
            "counts": facts["counts"],
            "problem_codes": [row["code"] for row in facts["problems"]],
            "ranking": facts["ranking"],
        }

    def _job_detail(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        return dict(self.facts["job"])

    def _candidate_detail(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        return dict(self.facts["candidate"])

    def _keyword_detail(self, args: dict[str, Any]) -> dict[str, Any]:
        keyword = _require_str(args, "keyword")
        _only(args, ("keyword",))
        must = [row for row in self.facts["must_rows"] if row["keyword"] == keyword]
        nice = [row for row in self.facts["nice_rows"] if row["keyword"] == keyword]
        if not must and not nice:
            raise ToolArgumentError(f"unknown keyword: {keyword}")
        return {
            "keyword": keyword,
            "must": [{"hit": row["hit"], "evidence_ids": row["evidence_ids"]} for row in must],
            "nice": [{"hit": row["hit"], "evidence_ids": row["evidence_ids"]} for row in nice],
        }

    def _experience_detail(self, args: dict[str, Any]) -> dict[str, Any]:
        exp_id = _require_str(args, "exp_id")
        _only(args, ("exp_id",))
        row = self._experiences.get(exp_id)
        if row is None:
            raise ToolArgumentError(f"unknown exp_id: {exp_id}")
        return dict(row)

    def _gap_detail(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        return {"gaps": [dict(row) for row in self.facts["gaps"]]}

    def _source_lookup(self, args: dict[str, Any]) -> dict[str, Any]:
        source_id = _require_str(args, "source_id")
        _only(args, ("source_id",))
        if not source_id.startswith("S") or not source_id[1:].isdigit():
            raise ToolArgumentError("source_id must look like S1")
        position = int(source_id[1:]) - 1
        if position < 0 or position >= len(self.source_refs):
            raise ToolArgumentError(f"unknown source: {source_id}")
        return {"source_id": source_id, **self.source_refs[position]}

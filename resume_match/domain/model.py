"""Runtime LLM transport and output parsing for resume_match."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from resume_match.domain.spec import FORBIDDEN_PHRASES, LIMITS, OUTPUT_KEYS

SYSTEM_PROMPT = """你是一名招聘筛选助手，服务对象是 HR 与用人经理（B 端筛人，不是帮候选人改简历）。
程序已经算好必备项命中、加分项命中、年限差、学历层级差与硬匹配分，并给出推荐结论；你只负责
在给定经历证据内组织「岗位经历证据对照卡」，不得改写分数、结论、年限或学历。

必须只输出一个 JSON 对象，键固定为 summary、evidence_rows、reasons、gaps、probes、checkpoints。

硬规则：
1. 所有分数、命中数、年限、学历必须逐字来自输入事实，不得四舍五入、不得自造经历编号。
2. summary（{smin}-{smax} 字）必须写明「必备项 N 项命中 M 项」「加分项 N 项命中 M 项」
   「硬匹配分 X 分」「结论：推荐/待定/不推荐」，并写出候选人「N 年」与学历原文。
3. evidence_rows（{emin}-{emax} 条）只覆盖命中的必备项，每条键固定为 keyword、exp_id、quote：
   - exp_id 必须取该项 evidence_ids 中的一个；
   - quote（{qmin}-{qmax} 字）必须是该条经历 achievement 的原文连续片段，逐字照抄；
     不得改写、不得拼接、不得跨经历引用。
4. reasons {rmin}-{rmax} 条，每条 {rtmin}-{rtmax} 字，必须逐字引用一个命中必备项关键词，
   或逐字写出「N 年」「学历」原文；不要只写近义词或泛指，也不要把 Power BI、A/B 测试、
   英文汇报等加分项当作唯一锚点。
5. gaps 必须覆盖全部未命中的必备项（level 写「必备」）与未命中的加分项（level 写「加分」），
   每条键固定为 keyword、level、detail，detail {gtmin}-{gtmax} 字说明缺口。
6. probes {pmin}-{pmax} 条，每条 {ptmin}-{ptmax} 字，必须以问号结尾，不得以句号结尾；
   如果要补充例子，也必须放进问句里，例如「……请举一个具体例子？」。条数尽量等于 gaps 条数
   （最多 4 条），每条对应一个不同的 gap keyword，并逐字包含该 keyword 的完整字符串
   （例如 gap 是「数据可视化」，就必须写「数据可视化」，不能只写「可视化」或近义词）；
   不得添加与 gaps 无关的额外追问，用于面试追问，不得凭空编造经历。
7. checkpoints {cmin}-{cmax} 条，每条 {ctmin}-{ctmax} 字，写需要 HR 或用人经理确认的动作；
   每条必须逐字包含以下动作词之一：确认、核实、核对、复核、验证、回访、致电、面谈，
   不要只写「评估」「判断」「安排」等没有确认动作的词。
8. 禁止出现：{forbidden}。
9. 不得承诺录用结果，不得把未命中项写成命中，不得遗漏阻断问题。
10. summary 或 gaps 必须逐字包含 facts.problems 中每个 severity 为「阻断」的 token
   （例如「学历不达标」「年限不达标」「必备项缺口」）；不能只写「学历与年限为阻断项」。
11. 不要只输出解释或 Markdown，只输出一个 JSON 对象；如果还有下一步，也只输出当前这一步。"""


class ModelConfigError(RuntimeError):
    """Raised when the model endpoint is not configured."""


class ModelTimeout(RuntimeError):
    """Raised when the upstream model call exceeds its deadline."""


class ModelHTTPError(RuntimeError):
    """Raised when the upstream model returns a non-2xx response."""


class ModelOutputError(RuntimeError):
    """Raised when the model output cannot be parsed into the required schema."""


@dataclass(frozen=True)
class ModelConfig:
    base_url: str
    model: str
    api_key: str
    timeout_seconds: float = 30.0


def build_messages(facts: dict[str, Any]) -> list[dict[str, str]]:
    """Build a single-shot prompt that carries the deterministic facts."""
    system = SYSTEM_PROMPT.format(
        smin=LIMITS["summary_min"],
        smax=LIMITS["summary_max"],
        emin=LIMITS["evidence_min"],
        emax=LIMITS["evidence_max"],
        qmin=LIMITS["quote_min"],
        qmax=LIMITS["quote_max"],
        rmin=LIMITS["reason_min"],
        rmax=LIMITS["reason_max"],
        rtmin=LIMITS["reason_text_min"],
        rtmax=LIMITS["reason_text_max"],
        gtmin=LIMITS["gap_text_min"],
        gtmax=LIMITS["gap_text_max"],
        pmin=LIMITS["probe_min"],
        pmax=LIMITS["probe_max"],
        ptmin=LIMITS["probe_text_min"],
        ptmax=LIMITS["probe_text_max"],
        cmin=LIMITS["checkpoint_min"],
        cmax=LIMITS["checkpoint_max"],
        ctmin=LIMITS["checkpoint_text_min"],
        ctmax=LIMITS["checkpoint_text_max"],
        forbidden="、".join(FORBIDDEN_PHRASES),
    )
    payload = {
        "as_of": facts["as_of"],
        "job": facts["job"],
        "candidate": facts["candidate"],
        "must_rows": facts["must_rows"],
        "nice_rows": facts["nice_rows"],
        "experiences": facts["experiences"],
        "score": facts["score"],
        "gaps": facts["gaps"],
        "ranking": facts["ranking"],
        "problems": facts["problems"],
        "counts": facts["counts"],
    }
    user = (
        "以下是程序算好的硬匹配事实，请据此输出岗位经历证据对照卡 JSON。"
        "分数、命中数、结论与原文引用必须照抄。\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


class HttpTransport:
    """One-shot chat-completions client with explicit failure modes."""

    def __init__(self, config: ModelConfig) -> None:
        self.config = config
        self.requests = 0

    def complete(
        self, messages: list[dict[str, str]], *, allow_trailing: bool = False
    ) -> dict[str, Any]:
        body = json.dumps(
            {"model": self.config.model, "messages": messages, "temperature": 0},
            ensure_ascii=False,
        ).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.config.api_key.strip():
            headers["Authorization"] = f"Bearer {self.config.api_key.strip()}"
        request = urllib.request.Request(
            f"{self.config.base_url}/chat/completions",
            data=body,
            method="POST",
            headers=headers,
        )
        self.requests += 1
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                raw = response.read()
        except TimeoutError as exc:
            raise ModelTimeout("model call timed out") from exc
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:200]
            raise ModelHTTPError(f"model returned HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise ModelTimeout("model call timed out") from exc
            raise ModelHTTPError(f"model endpoint unreachable: {exc.reason}") from exc
        try:
            envelope = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ModelOutputError("model response is not JSON") from exc
        return parse_envelope(envelope, allow_trailing=allow_trailing)


def resolve_config() -> ModelConfig:
    """Resolve the effective configuration at call time, never from cached env."""
    from resume_match.domain.ai_settings import effective_config

    return effective_config()


def probe_model(config: ModelConfig | None = None) -> dict[str, Any]:
    """Send the smallest possible chat call to prove the saved key works."""
    config = config or resolve_config()
    transport = HttpTransport(config)
    raw = transport.complete([{"role": "user", "content": 'Return JSON {"ok": true} only.'}])
    return {"status": "ok", "requests": transport.requests, "reply_keys": sorted(raw)}


def parse_envelope(envelope: Any, *, allow_trailing: bool = False) -> dict[str, Any]:
    if not isinstance(envelope, dict):
        raise ModelOutputError("envelope must be an object")
    choices = envelope.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ModelOutputError("envelope.choices must be a non-empty array")
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise ModelOutputError("message content must be a non-empty string")
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        if allow_trailing:
            parsed, _ = json.JSONDecoder().raw_decode(text)
        else:
            parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ModelOutputError(f"model content is not JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ModelOutputError("model content must be a JSON object")
    return parsed


def parse_output(payload: Any) -> dict[str, Any]:
    """Validate the top-level key set; deeper checks live in the gate."""
    if not isinstance(payload, dict):
        raise ModelOutputError("model output must be an object")
    keys = set(payload)
    missing = [key for key in OUTPUT_KEYS if key not in keys]
    extra = sorted(keys - set(OUTPUT_KEYS))
    if missing:
        raise ModelOutputError(f"model output missing keys: {missing}")
    if extra:
        raise ModelOutputError(f"model output has unexpected keys: {extra}")
    for key in ("evidence_rows", "reasons", "probes", "checkpoints"):
        if not isinstance(payload[key], list) or not payload[key]:
            raise ModelOutputError(f"{key} must be a non-empty array")
    if not isinstance(payload["gaps"], list):
        raise ModelOutputError("gaps must be an array")
    if not isinstance(payload["summary"], str) or not payload["summary"].strip():
        raise ModelOutputError("summary must be a non-empty string")
    return payload
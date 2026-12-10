"""FastAPI entry point for resume_match."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from resume_match import __version__
from resume_match.domain.engine import CaseValidationError, build_draft

app = FastAPI(title="简历对照", version=__version__)
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[1] / "templates"))


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "title": "简历对照",
            "difference": "B 端筛人，非 C 端改简历",
            "model_task": "结合岗位与经历证据选择匹配理由及需追问差距",
            "artifact": "岗位经历证据对照卡",
            "stage": "A · 原创骨架，模型路径待实现",
        },
    )


@app.post("/intake")
def intake(case: dict[str, Any]) -> dict[str, Any]:
    try:
        return build_draft(case)
    except CaseValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "version": __version__}

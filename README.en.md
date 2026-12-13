# Resume Match

B 端筛人，非 C 端改简历. An independent screening tool for the "HR / recruiting" domain, not a chat wrapper
and not a resume-rewriting assistant.

Given one job description and one candidate's experience list, code first computes the hard-match score
(keyword coverage, years gap, education tier), then the runtime model selects verbatim evidence, writes
match reasons, gaps and interview probes, and produces a "role / experience evidence card".

## Stage

Stage B: the runtime model is on the critical path. `POST /cards` and `python -m resume_match run`
call a real OpenAI-compatible endpoint; output passes 19 deterministic gates before persistence.
Missing configuration, timeouts, non-2xx responses, malformed JSON and out-of-scope references fail
explicitly instead of fabricating success.

## Core model task

> Combine job requirements and experience evidence to choose match reasons and gaps that need follow-up

Formal artifact: 岗位经历证据对照卡 (role / experience evidence card)

Computed by code: keyword hits (required and nice-to-have), coverage ratio, years gap, education tier
gap, hard-match score 0-100 with one decimal, verdict (推荐 / 待定 / 不推荐), evidence ownership
(which experience id backs which keyword), and problem codes.

Written by the model: summary, evidence rows (keyword + experience id + verbatim quote), match reasons,
gap list, interview probes, checkpoints. Scores, counts and the verdict must be copied verbatim; quotes
must be exact substrings of the cited achievement text, otherwise the gate fails.

## Quick start

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m resume_match intake --input examples/resume-match-case.json --out draft.json
python -m resume_match run --input examples/resume-match-case.json --sheet card.md
uvicorn resume_match.iface.web:app --reload
```

## Gates

| Family | Checks | What it enforces |
| --- | --- | --- |
| G1 structure | 6 | summary length, evidence / reason / gap / probe / checkpoint shape |
| G2 coverage | 3 | every blocking problem answered, every hit keyword has a row, every miss enters gaps |
| G3 numbers | 3 | hit counts, score and verdict, years and education copied verbatim |
| G4 evidence | 3 | keyword is a real hit, experience id belongs to that keyword, quote is a literal substring |
| G5 actionable | 1 | checkpoints name a confirmation action |
| G6 targeting | 2 | probes point at gap keywords, reasons carry a fact anchor |
| G7 forbidden | 1 | no guarantee-of-hire or 100%-match wording |

## Author

Lucian Vale · GitHub @wushiyi105-jpg · LoretaKlohs@outlook.com

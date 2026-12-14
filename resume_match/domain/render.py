"""Markdown rendering for the resume evidence card."""

from __future__ import annotations

from typing import Any

from resume_match.domain.spec import ARTIFACT_KIND


def _cell(value: Any) -> str:
    text = str(value).replace("|", "/").replace("\n", " ").strip()
    return text or "-"


def render_sheet(
    case: dict[str, Any],
    facts: dict[str, Any],
    output: dict[str, Any],
    gate: dict[str, Any],
    digests: dict[str, str],
) -> str:
    counts = facts["counts"]
    job = facts["job"]
    candidate = facts["candidate"]
    score = facts["score"]
    lines: list[str] = []
    lines.append(f"# {case['title']} · {ARTIFACT_KIND}")
    lines.append("")
    lines.append(f"- 对照卡编号：`{digests['review_id']}`")
    lines.append(f"- 岗位：{job['title']}（{job['job_id']}）· {job['department']} · {job['city']}")
    lines.append(f"- 候选人：{candidate['name']}（{candidate['candidate_id']}）")
    lines.append(f"- 评估日期：{facts['as_of']}")
    lines.append(
        f"- 经历 {counts['experiences']} 条，"
        f"必备项命中 {counts['must_hit']}/{counts['must_total']}，"
        f"加分项命中 {counts['nice_hit']}/{counts['nice_total']}，硬匹配分 {score['total']}，"
        f"结论：{score['verdict']}"
    )

    lines.append("")
    lines.append("## 1. 岗位要求")
    lines.append("")
    lines.append("| 项 | 取值 |")
    lines.append("| --- | --- |")
    lines.append(f"| 岗位编号 | {_cell(job['job_id'])} |")
    lines.append(f"| 岗位名称 | {_cell(job['title'])} |")
    lines.append(f"| 部门 | {_cell(job['department'])} |")
    lines.append(f"| 工作城市 | {_cell(job['city'])} |")
    lines.append(f"| 招聘人数 | {job['headcount']} |")
    lines.append(f"| 最低年限 | {job['min_years']} 年 |")
    lines.append(f"| 最低学历 | {_cell(job['education'])} |")
    lines.append(f"| JD 更新时间 | {_cell(job['updated_at'])} |")
    lines.append("")
    lines.append("必备关键词：" + "、".join(job["must_have"]))
    if job["nice_to_have"]:
        lines.append("")
        lines.append("加分关键词：" + "、".join(job["nice_to_have"]))

    lines.append("")
    lines.append("## 2. 候选人概览")
    lines.append("")
    lines.append("| 项 | 取值 |")
    lines.append("| --- | --- |")
    lines.append(f"| 姓名 | {_cell(candidate['name'])} |")
    lines.append(f"| 候选人编号 | {_cell(candidate['candidate_id'])} |")
    lines.append(f"| 现职 | {_cell(candidate['current_title'])} |")
    lines.append(f"| 现公司 | {_cell(candidate['current_company'])} |")
    lines.append(f"| 工作年限 | {candidate['years']} 年 |")
    lines.append(f"| 学历 | {_cell(candidate['education'])} |")
    lines.append(f"| 期望城市 | {_cell(candidate['expected_city'])} |")
    lines.append(f"| 经历条数 | {counts['experiences']} |")

    lines.append("")
    lines.append("## 3. 硬匹配打分")
    lines.append("")
    lines.append("| 维度 | 权重 | 得分 | 依据 |")
    lines.append("| --- | --- | --- | --- |")
    lines.append(
        f"| 必备关键词 | 50 | {score['must_score']} | "
        f"命中 {counts['must_hit']}/{counts['must_total']}"
        f"（覆盖率 {round(score['must_ratio'] * 100)}%） |"
    )
    lines.append(
        f"| 加分关键词 | 15 | {score['nice_score']} | "
        f"命中 {counts['nice_hit']}/{counts['nice_total']} |"
    )
    lines.append(
        f"| 工作年限 | 20 | {score['years_score']} | "
        f"{candidate['years']} 年对 {job['min_years']} 年，差 {score['years_gap']} 年 |"
    )
    lines.append(
        f"| 学历层级 | 15 | {score['edu_score']} | "
        f"{candidate['education']} 对 {job['education']}，层级差 {score['edu_gap']} |"
    )
    lines.append(f"| **合计** | 100 | **{score['total']}** | 结论：{score['verdict']} |")

    lines.append("")
    lines.append("## 4. 必备项证据核对")
    lines.append("")
    lines.append("| 关键词 | 结果 | 证据经历 | 原文摘录 |")
    lines.append("| --- | --- | --- | --- |")
    exp_map = {exp["exp_id"]: exp for exp in facts["experiences"]}
    for row in facts["must_rows"]:
        if row["hit"]:
            exp_ids = "、".join(row["evidence_ids"])
            first = exp_map.get(row["evidence_ids"][0], {})
            lines.append(
                f"| {_cell(row['keyword'])} | 命中 | {_cell(exp_ids)} | "
                f"{_cell(first.get('achievement', ''))} |"
            )
        else:
            lines.append(f"| {_cell(row['keyword'])} | 未命中 | - | 经历中未出现该关键词 |")
    if facts["nice_rows"]:
        lines.append("")
        lines.append(
            "加分项命中情况："
            + "、".join(
                f"{row['keyword']}={'命中' if row['hit'] else '未命中'}"
                for row in facts["nice_rows"]
            )
        )

    lines.append("")
    lines.append("## 5. 规则命中清单")
    lines.append("")
    lines.append(
        f"共 {counts['problems']} 条（阻断 {counts['blocking']}，提醒 {counts['reminders']}）。"
    )
    lines.append("")
    for problem in facts["problems"]:
        lines.append(
            f"- **{problem['code']}**（{problem['severity']}）：{problem['detail']}；"
            f"依据：{problem['basis']}"
        )

    lines.append("")
    lines.append("## 6. 岗位经历证据对照卡")
    lines.append("")
    lines.append(output["summary"])
    lines.append("")
    lines.append("### 6.1 证据行")
    lines.append("")
    lines.append("| 必备关键词 | 经历编号 | 原文引文 |")
    lines.append("| --- | --- | --- |")
    for item in output["evidence_rows"]:
        lines.append(
            f"| {_cell(item['keyword'])} | {_cell(item['exp_id'])} | {_cell(item['quote'])} |"
        )
    lines.append("")
    lines.append("### 6.2 匹配理由")
    lines.append("")
    for item in output["reasons"]:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("### 6.3 缺口清单")
    lines.append("")
    if output["gaps"]:
        lines.append("| 关键词 | 层级 | 说明 |")
        lines.append("| --- | --- | --- |")
        for item in output["gaps"]:
            lines.append(
                f"| {_cell(item['keyword'])} | {_cell(item['level'])} | {_cell(item['detail'])} |"
            )
    else:
        lines.append("- 无缺口")
    lines.append("")
    lines.append("### 6.4 面试追问")
    lines.append("")
    for item in output["probes"]:
        lines.append(f"- {item}")

    lines.append("")
    lines.append("## 7. 待确认清单")
    lines.append("")
    for item in output["checkpoints"]:
        lines.append(f"- [ ] {item}")

    lines.append("")
    lines.append("## 8. 来源与摘要")
    lines.append("")
    lines.append(
        f"门禁 {gate['checks_count']} 项，"
        f"通过 {gate['checks_count'] - len(gate['failed'])} 项，失败 {len(gate['failed'])} 项。"
    )
    if gate["failed"]:
        lines.append("未通过：" + "、".join(gate["failed"]))
    lines.append("")
    for source in case.get("sources", []):
        lines.append(f"- {source.get('name')}（{source.get('version')}）")
    lines.append("")
    lines.append(f"- 输入摘要：`{digests['input_sha256']}`")
    lines.append(f"- 事实摘要：`{digests['facts_sha256']}`")
    original_sha = digests.get("original_output_sha256")
    if original_sha:
        lines.append(f"- 原模型稿摘要：`{original_sha}`")
    model_sha = digests.get("model_output_sha256")
    if model_sha:
        lines.append(f"- 模型输出摘要：`{model_sha}`")
    lines.append(f"- 成稿摘要：`{digests['final_sha256']}`")
    lines.append(f"- 对照卡编号：`{digests['review_id']}`")
    lines.append("")
    lines.append("> 关键词命中、年限差、学历层级差与硬匹配分由程序确定性计算；")
    lines.append("> 模型只在给定经历内选择证据、组织理由与追问，不得改写数字。")
    return "\n".join(lines) + "\n"

#!/usr/bin/env python3
"""将《研发质量审查标准》tools/score.py 产出的 R5（平时考）或 R6（上线大考）结果一键转换为 MAP 统一风格 HTML 阅读版。

定位与口径边界：
- 网页阅读版与 R1～R4、META 共享同一套 FW-MAP-ADMIN v6 / FW-REVIEW-STANDARD 视觉与阅读骨架，
  便于团队在线阅览、筛选与 MAP 双栏划词批注；
- 本脚本只忠实呈现 score.json / launch-result.json 已算好的分数与结论，绝不重算或修改判定；
- R5/R6 的正式归档与发布流水线拦截，仍必须以 tools/issue.py 出具的不可改 PDF 指纹报告为准。

用法：
  python3 templates/map-review-report/from_standard_result.py --result-dir <score输出目录> --project <项目名> --output dist/index.html
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import render_map_report  # noqa: E402


def _read_json(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_payload(result_dir, project_name, criteria_path=None):
    c_path = criteria_path or os.path.join(ROOT, "standard", "criteria.json")
    C = _read_json(c_path)
    score_data = _read_json(os.path.join(result_dir, "score.json"))
    launch_data = _read_json(os.path.join(result_dir, "launch-result.json"))
    findings_data = _read_json(os.path.join(result_dir, "findings.json")) or []

    if not score_data and not launch_data:
        raise ValueError("目录中未找到 score.json 或 launch-result.json：" + result_dir)

    Q = {it["id"]: it for it in C["items"]} if C else {}
    LQ = {it["id"]: it for it in C["launch"]["items"]} if C else {}

    today = datetime.date.today().isoformat()
    is_launch = bool(launch_data)
    snap = (score_data or {}).get("snapshot") or {}
    month_str = snap.get("month") or today[:7]
    std_ver = (score_data or {}).get("standard_version") or (C["version"] if C else "unknown")
    sha = ((launch_data or {}).get("commit") or snap.get("release_sha") or "unknown")[:12]

    if is_launch:
        verdict = launch_data.get("verdict", "待核验")
        verdict_tone = "success" if verdict == "可以上线" else ("warning" if verdict == "有条件上线" else "danger")
        stops = launch_data.get("stop") or []
        waits = launch_data.get("wait") or []
        conds = launch_data.get("conditions") or []
        review_code = "R6"
        review_type = "standard 上线审查（上线大考 · 网页阅读版）"
        score_boundary = "唯一放行闸门口径（网页版供团队阅读批注，正式发布拦截须以 tools/issue.py 出具的不可改 PDF 指纹件为准）"
        title = "{0} {1} 上线大考报告（网页阅读版）".format(project_name, sha)
        one_liner = "上线大考结论：【{0}】（被审提交 {1}）。必须先解决 {2} 项、未验/缺证据 {3} 项、负责人接受例外 {4} 项；对应平时分 {5}。".format(
            verdict,
            sha,
            len(stops),
            len(waits),
            len(conds),
            "{0} 分（{1}）".format(score_data["score"], score_data["grade"]) if score_data else "未提供",
        )
        metrics = [
            {"label": "大考结论", "value": verdict, "tone": verdict_tone},
            {"label": "被审提交", "value": sha, "tone": "info"},
            {"label": "必须先解决", "value": "{0} 项".format(len(stops)), "tone": "danger" if stops else "success"},
            {"label": "未验 / 缺证据", "value": "{0} 项".format(len(waits)), "tone": "warning" if waits else "success"},
            {"label": "平时分", "value": "{0} ({1})".format(score_data["score"], score_data["grade"]) if score_data else "未提供", "tone": "info"},
        ]
    else:
        sc = score_data["score"]
        grade = score_data["grade"]
        reds = score_data.get("red_lines_failed") or []
        miss = score_data.get("evidence_missing") or []
        review_code = "R5"
        review_type = "standard 研发方式月度考核（平时考 · 网页阅读版）"
        score_boundary = "唯一 standard 100 条百分制分数口径（量研发方式合规度，不替代具体版本上线大考放行；正式存档见 tools/issue.py PDF）"
        title = "{0} {1} 研发质量平时考报告（网页阅读版）".format(project_name, month_str)
        one_liner = "{0} 研发方式月度考核得分 {1} 分（等级：{2}，达标 {3}/{4} 条，红线未守住 {5} 条，缺证据 {6} 条）。本分数衡量团队研发习惯，不直接决定某提交能否上线。".format(
            month_str, sc, grade, score_data["passed"], score_data["applicable"], len(reds), len(miss)
        )
        score_tone = "success" if sc >= 90 and not reds else ("info" if sc >= 75 and not reds else "danger")
        metrics = [
            {"label": "standard 平时分", "value": "{0} / 100（{1}）".format(sc, grade), "tone": score_tone},
            {"label": "达标条目", "value": "{0} / {1}".format(score_data["passed"], score_data["applicable"]), "tone": "info"},
            {"label": "未守住红线", "value": "{0} 条".format(len(reds)), "tone": "danger" if reds else "success"},
            {"label": "证据未提供", "value": "{0} 条".format(len(miss)), "tone": "warning" if miss else "success"},
            {"label": "标准版本", "value": "v{0}".format(std_ver), "tone": "neutral"},
        ]

    sections = []

    # 节 1：上线大考必考项（仅 R6）或 平时考十个方面（R5）
    if is_launch:
        exam_items = launch_data.get("items") or []
        exam_rows = []
        for ex in exam_items:
            ex_id = ex.get("id", "")
            meta = LQ.get(ex_id, {})
            res_text = ex.get("result", "没验")
            if res_text == "不通过":
                res_cell = "<strong>不通过</strong>"
            elif res_text == "通过":
                res_cell = "通过"
            else:
                res_cell = "<strong>{0}</strong>".format(res_text)
            exam_rows.append([
                "<code>{0}</code>".format(ex_id),
                ex.get("area") or meta.get("area", ""),
                ex.get("question") or meta.get("question", ""),
                res_cell,
                str(ex.get("evidence") or "—")[:260],
            ])
        sec1_blocks = [
            {
                "kind": "callout",
                "tone": verdict_tone,
                "title": "上线大考结论：{0}".format(verdict),
                "paragraphs": [
                    "本页数据直接转换自 <code>launch-result.json</code>（标准 v{0}），正式发布门禁请校验 <code>tools/issue.py --allow {1}</code> 对应的不可改 PDF 指纹报告。".format(std_ver, sha)
                ],
            }
        ]
        if exam_rows:
            sec1_blocks.append({
                "kind": "table",
                "col_widths": ["9%", "12%", "32%", "11%", "36%"],
                "nowrap_cols": [0, 1, 3],
                "columns": ["编号", "方面", "必考问题", "结果", "核验依据"],
                "rows": exam_rows,
            })
        sections.append({
            "id": "sec-launch",
            "title": "上线大考结论与必考项明细",
            "nav_title": "上线大考明细",
            "nav_badge": verdict,
            "blocks": sec1_blocks,
        })

    if score_data:
        bar_rows = []
        cat_rows = []
        for c in score_data.get("categories", []):
            pt_total = c.get("points_total") or 1
            pct = round(100.0 * c["points"] / float(pt_total), 1)
            tone = "success" if pct >= 90 else ("info" if pct >= 75 else "danger")
            bar_rows.append({
                "label": "{0}. {1}".format(c["id"], c["name"]),
                "percent": pct,
                "value": "{0} / {1} 权重分 ({2:.1f}%)".format(c["points"], c["points_total"], pct),
                "tone": tone,
            })
            cat_rows.append([
                str(c["id"]),
                c["name"],
                "{0} / {1}".format(c["points"], c["points_total"]),
                "{0} / {1}".format(c["pass"], c["total"]),
                str(c["fail"]),
                str(c["missing"]),
            ])
        sections.append({
            "id": "sec-practice",
            "title": "平时考十个大类得分与红线",
            "nav_title": "十个大类得分",
            "nav_badge": "{0} 分".format(score_data["score"]),
            "blocks": [
                {"kind": "bars", "rows": bar_rows},
                {
                    "kind": "table",
                    "col_widths": ["8%", "34%", "18%", "16%", "12%", "12%"],
                    "nowrap_cols": [0, 2, 3, 4, 5],
                    "recommended_col": 2,
                    "columns": ["序号", "考核大类", "权重得分", "达标条数", "未达标", "缺证据"],
                    "rows": cat_rows,
                },
            ],
        })

    # 节 2/3：阻断项或最要紧的问题
    finding_items = []
    if is_launch:
        for idx, s in enumerate(launch_data.get("stop") or [], 1):
            finding_items.append({
                "id": "S-{0:02d}".format(idx),
                "severity": "critical",
                "confidence": "高",
                "nature": "上线阻断项",
                "tags": ["launch"],
                "title": str(s)[:140],
                "evidence_items": [str(s)],
                "scenario": "本次申请上线的提交 {0}。".format(sha),
                "impact": "直接阻断本次上线放行，修复后须在最新提交上重验。",
                "fix": "按《研发质量审查标准》对应条目与教材整改并补齐真实运行证据。",
            })
    elif score_data:
        for idx, cid in enumerate((score_data.get("fix_order") or [])[:8], 1):
            item_meta = Q.get(cid, {})
            item_res = (score_data.get("items") or {}).get(cid, {})
            w = item_meta.get("weight", 2)
            sev = "critical" if cid in (score_data.get("red_lines_failed") or []) else ("high" if w == 3 else "medium")
            finding_items.append({
                "id": cid,
                "severity": sev,
                "confidence": "高",
                "nature": "红线未守住" if sev == "critical" else "权重 {0} 未达标".format(w),
                "tags": ["standard"],
                "title": item_meta.get("question") or cid,
                "evidence_items": [str(item_res.get("evidence") or "见 score.json 明细")],
                "scenario": "评审月 {0}，判定方：{1}。".format(month_str, item_res.get("by", "脚本")),
                "impact": item_meta.get("pass") or "未达到交付客户技术标准要求。",
                "fix": "对照标准教材对应章节补齐默认配置或自动检查门禁。",
            })

    for idx, f in enumerate(findings_data, 1):
        finding_items.append({
            "id": "F-{0:02d}".format(idx),
            "severity": "high" if f.get("certainty") == "已证实" else "medium",
            "confidence": "高" if f.get("certainty") == "已证实" else "中",
            "nature": f.get("certainty") or "重点发现",
            "tags": ["finding"],
            "title": f.get("title") or "重点发现 {0}".format(idx),
            "evidence_items": [f.get("evidence") or f.get("saw") or "见评审记录"],
            "scenario": f.get("saw") or "",
            "impact": f.get("means") or "",
            "fix": f.get("fix") or "",
        })

    sections.append({
        "id": "sec-issues",
        "title": "必须优先解决的问题" if is_launch else "下个月优先整改条目",
        "nav_title": "优先整改项",
        "nav_badge": "{0} 项".format(len(finding_items)),
        "blocks": [
            {
                "kind": "findings",
                "filters": [
                    {"id": "all", "label": "全部"},
                    {"id": "critical", "label": "致命"},
                    {"id": "high", "label": "高危"},
                    {"id": "medium", "label": "中危"},
                ],
                "items": finding_items,
            } if finding_items else {
                "kind": "callout",
                "tone": "success",
                "title": "当前无待整改或阻断条目",
                "paragraphs": ["全部适用条目均已达标或通过。"],
            }
        ],
    })

    return {
        "report_id": "{0}-{1}-{2}".format("LAUNCH" if is_launch else "MONTH", project_name.replace(" ", "-")[:16], sha),
        "review_code": review_code,
        "review_type": review_type,
        "score_boundary": score_boundary,
        "version": "v{0}".format(std_ver),
        "date": today,
        "status": "网页阅读版（正式件以 PDF 指纹为准）",
        "title": title,
        "baseline": "{0}@{1} · standard v{2}".format(snap.get("github") or project_name, sha, std_ver),
        "guide": {
            "one_liner": one_liner,
            "audience": "项目负责人、研发与测试负责人、上线审查者及关注质量基线的团队成员。",
            "takeaway": "直观浏览标准考核结果并逐项定位优先整改条目；进入发布审批时请同时核对 tools/issue.py 出具的不可改 PDF 指纹报告。",
        },
        "summary_metrics": metrics,
        "sections": sections,
        "footer_left": "由 inernoro/standard from_standard_result.py 从真实考核结果无损转换 · {0}".format(today),
        "footer_right": "FW-REVIEW-STANDARD · FW-MAP-ADMIN v6",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--result-dir", required=True, help="tools/score.py 输出目录（含 score.json / launch-result.json）")
    ap.add_argument("--project", required=True, help="被审项目名称")
    ap.add_argument("--output", required=True, help="输出 HTML 路径")
    ap.add_argument("--json-out", help="可选：同时写出中间 JSON 文件路径")
    args = ap.parse_args(argv)

    payload = build_payload(args.result_dir, args.project)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    html_out = render_map_report.render_report(payload)
    errs = render_map_report.check_design_html(html_out)
    if errs:
        for e in errs:
            print("DESIGN CHECK FAIL:", e, file=sys.stderr)
        return 1
    out_dir = os.path.dirname(os.path.abspath(args.output))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(args.output, "w", encoding="utf-8", newline="\n") as f:
        f.write(html_out)
    print("OK: 已转换并校验通过 -> {0} ({1} bytes)".format(args.output, len(html_out.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())

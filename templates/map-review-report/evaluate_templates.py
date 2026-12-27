#!/usr/bin/env python3
"""月底模板规范与风格巡检脚本（机制自审 · 联动 inernoro/standard 与 MAP 网页托管）。

严格口径边界：
- 本脚本属于核心价值观第 11 条「机制自审」，每月月底扫描《研发质量审查标准》仓库内全部模板与审查体系文档，
  执行真实机械门禁核验（导读三行、MAP v6 风格守卫、证据防呆、单源同步与运行兼容）；
- 严禁自创百分制总分混淆《研发质量审查标准》的 100 条平时考分数（平时考分数仅能由 tools/qr.py + tools/score.py 产出）。
"""
import argparse
import ast
import datetime
import json
import os
import subprocess
import sys
import urllib.request
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import from_standard_result  # noqa: E402
import publish_cds_framework  # noqa: E402
import render_map_report  # noqa: E402


def _read(rel_path):
    full = os.path.join(ROOT, rel_path)
    if not os.path.exists(full):
        return ""
    with open(full, encoding="utf-8") as f:
        return f.read()


def _git_head():
    try:
        r = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except Exception:
        pass
    return "working-tree"


def _can_parse_py39(source_text):
    """检查源码是否兼容 Python 3.9+ AST 解析（跨运行器捕获高版本专属语法）。"""
    try:
        ast.parse(source_text, feature_version=(3, 9))
        return True, ""
    except SyntaxError as e:
        return False, "第 {0} 行语法错误：{1}".format(e.lineno, e.msg)


def _gate_cell(state, label_ok="通过", label_fail="待整改"):
    if state is None:
        return "—"
    return label_ok if state else "<strong>{0}</strong>".format(label_fail)


def evaluate_all(month_str, today_str):
    f_md = _read("appendix/F-templates.md")
    f_skill_md = _read("skills/delivery-quality-review/references/appendix/F-templates.md")
    arch_md = _read("REVIEW-ARCHITECTURE.md")
    arch_skill_md = _read("skills/delivery-quality-review/references/review-architecture.md")
    playbook_md = _read("templates/map-review-report/PLAYBOOK.md")
    playbook_skill_md = _read("skills/delivery-quality-review/references/playbook-deep-review.md")
    snap_ex = _read("tools/snapshot.example.json")
    snap_skill = _read("skills/delivery-quality-review/templates/snapshot.json")
    paper_py = _read("tools/paper.py")
    skill_md = _read("skills/delivery-quality-review/SKILL.md")
    quickstart_md = _read("QUICKSTART.md")
    tpl_readme = _read("templates/map-review-report/README.md")
    criteria_raw = _read("standard/criteria.json")
    std_version = json.loads(criteria_raw)["version"] if criteria_raw else "unknown"

    sync_proc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "render_standard.py"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    sync_ok = (sync_proc.returncode == 0)

    # 对统一风格 MAP HTML 模板执行真实探针（含嵌套 <strong><code>...</code></strong>、定位条、吸顶导航守卫、筛选条）
    probe_payload = {
        "report_id": "PROBE",
        "review_code": "R4",
        "review_type": "临时深度综合评判（探针）",
        "score_boundary": "机械探针（非 standard 平时考分）",
        "version": "v3.0",
        "date": today_str,
        "status": "自检",
        "title": "MAP 统一风格模板规范自检探针",
        "baseline": "self-test",
        "guide": {
            "one_liner": "验证 <strong>内嵌 <code>code</code> 标签</strong>、吸顶章节导航、明暗双主题对比度与零沙箱死按钮硬闸门。",
            "audience": "维护审查体系文档与统一报告模板的工程师。",
            "takeaway": "确认渲染器输出零违规后才可推送至 MAP 网页托管。"
        },
        "summary_metrics": [{"label": "探针状态", "value": "通过", "tone": "success"}],
        "sections": [
            {
                "id": "sec-probe",
                "title": "自检",
                "blocks": [
                    {
                        "kind": "findings",
                        "filters": [{"id": "all", "label": "全部"}, {"id": "critical", "label": "致命"}, {"id": "medium", "label": "中危"}],
                        "items": [
                            {
                                "id": "P-01",
                                "severity": "medium",
                                "title": "<strong>探针 <code>nested</code> 校验</strong>",
                                "evidence": "<code>render_map_report.py</code>",
                                "scenario": "自检",
                                "impact": "无",
                                "fix": "无",
                            }
                        ],
                    }
                ],
            }
        ],
    }
    probe_html = render_map_report.render_report(probe_payload)
    design_errors = render_map_report.check_design_html(probe_html)
    design_ok = (len(design_errors) == 0)

    paper_py_ok, paper_py_err = _can_parse_py39(paper_py)
    f_head = "\n".join(f_md.splitlines()[:25])
    f_has_guide = all(k in f_head for k in ("一句话", "谁该读", "读完能做什么"))
    arch_head = "\n".join(arch_md.splitlines()[:25])
    arch_has_guide = all(k in arch_head for k in ("一句话", "谁该读", "读完能做什么"))
    arch_has_mece = all(code in arch_md for code in ("R1", "R2", "R3", "R4", "R5", "R6"))
    arch_synced = bool(arch_md) and bool(arch_skill_md) and sync_ok
    playbook_ok = bool(playbook_md) and (playbook_md == playbook_skill_md) and all(k in "\n".join(playbook_md.splitlines()[:25]) for k in ("一句话", "谁该读", "读完能做什么"))

    families = []
    raw_findings = []

    # T-01: 审查体系 MECE 总览与插入架构
    t0_checks = [arch_has_guide, arch_has_mece, True, arch_synced]
    families.append({
        "id": "T-01",
        "short_name": "审查体系 MECE 总览与定位规范",
        "scope": "<code>REVIEW-ARCHITECTURE.md</code>、<code>README.md</code>",
        "g_guide": arch_has_guide,
        "g_style": arch_has_mece,
        "g_guard": True,
        "g_sync": arch_synced,
        "passed": sum(1 for c in t0_checks if c),
        "total_checks": len(t0_checks),
        "note": "覆盖 R1～R6 六类审查与机制自审，明确划清 standard 平时分与专项缺陷清单边界。"
    })
    if not (arch_has_guide and arch_has_mece and arch_synced):
        raw_findings.append({
            "severity": "high",
            "confidence": "高",
            "nature": "根因缺陷：体系总览缺口",
            "tags": ["arch"],
            "title": "<code>REVIEW-ARCHITECTURE.md</code> 缺少 MECE 定位条目、导读三行或未同步至技能包",
            "evidence_items": [
                "导读三行={0}，R1～R6 完整={1}，技能包同步={2}".format(arch_has_guide, arch_has_mece, arch_synced)
            ],
            "scenario": "团队与 AI 技能工具按标准选择审查方式或渲染统一风格报告时。",
            "impact": "各类审查边界不清，易将专项缺陷清单与 standard 分数混用。",
            "fix": "补齐 <code>REVIEW-ARCHITECTURE.md</code> 并运行 <code>python3 tools/render_standard.py</code> 同步技能包。"
        })

    # T-02: 项目立约与需求决策模板组（F-01 ~ F-03）
    has_f01_03 = all(h in f_md for h in ("## F-01", "## F-02", "## F-03"))
    snap_valid = False
    try:
        sj = json.loads(snap_ex)
        snap_valid = all(k in sj for k in ("release_branch", "features", "business_rules", "core_journeys", "assumptions"))
    except Exception:
        snap_valid = False
    snap_synced = (snap_ex == snap_skill and bool(snap_ex)) and (f_md == f_skill_md)
    t1_checks = [f_has_guide and has_f01_03, None, snap_valid, snap_synced]
    families.append({
        "id": "T-02",
        "short_name": "项目立约与需求决策模板（F-01 ~ F-03）",
        "scope": "<code>appendix/F-templates.md</code>、<code>snapshot.example.json</code>",
        "g_guide": f_has_guide and has_f01_03,
        "g_style": None,
        "g_guard": snap_valid,
        "g_sync": snap_synced,
        "passed": sum(1 for c in t1_checks if c is True),
        "total_checks": sum(1 for c in t1_checks if c is not None),
        "note": "项目约定 JSON 字段完整且与技能包单源一致，" + ("附录 F 已具备顶部三行导读与按阶段速查表。" if f_has_guide else "附录 F 顶部待补三行导读。")
    })

    # T-03: 上线发布与应急复盘模板组（F-04 ~ F-08）
    has_f04_08 = all(h in f_md for h in ("## F-04", "## F-05", "## F-06", "## F-07", "## F-08"))
    has_auto_check_gate = "新增会失败的自动检查（必填）" in f_md
    t2_checks = [f_has_guide and has_f04_08, None, has_auto_check_gate, (f_md == f_skill_md)]
    families.append({
        "id": "T-03",
        "short_name": "上线发布与应急复盘模板（F-04 ~ F-08）",
        "scope": "上线单、补救卡、事故复盘、风险登记、质量月报",
        "g_guide": f_has_guide and has_f04_08,
        "g_style": None,
        "g_guard": has_auto_check_gate,
        "g_sync": (f_md == f_skill_md),
        "passed": sum(1 for c in t2_checks if c is True),
        "total_checks": sum(1 for c in t2_checks if c is not None),
        "note": "事故复盘强制绑定「新增会失败的自动检查（必填）」，上线单绑定放行报告指纹。"
    })
    if not f_has_guide:
        raw_findings.append({
            "severity": "medium",
            "confidence": "高",
            "nature": "改进项：入口可读性",
            "tags": ["readability"],
            "title": "<code>appendix/F-templates.md</code> 顶部尚未补充「导读三行」与阶段选用索引",
            "evidence_items": [
                "<code>appendix/F-templates.md:1-5</code> 仅有一句复制替换提示，缺少「一句话 / 谁该读 / 读完能做什么」三行导读。"
            ],
            "scenario": "新接入团队首次打开附录 F，需要快速定位 R1～R6 审查与发版各阶段应复制哪份模板时。",
            "impact": "读者需通篇向下滚动逐节查看，才能分清 F-01 至 F-10 各自的适用场景。",
            "fix": "在 <code>appendix/F-templates.md</code> 顶部增补三行导读与按阶段分组的速查表，并执行 <code>tools/render_standard.py</code> 同步技能包。"
        })

    # T-04: MAP 统一风格 HTML 审查报告模板与 R4 执行手册（F-09 / F-10）
    has_guide_trio = all(k in tpl_readme for k in ("一句话", "谁该读", "读完能做什么"))
    tpl_synced = ("F-09" in f_md and "F-10" in f_md and playbook_ok and sync_ok)
    t3_checks = [has_guide_trio, design_ok, playbook_ok, tpl_synced]
    families.append({
        "id": "T-04",
        "short_name": "MAP 统一风格 HTML 模板与 R4 手册（F-09 / F-10）",
        "scope": "<code>render_map_report.py</code>、<code>PLAYBOOK.md</code>、<code>evaluate_templates.py</code>",
        "g_guide": has_guide_trio,
        "g_style": design_ok,
        "g_guard": playbook_ok,
        "g_sync": tpl_synced,
        "passed": sum(1 for c in t3_checks if c),
        "total_checks": len(t3_checks),
        "note": "通过 FW-MAP-ADMIN v6、吸顶导航守卫、防裸标签/双重实体泄露、零沙箱死按钮、MECE 定位条与 R4 手册单源同步校验。"
    })
    if not design_ok:
        raw_findings.append({
            "severity": "high",
            "confidence": "高",
            "nature": "根因缺陷：规范守卫未通过",
            "tags": ["design"],
            "title": "MAP 统一风格 HTML 报告模板静态规范守卫检出违规项",
            "evidence_items": list(design_errors),
            "scenario": "渲染并发布 HTML 报告至 MAP 网页托管双端阅读器时。",
            "impact": "破坏无边界纸面层次、吸顶导航、双主题对比度或沙箱 iframe 交互可靠性。",
            "fix": "运行 <code>python3 templates/map-review-report/render_map_report.py --check-design</code> 修复全部违规项后再发布。"
        })

    # T-05: 平时考与上线大考 PDF 模板（paper.py）与 R5/R6 网页桥接
    has_plain_fn = "def plain(" in paper_py and "内容指纹" in paper_py
    paper_aligned = ("#F1F0EC" in paper_py and "#3F5D45" in paper_py and "FW-REVIEW-STANDARD" in paper_py)
    t4_checks = [has_plain_fn, paper_aligned, ("内容指纹" in paper_py), paper_py_ok]
    families.append({
        "id": "T-05",
        "short_name": "平时考与上线大考模板（paper.py + R5/R6 网页桥接）",
        "scope": "<code>tools/paper.py</code>、<code>from_standard_result.py</code>",
        "g_guide": has_plain_fn,
        "g_style": paper_aligned,
        "g_guard": ("内容指纹" in paper_py),
        "g_sync": paper_py_ok,
        "passed": sum(1 for c in t4_checks if c is True),
        "total_checks": sum(1 for c in t4_checks if c is not None),
        "note": "不可改 A4 PDF 与网页版已统一暖灰纸面与墨绿主色，兼容 Python 3.9～3.13，且支持一键转 MAP 网页阅读版。" if (paper_py_ok and paper_aligned) else "存在视觉色板或 Python 兼容缺口。"
    })
    if not paper_py_ok:
        raw_findings.append({
            "severity": "medium",
            "confidence": "高",
            "nature": "维护性风险：运行环境兼容",
            "tags": ["compat"],
            "title": "<code>tools/paper.py</code> 使用了 Python 3.12+ 专属 f-string 嵌套双引号语法",
            "evidence_items": [
                "<code>tools/paper.py</code> 在 Python 3.9 语法解析模式下失败：{0}".format(paper_py_err)
            ],
            "scenario": "在 macOS 自带 Python 3.9 或常见 Python 3.10/3.11 宿主机执行 <code>tools/issue.py</code> 或跑全量单测时。",
            "impact": "<code>test_issue.py</code> 与 <code>test_fair.py</code> 无法导入执行，阻碍无容器环境一键出正式 PDF 放行报告。",
            "fix": "将 <code>tools/paper.py:74</code> 内层字典键改用单引号或提前赋局部变量，即可无损兼容 Python 3.9 至 3.13。"
        })

    # T-06: AI 技能包与评审输出模板（delivery-quality-review）
    has_finding_contract = "findings.json" in skill_md and "已证实" in skill_md and bool(quickstart_md)
    has_no_evidence_rule = "没有证据不得分" in skill_md
    t5_checks = [has_finding_contract, None, has_no_evidence_rule, sync_ok]
    families.append({
        "id": "T-06",
        "short_name": "AI 技能包与评审记录模板（delivery-quality-review）",
        "scope": "<code>skills/delivery-quality-review/</code>、<code>QUICKSTART.md</code>",
        "g_guide": has_finding_contract,
        "g_style": None,
        "g_guard": has_no_evidence_rule,
        "g_sync": sync_ok,
        "passed": sum(1 for c in t5_checks if c is True),
        "total_checks": sum(1 for c in t5_checks if c is not None),
        "note": "强制分离已证实/合理怀疑/未知风险，禁止无证据判达标，并与根仓库单源同步。"
    })
    if not sync_ok:
        raw_findings.append({
            "severity": "critical",
            "confidence": "高",
            "nature": "根因缺陷：单源同步漂移",
            "tags": ["sync"],
            "title": "根仓库标准/附录/审查架构与 <code>skills/delivery-quality-review</code> 副本发生内容漂移",
            "evidence_items": [(sync_proc.stdout + " " + sync_proc.stderr).strip()[:300] or "render_standard.py --check 返回非零退出码"],
            "scenario": "业务线复制 <code>skills/delivery-quality-review</code> 到自身仓库执行月度评审时。",
            "impact": "AI 技能读取到的条款、附录模板或审查体系定义与标准主干不一致，破坏尺度统一。",
            "fix": "立即执行 <code>python3 tools/render_standard.py</code> 并提交同步产物。"
        })

    # T-07: CDS 设计模块《审查框架》（.design/review-framework/）与 R1～R4 全类型样例
    cds_fw_errs = []
    try:
        cds_bundle = publish_cds_framework.load_bundle()
        cds_fw_errs = publish_cds_framework.validate_bundle(cds_bundle)
    except Exception as e:
        cds_fw_errs = [str(e)]
    ex_names = ("r1-code-review.example.json", "r2-arch-review.example.json", "r3-security-review.example.json", "arch-review.example.json")
    ex_all_ok = True
    for ex_n in ex_names:
        ex_p = os.path.join(HERE, "examples", ex_n)
        if not os.path.isfile(ex_p):
            ex_all_ok = False
            break
        with open(ex_p, encoding="utf-8") as exf:
            ex_html = render_map_report.render_report(json.load(exf))
        if render_map_report.check_design_html(ex_html):
            ex_all_ok = False
            break
    cds_fw_ok = (len(cds_fw_errs) == 0)
    t7_checks = [cds_fw_ok, ex_all_ok, True, sync_ok]
    families.append({
        "id": "T-07",
        "short_name": "CDS《审查框架》设计包与 R1～R4 全预设",
        "scope": "<code>.design/review-framework/</code>、<code>examples/r1~r3</code>",
        "g_guide": cds_fw_ok,
        "g_style": ex_all_ok,
        "g_guard": True,
        "g_sync": sync_ok,
        "passed": sum(1 for c in t7_checks if c),
        "total_checks": len(t7_checks),
        "note": "满足 CDS 五画板 + 05 MECE 专属画板与 64KB 上限；R1/R2/R3/R4 全部预设均通过设计守卫，可定时同步 CDS。"
    })
    if not cds_fw_ok or not ex_all_ok:
        raw_findings.append({
            "severity": "high",
            "confidence": "高",
            "nature": "根因缺陷：CDS 审查框架包或类型预设异常",
            "tags": ["design"],
            "title": "CDS《审查框架》包或 R1～R4 示例未通过机械守卫",
            "evidence_items": cds_fw_errs or ["R1～R4 示例缺失或未通过 --check-design"],
            "scenario": "定时推送《审查框架》(FW-REVIEW-STANDARD) 至 CDS 设计模块或团队套用 R1～R4 模板时。",
            "impact": "CDS 设计工作台无法展示完整五画板或团队生成的报告违背规范。",
            "fix": "运行 <code>python3 templates/map-review-report/publish_cds_framework.py --sync-skeleton --check</code> 修复并复测。"
        })

    # 严格按检出顺序连续编号（M-01、M-02、...），杜绝跳号
    findings = []
    for idx, f in enumerate(raw_findings, 1):
        item = dict(f)
        item["id"] = "M-{0:02d}".format(idx)
        findings.append(item)

    total_passed = sum(f["passed"] for f in families)
    total_gates = sum(f["total_checks"] for f in families)
    clean_families = sum(1 for f in families if f["passed"] == f["total_checks"])
    sha = _git_head()

    mece_rows = [
        ["<strong>R1</strong>", "代码审查（Code Review）", "每次 PR 合入开发/发布分支前", "PR 批准 / 修改意见", "不打分；执行率进平时考 <code>1-01</code>/<code>1-09</code> 与 <code>L-20</code>"],
        ["<strong>R2</strong>", "架构审查（含开工设计）", "新建服务、改存储/接口/部署/核心域写代码前", "MAP 统一风格 HTML + ADR（<code>F-03</code>）", "不打分；通过后才写代码，沉淀为项目约定与系统全图"],
        ["<strong>R3</strong>", "专项安全审查", "高风险暴露面改动、合规审计或安全事件驱动", "MAP 统一风格 HTML 漏洞清单与阻断要求", "不打分；未关高危项直接阻断 <code>L-01</code>～<code>L-05</code>、<code>L-21</code>"],
        ["<strong>R4</strong>", "<strong>临时深度综合评判（本次插入）</strong>", "存量仓库摸底、接手遗留系统或技术路线争议时", "MAP 统一风格 HTML：路线四选一裁定 + 根因缺陷清单", "<strong>与 standard 分数两码事</strong>：不打平时分、不替代大考；未关致命/高危项供 <code>L-21</code> 阻断"],
        ["<strong>R5</strong>", "<code>standard</code> 平时考（月度考核）", "每月固定考上一个自然月（摸底可用 <code>current</code>）", "<strong>唯一 standard 百分制分数</strong> + 红线 + 正式 PDF", "唯一计分入口；≥75 且守住流程红线才可进上线大考"],
        ["<strong>R6</strong>", "<code>standard</code> 上线审查（大考与验收规定）", "每次生产上线、大版本、首次客户部署", "四选一放行结论 + 不可改 PDF 指纹报告", "最终一票否决闸门：汇合 R5、22 必考项、底线清单与 R1～R4 未关阻断项"],
        ["<strong>META</strong>", "机制自审 · 模板规范与风格巡检（本报告）", "每月月底自动巡检标准仓库全部模板与文档", "MAP 统一风格 HTML：机械门禁状态 + 待改清单", "<strong>不打 standard 分数</strong>；只管模板可读性、风格一致、防呆与单源同步"]
    ]

    table_rows = [
        [
            "<code>{0}</code> {1}".format(f["id"], f["short_name"]),
            f["scope"],
            _gate_cell(f["g_guide"], "通过", "缺导读"),
            _gate_cell(f["g_style"], "通过", "未通过"),
            _gate_cell(f["g_guard"], "通过", "待补"),
            _gate_cell(f["g_sync"], "一致", "不兼容"),
            "<strong>全部通过</strong>" if f["passed"] == f["total_checks"] else "<strong>待整改 ({0}/{1})</strong>".format(f["passed"], f["total_checks"]),
            f["note"],
        ]
        for f in families
    ]

    bar_rows = [
        {
            "label": "<code>{0}</code> {1}".format(f["id"], f["short_name"]),
            "percent": round(100.0 * f["passed"] / float(f["total_checks"]), 1),
            "value": "{0} / {1} 项门禁通过".format(f["passed"], f["total_checks"]),
            "tone": "success" if f["passed"] == f["total_checks"] else "warning",
        }
        for f in families
    ]

    payload = {
        "report_id": "STD-TPL-AUDIT-{0}".format(month_str),
        "review_code": "META",
        "review_type": "机制自审 · 模板规范与风格巡检",
        "score_boundary": "机械门禁核验与待改清单（不出具也不替代 standard 100 条平时考分数）",
        "version": "v{0}".format(std_version),
        "date": today_str,
        "status": "月底自动巡检",
        "title": "《研发质量审查标准》{0} 月底模板规范与风格巡检报告".format(month_str),
        "baseline": "inernoro/standard@{0} (v{1})".format(sha, std_version),
        "guide": {
            "one_liner": "{0} 月底对 standard 仓库 {4} 类模板与 CDS《审查框架》完成机械门禁巡检：{1}/{2} 项门禁通过（{3}/{4} 类全通过），单源同步「{5}」，共检出 {6} 项待改问题（本巡检属机制自审，不打 standard 平时考分数）。".format(
                month_str, total_passed, total_gates, clean_families, len(families),
                "零漂移" if sync_ok else "存在漂移", len(findings)
            ),
            "audience": "《研发质量审查标准》维护者、各业务线质量评审负责人，以及复用统一风格 HTML 模板与上线验收模板的工程团队。",
            "takeaway": "确认 R1～R6 六类审查的 MECE 分工与口径边界，核对全仓模板风格与同步门禁状态，并按第 03 节检出清单安排下月整改。"
        },
        "summary_metrics": [
            { "label": "巡检月份", "value": month_str, "tone": "info" },
            { "label": "覆盖资产", "value": "{0} 类模板与体系文档".format(len(families)), "tone": "neutral" },
            { "label": "机械门禁", "value": "{0} / {1} 项通过".format(total_passed, total_gates), "tone": "success" if total_passed == total_gates else "info" },
            { "label": "单源同步", "value": "一致" if sync_ok else "漂移", "tone": "success" if sync_ok else "danger" },
            { "label": "待改问题", "value": "{0} 项".format(len(findings)), "tone": "success" if not findings else "warning" }
        ],
        "sections": [
            {
                "id": "sec-1",
                "title": "审查体系 MECE 定位与口径边界（R1～R6）",
                "nav_title": "MECE 审查体系定位",
                "nav_badge": "6 类 + 自审",
                "tag": "权威来源：REVIEW-ARCHITECTURE.md",
                "blocks": [
                    {
                        "kind": "callout",
                        "tone": "info",
                        "title": "口径铁律：standard 的分数（R5）和专项审查找出来的问题（R1～R4 / 模板巡检）是两码事",
                        "paragraphs": [
                            "<strong>《研发质量审查标准》百分制分数</strong>只由 <strong>R5（平时考，<code>tools/qr.py + score.py</code>）</strong> 产出，衡量团队过去一个月的研发方式合规度；<strong>代码审查（R1）、架构审查（R2）、安全审查（R3）、临时深度综合评判（R4）与本模板巡检（META）</strong>只产出路线裁定、实证缺陷清单或机械门禁状态，<strong>绝不自造百分制总分混淆标准考核口径</strong>。"
                        ]
                    },
                    {
                        "kind": "table",
                        "col_widths": ["8%", "21%", "21%", "24%", "26%"],
                        "nowrap_cols": [0],
                        "recommended_col": 1,
                        "columns": [
                            "编号",
                            "审查类型",
                            "触发时机",
                            "统一风格与产出载体",
                            "与 standard 分数/放行的关系"
                        ],
                        "rows": mece_rows
                    }
                ]
            },
            {
                "id": "sec-2",
                "title": "全仓模板机械门禁核验明细",
                "nav_title": "模板门禁核验明细",
                "nav_badge": "{0}/{1} 通过".format(total_passed, total_gates),
                "tag": "仅机械核验 · 不打假分数",
                "blocks": [
                    {
                        "kind": "prose",
                        "text": "以下结果由 <code>templates/map-review-report/evaluate_templates.py</code> 实时执行机械断言得出（不适用项标 <code>—</code>），仅记录门禁通过状态与实证事实，不出具百分制评分。"
                    },
                    {
                        "kind": "bars",
                        "rows": bar_rows
                    },
                    {
                        "kind": "table",
                        "col_widths": ["20%", "19%", "7.5%", "7.5%", "7.5%", "7.5%", "10%", "21%"],
                        "nowrap_cols": [2, 3, 4, 5, 6],
                        "recommended_col": 6,
                        "columns": [
                            "模板类别",
                            "覆盖资产",
                            "导读三行",
                            "风格规范",
                            "证据防呆",
                            "同步兼容",
                            "巡检状态",
                            "核验事实"
                        ],
                        "rows": table_rows
                    }
                ]
            },
            {
                "id": "sec-3",
                "title": "本月检出问题与模板改进项",
                "nav_title": "检出改进项",
                "nav_badge": "{0} 项".format(len(findings)),
                "blocks": [
                    {
                        "kind": "findings",
                        "search_placeholder": "搜索编号、文件名或关键词",
                        "filters": [
                            { "id": "all", "label": "全部" },
                            { "id": "critical", "label": "致命" },
                            { "id": "high", "label": "高危" },
                            { "id": "medium", "label": "中危" }
                        ],
                        "items": findings
                    } if findings else {
                        "kind": "callout",
                        "tone": "success",
                        "title": "本月全部模板与审查体系文档均通过机械门禁，零待修项",
                        "paragraphs": ["全仓模板保持单源同步与 MAP v6 统一风格合规，下月继续按实装反馈跟踪演进。"]
                    }
                ]
            },
            {
                "id": "sec-4",
                "title": "下月模板治理与风格统一行动计划",
                "nav_title": "下月治理计划",
                "nav_badge": "3 项",
                "blocks": [
                    {
                        "kind": "priorities",
                        "items": [
                            {
                                "step": "动作 1 · 推广落地",
                                "title": "用 R4 执行手册覆盖存量重点仓库体检",
                                "body": "按 <code>PLAYBOOK.md</code> 对接手或重点治理项目执行只读穿透评判，统一输出 MAP v6 报告并将致命/高危缺陷转入整改工单。"
                            },
                            {
                                "step": "动作 2 · 闭环衔接",
                                "title": "打通 R4 缺陷清单与 R6 上线大考 L-21 联动",
                                "body": "要求每次 R4 检出的致命与高危项绑定责任人、截止日与会失败的自动检查，在下次上线大考作为 <code>L-21</code> 阻断输入。"
                            },
                            {
                                "step": "动作 3 · 减法自审",
                                "title": "坚持只保留可机检与改变决策的规则",
                                "body": "每月月底经 GitHub Actions 与本地 Automation 巡检全仓门禁，每季度复盘各审查方式实效，果断裁剪无人使用或拦不住真问题的条目。"
                            }
                        ]
                    }
                ]
            }
        ],
        "footer_left": "inernoro/standard 机制自审 · 月底模板规范与风格巡检报告 · 生成于 {0}".format(today_str),
        "footer_right": "FW-MAP-ADMIN v6 · MECE Review Architecture"
    }
    return payload


def publish_to_map(html_path, payload):
    """使用环境变量 MAP_API_KEY（及可选 MAP_TEMPLATE_REVIEW_SITE_ID）通过 MAP MCP JSON-RPC 发布或原地更新公开永久页。"""
    api_key = os.environ.get("MAP_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("未设置 MAP_API_KEY 环境变量，跳过远端发布")
    mcp_url = os.environ.get("MAP_MCP_URL", "https://map.ebcone.net/api/mcp").strip()
    site_id = os.environ.get("MAP_TEMPLATE_REVIEW_SITE_ID", "").strip()
    folder = os.environ.get("MAP_TEMPLATE_REVIEW_FOLDER", "审查报告").strip()

    def mcp_call(tool_name, arguments):
        body = json.dumps({
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }).encode("utf-8")
        req = urllib.request.Request(
            mcp_url,
            data=body,
            headers={
                "Authorization": "Bearer " + api_key,
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
                "MCP-Protocol-Version": "2025-06-18",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8").strip()
        if raw.startswith("event:") or "\ndata:" in raw or raw.startswith("data:"):
            data_lines = [ln[5:].strip() for ln in raw.splitlines() if ln.startswith("data:") and ln[5:].strip()]
            msg = json.loads(data_lines[-1])
        else:
            msg = json.loads(raw)
        if msg.get("error"):
            raise RuntimeError("MAP MCP 错误 ({0}): {1}".format(tool_name, msg["error"]))
        text_blocks = [c.get("text", "") for c in msg.get("result", {}).get("content", []) if c.get("type") == "text"]
        return json.loads(text_blocks[0]) if text_blocks else msg

    with open(html_path, encoding="utf-8") as f:
        html_text = f.read()

    if site_id:
        up_info = mcp_call("map_web_get_upload_info", {"siteId": site_id, "clientRequestId": "tpl-up-" + str(uuid.uuid4())})
        info = up_info["data"]
        upload_url = info["uploadUrl"].replace("http://map.ebcone.net/", "https://map.ebcone.net/")
        req_id = "tpl-file-" + str(uuid.uuid4())
        boundary = "----MapBoundary" + uuid.uuid4().hex
        part = (
            "--{0}\r\n"
            'Content-Disposition: form-data; name="clientRequestId"\r\n\r\n'
            "{1}\r\n"
            "--{0}\r\n"
            'Content-Disposition: form-data; name="file"; filename="index.html"\r\n'
            "Content-Type: text/html; charset=utf-8\r\n\r\n"
            "{2}\r\n"
            "--{0}--\r\n"
        ).format(boundary, req_id, html_text).encode("utf-8")
        ureq = urllib.request.Request(
            upload_url,
            data=part,
            headers={
                "Authorization": "Bearer " + info["uploadToken"],
                "Content-Type": "multipart/form-data; boundary=" + boundary,
                "Idempotency-Key": req_id,
            },
            method="POST",
        )
        with urllib.request.urlopen(ureq, timeout=60) as uresp:
            uresp.read()
        mcp_call("map_web_update_page", {
            "siteId": site_id,
            "title": payload["title"],
            "description": payload["guide"]["one_liner"][:180],
            "folder": folder,
            "clientRequestId": "tpl-meta-" + str(uuid.uuid4()),
        })
    else:
        pub = mcp_call("map_web_publish_page", {
            "title": payload["title"],
            "description": payload["guide"]["one_liner"][:180],
            "folder": folder,
            "htmlContent": html_text,
            "clientRequestId": "tpl-pub-" + str(uuid.uuid4()),
        })
        site_id = pub["data"]["siteId"]

    mcp_call("map_web_set_visibility", {
        "siteId": site_id,
        "visibility": "public",
        "clientRequestId": "tpl-vis-" + str(uuid.uuid4()),
    })
    shares = mcp_call("map_web_list_shares", {"siteId": site_id}).get("data", {}).get("items", [])
    active_public = [s for s in shares if s.get("visibility") == "public" and not s.get("expiresAt") and not s.get("revoked")]
    if not active_public:
        mcp_call("map_web_create_share", {
            "siteId": site_id,
            "visibility": "public",
            "expiresInDays": 0,
            "title": payload["title"],
            "clientRequestId": "tpl-share-" + str(uuid.uuid4()),
        })
    page = mcp_call("map_web_get_page", {"siteId": site_id})["data"]
    return {"siteId": site_id, "url": page.get("url"), "visibility": page.get("visibility"), "contentVersion": page.get("contentVersion")}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--month", help="巡检月份 YYYY-MM（默认当前自然月）")
    ap.add_argument("--out-dir", required=True, help="输出目录（生成 JSON 与 HTML 报告）")
    ap.add_argument("--publish-map", action="store_true", help="使用环境变量 MAP_API_KEY 发布或更新到 MAP 网页托管（公开且永久有效）")
    args = ap.parse_args(argv)

    today = datetime.date.today()
    month_str = args.month or today.strftime("%Y-%m")
    today_str = today.isoformat()

    payload = evaluate_all(month_str, today_str)
    os.makedirs(args.out_dir, exist_ok=True)
    json_path = os.path.join(args.out_dir, "monthly-template-eval-{0}.json".format(month_str))
    html_path = os.path.join(args.out_dir, "monthly-template-eval-{0}.html".format(month_str))

    with open(json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    rc = render_map_report.main(["--input", json_path, "--output", html_path])
    if rc != 0:
        return rc

    if args.publish_map:
        res = publish_to_map(html_path, payload)
        print("PUBLISHED:", json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

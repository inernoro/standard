"""评审记录 review.json：谁评的、有没有利益冲突、项目方提了什么异议、有没有作弊。由 qr.py 生成空表，issue.py 出报告前核对。"""
import re
NO = "没有"
BLANK = {
 "note": "reviewers：每个参与评审的人或工具写一条。conflict 写“没有”，或写明是什么关系（参与开发、上下级、收益挂钩、开发和评审用了同一个 AI 会话）。objections：项目方的异议。void：发现泄题、抄答案、伪造证据、识别评测环境、硬编码答案时填写，这一轮作废。",
 "reviewers": [{"name": "", "role": "评审", "conflict": ""}],
 "objections": [],
 "objection_example": {"item": "1-01", "by": "谁提的", "date": "YYYY-MM-DD", "reason": "哪里不对，新证据是什么", "second": "复核的人，不能是原来的评审", "second_conflict": "没有", "decision": "维持 或 改判", "why": "复核怎么判断的", "decided": "YYYY-MM-DD"},
 "void": {"reason": "", "evidence": ""},
}
DAY = re.compile(r"\d{4}-\d\d-\d\d")
def t(x, k): return str((x or {}).get(k) or "").strip() if isinstance(x, dict) else ""

def check(V, ids, script_only=False):
    """返回错误列表。script_only：结论全部由脚本得出，没有人为判断，利益冲突不影响结论，但仍要披露。"""
    if not V: return ["没有 review.json。重新运行 tools/qr.py 会生成空表，填好评审人和利益冲突再出报告"]
    e, rs = [], [r for r in V.get("reviewers") or [] if isinstance(r, dict)]; names = {t(r, "name") for r in rs if t(r, "name")}
    if not names: e.append("review.json 没写评审人")
    for r in rs:
        if t(r, "name") and not t(r, "conflict"): e.append(f"{t(r, 'name')}：没有说明有没有利益冲突")
        if not t(r, "name") and t(r, "conflict"): e.append("有一条利益冲突没写是谁")
    if names and not e and not script_only and not any(t(r, "conflict") == NO for r in rs): e.append("每个评审人都有利益冲突，要安排一位没有冲突的人复核后才能出报告")
    for n, o in enumerate(V.get("objections") or [], 1):
        w = f"第 {n} 条异议"
        for k, v in (("item", "针对哪一条"), ("by", "谁提的"), ("reason", "理由")):
            if not t(o, k): e.append(f"{w}没写{v}")
        if t(o, "item") and t(o, "item") not in ids: e.append(f"{w}的编号 {t(o, 'item')} 不存在")
        if not DAY.fullmatch(t(o, "date")): e.append(f"{w}没写日期（YYYY-MM-DD）")
        if t(o, "decision") not in ("维持", "改判"): e.append(f"{w}还没有复核结果，处理完才能出新报告"); continue
        if not t(o, "second"): e.append(f"{w}没写谁复核的")
        elif t(o, "second") in names: e.append(f"{w}由原来的评审 {t(o, 'second')} 复核，要换另一位")
        if t(o, "second_conflict") != NO: e.append(f"{w}的复核人没有说明“没有”利益冲突")
        if not t(o, "why"): e.append(f"{w}没写复核理由")
        if not DAY.fullmatch(t(o, "decided")) or t(o, "decided") < t(o, "date"): e.append(f"{w}的复核日期不对")
    v = V.get("void") or {}
    if bool(t(v, "reason")) != bool(t(v, "evidence")): e.append("作废要同时写原因和证据")
    return e

def void(V): v = (V or {}).get("void") or {}; return f"{t(v, 'reason')}。证据：{t(v, 'evidence')}" if t(v, "reason") and t(v, "evidence") else ""

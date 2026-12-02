#!/usr/bin/env python3
"""统一算分：python tools/score.py <输出目录>
读入 check-results.json（脚本结论）和 manual.json（评审填写的人工结论），按标准算出唯一的分数、等级和红线，
写出 score.json 和 report-draft.md。分数只能由这个脚本算，评审不手算。
目录里有 gate.json（由 qr.py --launch 生成）时，再读 launch.json，给出唯一的上线结论，写出 launch-result.json 和 launch-report.md。

规则（与标准第三节一致）：
- 脚本已判的“达标／未达标／证据未提供／不适用”是最终结论，manual.json 不能改；脚本判错了就修脚本。
- 其余条目必须在 manual.json 里有结论（达标／未达标／证据未提供）和证据，缺一条就报错，不出分。
- “不适用”只由脚本按仓库事实认定（没有前端、单主干），评审不能自己标。
- 每条有权重（关键 3、重要 2、基础 1，见 criteria.json）。分数 = 达标条目的权重之和 ÷ 适用条目的权重之和 × 100；同一件事造成两条没做到的，只扣权重高的一条，另一条不进分母（criteria.json 的 same_cause）；红线任一未达标，等级最高“待改进”；证据未提供超过 10 条，只出分、不定级。"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate  # noqa: E402
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FINAL = ("达标", "未达标", "证据未提供", "不适用")
MANUAL_OK = ("达标", "未达标", "证据未提供")

def not_applicable(C, S):
    """不适用只看仓库事实。返回 {编号: 原因}。"""
    langs = S.get("languages", {}); has_fe = any(l in langs for l in ("Vue", "TypeScript", "JavaScript")) or S.get("has_frontend") is True; na = {}
    if not S.get("dev_sha"): na.update({i: "按仓库事实认定（单主干）" for i in C["not_applicable"]["single_trunk"]})
    if not has_fe: na.update({i: "按仓库事实认定（没有前端）" for i in C["not_applicable"]["no_frontend"]})
    return na

def same_cause(C, final):
    """同一件事造成的，只扣一次。返回 {不再扣分的编号: (已经扣分的编号, 说明)}。
    一条最多免掉不超过自己权重的同源条目，这样改好任何一条，分数都不会变低。"""
    W = {it["id"]: it["weight"] for it in C["items"]}; order = list(W); P = C.get("same_cause", {}).get("pairs", []); room, skip = {}, {}          # room：已经扣分的条目还能免掉多少权重
    for i in sorted((i for i in final if final[i]["result"] == "未达标"), key=lambda i: (-W[i], order.index(i))):
        hit = next(((a if b == i else b, why) for a, b, why in P if i in (a, b) and room.get(a if b == i else b, 0) >= W[i]), None)
        if hit: skip[i] = hit; room[hit[0]] -= W[i]
        else: room[i] = W[i]
    return skip

def score(C, CR, M):
    R, S = CR["results"], CR["snapshot"]; errors = []
    na = not_applicable(C, S)
    man = {x["id"]: x for x in M.get("items", [])}
    final = {}
    for it in C["items"]:
        i = it["id"]; r = R.get(i)
        if i in na: final[i] = {"result": "不适用", "evidence": na[i], "by": "脚本"}; continue
        if r and r["result"] in FINAL and r["result"] != "不适用":
            if i in man and man[i].get("result") and man[i]["result"] != r["result"]: errors.append(f"{i}：脚本已判“{r['result']}”，manual.json 不能改成“{man[i]['result']}”（脚本有误请修脚本）")
            final[i] = {"result": r["result"], "evidence": r["evidence"], "reason": r.get("reason"), "by": "脚本"}; continue
        m = man.get(i)
        if not m or m.get("result") not in MANUAL_OK: errors.append(f"{i}：缺少人工结论（只能填 达标／未达标／证据未提供）"); continue
        if not str(m.get("evidence", "")).strip(): errors.append(f"{i}：缺少证据"); continue
        final[i] = {"result": m["result"], "evidence": m["evidence"], "by": "人工"}
    if errors: return None, errors
    app = [i for i in final if final[i]["result"] != "不适用"]; skip = same_cause(C, final); counted = [i for i in app if i not in skip]
    passed = [i for i in app if final[i]["result"] == "达标"]
    missing = [i for i in app if final[i]["result"] == "证据未提供"]
    W = {it["id"]: it["weight"] for it in C["items"]}; pts = lambda ids: sum(W[i] for i in ids)
    sc = round(100 * pts(passed) / pts(counted), 1) if app else 0.0
    grade = next(g["name"] for g in C["grades"] if sc >= g["min"])
    red_fail = [i for i in C["red_lines"] if final.get(i, {}).get("result") != "达标" and final.get(i, {}).get("result") != "不适用"]
    order = [g["name"] for g in C["grades"]]
    if red_fail and order.index(grade) < order.index(C["red_line_grade_cap"]): grade = C["red_line_grade_cap"]
    if len(missing) > 10: grade = "材料不足，不定级"
    cats = []
    for cat in C["categories"]:
        ids = [it["id"] for it in C["items"] if it["category"] == cat["id"]]
        on = [i for i in ids if final[i]["result"] != "不适用"]
        cats.append({"id": cat["id"], "name": cat["name"], "points": pts([i for i in on if final[i]["result"] == "达标"]), "points_total": pts([i for i in on if i not in skip]), "total": len(ids), "pass": sum(final[i]["result"] == "达标" for i in ids),
                     "fail": sum(final[i]["result"] == "未达标" for i in ids), "missing": sum(final[i]["result"] == "证据未提供" for i in ids), "na": sum(final[i]["result"] == "不适用" for i in ids)})
    cram = [i for i in final if (final[i].get("reason") or "").startswith("期内整改")]
    todo = sorted((i for i in app if final[i]["result"] == "未达标" and i not in skip), key=lambda i: (-W[i], i not in C["red_lines"], list(W).index(i)))
    return {"score": sc, "grade": grade, "points": pts(passed), "points_applicable": pts(counted), "same_cause": {k: list(v) for k, v in skip.items()}, "points_missing": pts(missing), "fix_order": todo, "passed": len(passed), "applicable": len(app), "evidence_missing": missing, "red_lines_failed": red_fail,
            "in_period_fixes": cram, "late_changes": S.get("late_changes", []), "categories": cats, "items": final, "standard_version": C["version"], "snapshot": S}, []

def report(res, C, header):
    Q = {it["id"]: it["question"] for it in C["items"]}; W = {it["id"]: it["weight"] for it in C["items"]}
    L = ["# 研发质量评审报告（草稿）", "", "> **评审快照**：" + header, f"> 标准 v{res['standard_version']} · 分数由 tools/score.py 计算", "",
         "## 分数", "", "| 项目 | 结果 |", "|---|---|", f"| 分数 | 权重 {res['points']} ÷ {res['points_applicable']} × 100 = **{res['score']}** |", f"| 达标条数 | {res['passed']} / {res['applicable']} |", f"| 等级 | {res['grade']} |",
         f"| 红线未达标 | {'、'.join(res['red_lines_failed']) or '无'} |", f"| 证据未提供 | {len(res['evidence_missing'])} 条：{'、'.join(res['evidence_missing']) or '无'}（不是已确认的缺陷） |",
         f"| 同一件事不重复扣分 | {'、'.join(f'{k}（和 {v[0]} 同源）' for k, v in res['same_cause'].items()) or '无'} |", f"| 期内整改（本期不计分） | {'、'.join(res['in_period_fixes']) or '无'} |", "", "## 十个方面", "", "| 方面 | 得分（权重） | 达标条数 | 未达标 | 证据未提供 | 不适用 |", "|---|---:|---:|---:|---:|---:|"]
    L += [f"| {c['id']} {c['name']} | {c['points']}/{c['points_total']} | {c['pass']}/{c['total']} | {c['fail']} | {c['missing']} | {c['na']} |" for c in res["categories"]]
    if res["late_changes"]:
        L += ["", "## 临时整改迹象", "", "评审期最后 7 天修改了下列规范类文件。它们不直接扣分，但下一期会重点复核这些改动是否持续生效：", ""] + [f"- {x}" for x in res["late_changes"][:40]]
    L += ["", "## 最要紧的问题（评审填写，不超过 5 个）", "", "每个问题写四段：我们看到了什么／证据／这意味着什么／怎么改（谁、做什么、做到什么算完成）。", "", "## 先改哪几条（按权重排，前 10 条）", ""] + [f"{n}. {i}（权重 {W[i]}）{Q[i]}" for n, i in enumerate(res["fix_order"][:10], 1)] + ["", "## 逐条结果", "", "| 编号 | 权重 | 问题 | 结论 | 依据 | 判定方 |", "|---|---:|---|---|---|---|"]
    for i, r in res["items"].items():
        L.append(f"| {i} | {W[i]} | {Q[i]} | {r['result']}{'（' + r['reason'] + '）' if r.get('reason') else ''} | {str(r['evidence']).replace('|', '/')[:160]} | {r['by']} |")
    return "\n".join(L) + "\n"

def main(out):
    C = json.load(open(os.path.join(ROOT, "standard", "criteria.json"), encoding="utf-8"))
    CR = json.load(open(os.path.join(out, "check-results.json"), encoding="utf-8"))
    mp = os.path.join(out, "manual.json"); M = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else {"items": []}
    res, errors = score(C, CR, M)
    if errors:
        print(f"不能出分：{len(errors)} 处问题"); [print(" -", e) for e in errors[:60]]; sys.exit(1)
    json.dump(res, open(os.path.join(out, "score.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    hp = os.path.join(out, "snapshot-header.txt"); header = open(hp, encoding="utf-8").read().strip() if os.path.exists(hp) else ""
    open(os.path.join(out, "report-draft.md"), "w", encoding="utf-8").write(report(res, C, header))
    print(f"分数 {res['score']}（权重 {res['points']}/{res['points_applicable']}，达标 {res['passed']}/{res['applicable']} 条），等级 {res['grade']}，红线未达标 {len(res['red_lines_failed'])} 条 → {os.path.join(out, 'report-draft.md')}")
    gp = os.path.join(out, "gate.json")
    if not os.path.exists(gp): return
    F, L = json.load(open(gp, encoding="utf-8")), json.load(open(os.path.join(out, "launch.json"), encoding="utf-8"))
    v, errors = gate.decide(C, res, F, L)
    if errors:
        print(f"不能出上线结论：{len(errors)} 处问题"); [print(" -", e) for e in errors]; sys.exit(1)
    json.dump(v, open(os.path.join(out, "launch-result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "launch-report.md"), "w", encoding="utf-8").write(gate.report(v, C))
    print(f"上线结论：{v['verdict']}（{v['commit'][:12]}）→ {os.path.join(out, 'launch-report.md')}")

if __name__ == "__main__":
    if len(sys.argv) != 2: print(__doc__); sys.exit(2)
    main(sys.argv[1])

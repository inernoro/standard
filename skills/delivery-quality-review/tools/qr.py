#!/usr/bin/env python3
"""一键评审入口：给出仓库路径，自动生成快照、跑公共检查、生成人工判定清单。
用法：
  python tools/qr.py <仓库路径>                      评审上一个自然月（默认）
  python tools/qr.py <仓库路径> --month 2026-11      指定评审月
  python tools/qr.py <仓库路径> --current [--days 30] 直接评审当前版本（PR 取最近 N 天）
  python tools/qr.py <仓库路径> --launch <标签或提交>  上线大考：照常评审上一个自然月，再针对准备上线的提交生成必考项清单 launch.json
可选：--config <json>（项目约定：缺陷关联方式、分支名、业务规则、核心流程等，见 tools/snapshot.example.json；建议放在被审仓库根目录 .quality-review.json，
      平时从发布分支读取，大考从准备上线的提交读取，不读本地工作区）
      --bank <题库.json>（上线大考必须给：不公开的独立题库，放在被审项目和本仓库之外，见 tools/bank.py）
      --reuse <目录>（同一个月、同一版本已经评审过时，沿用那次填好的人工结论）
      --out <目录>（默认 ./qr-out/<仓库名>-<评审期>）  --no-fetch（不更新远端分支引用）
之后：评审按 manual.json（大考还有 launch.json）逐条填写结论和证据，再运行  python tools/score.py <输出目录>"""
import argparse, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bank, check, gate, review  # noqa: E402

def git(repo, *a):
    p = subprocess.run(["git", "-C", repo, *a], capture_output=True); return p.stdout.decode("utf-8", "replace").strip() if p.returncode == 0 else ""

def detect(repo, remote="origin"):
    """预处理：从仓库本身推断快照，推断不了的留空并在输出里说明。"""
    info = {}
    url = git(repo, "remote", "get-url", remote)
    m = re.search(r"github\.com[:/]+([^/]+)/([^/]+?)(\.git)?$", url)
    info["github"] = f"{m.group(1)}/{m.group(2)}" if m else ""
    head = git(repo, "symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD")
    rel = head.split("/", 1)[1] if "/" in head else ""
    if not rel:
        for b in ("main", "master", "trunk"):
            if git(repo, "rev-parse", "--verify", "-q", f"{remote}/{b}") or git(repo, "rev-parse", "--verify", "-q", b): rel = b; break
    info["release_branch"] = rel
    dev = ""
    for b in ("test", "develop", "dev", "staging"):
        if git(repo, "rev-parse", "--verify", "-q", f"{remote}/{b}"): dev = b; break
    info["dev_branch"] = dev
    return info

def read_json(p):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None

def dump(x, p): json.dump(x, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

SAME = ("month", "mode", "release_sha", "dev_sha", "script_version")
def filled(d):
    """某个输出目录里已经填好的人工结论，连同它对应的快照。"""
    cr, m = read_json(os.path.join(d, "check-results.json")), read_json(os.path.join(d, "manual.json"))
    if not cr or not m: return None, {}
    return {k: cr["snapshot"].get(k) for k in SAME}, {x["id"]: (x["result"], x["evidence"]) for x in m["items"] if x.get("result")}

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo"); ap.add_argument("--month"); ap.add_argument("--current", action="store_true"); ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--launch"); ap.add_argument("--reuse"); ap.add_argument("--bank"); ap.add_argument("--config"); ap.add_argument("--out"); ap.add_argument("--no-fetch", action="store_true"); ap.add_argument("--remote", default="origin")
    a = ap.parse_args()
    if a.launch and (a.month or a.current): sys.exit("大考固定使用上一个自然月的平时分，不能同时指定 --month 或 --current")
    repo = os.path.abspath(a.repo)
    if not git(repo, "rev-parse", "--git-dir"): sys.exit(f"不是 git 仓库：{repo}")
    if not a.no_fetch and git(repo, "remote", "get-url", a.remote):
        subprocess.run(["git", "-C", repo, "fetch", "--prune", "--quiet", a.remote], capture_output=True)   # 只更新远端分支引用，不动工作区
    S = {"repo_path": repo, "remote": a.remote, "tz": "+08:00", **detect(repo, a.remote)}
    commit = ""
    if a.launch:
        commit = next((x for x in (git(repo, "rev-parse", "--verify", "-q", r + "^{commit}") for r in (f"{a.remote}/{a.launch}", a.launch)) if x), "")
        if not commit: sys.exit(f"找不到准备上线的版本：{a.launch}")
    rel = S["release_branch"]
    cfg_ref = commit or next((r for r in (f"{a.remote}/{rel}", rel) if rel and git(repo, "rev-parse", "--verify", "-q", r)), "HEAD")
    cfg_text = git(repo, "show", f"{cfg_ref}:.quality-review.json")
    for cfg in ([json.loads(cfg_text)] if cfg_text else []) + ([json.load(open(a.config, encoding="utf-8"))] if a.config else []):
        S.update({k: v for k, v in cfg.items() if v not in (None, "")})
    S["agreement_source"] = " ＋ ".join(([f"仓库 {cfg_ref[:12]} 的 .quality-review.json"] if cfg_text else []) + ([f"评审另附的 {os.path.basename(a.config)}"] if a.config else []))
    if a.launch: today = gate.today(S["tz"]); S["mode"], S["month"] = "month", gate.last_month(today)
    elif a.current: S["mode"], S["days"] = "current", a.days
    else: S["mode"] = "month"; S["month"] = a.month or S.get("month") or ""
    if not S.get("release_branch"): sys.exit("找不到发布分支：请在 --config 或 .quality-review.json 里写 release_branch")
    period = f"launch-{commit[:12]}" if a.launch else f"current-{a.days}d" if a.current else (S["month"] or "last-month")
    out = os.path.abspath(a.out or os.path.join("qr-out", f"{os.path.basename(repo)}-{period}"))
    os.makedirs(out, exist_ok=True)
    json.dump(S, open(os.path.join(out, "snapshot.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    old, sheet_old = [filled(d) for d in ([out] + ([os.path.abspath(a.reuse)] if a.reuse else []))], read_json(os.path.join(out, "launch.json"))
    c = check.main(os.path.join(out, "snapshot.json"), out)
    now = {k: c.S.get(k) for k in SAME}; carry = {}
    for (snap, got), src in zip(old, ("这个输出目录", "--reuse 目录")):
        if not got: continue
        if snap == now: carry.update(got)
        else: print(f"提示：{src}里已填的 {len(got)} 条人工结论属于另一个版本或月份，没有沿用")
    if old[0][1] and old[0][0] != now: os.replace(os.path.join(out, "manual.json"), os.path.join(out, "manual-old.json"))
    # 人工判定清单：脚本没判的、判为“待人工”的，全部列出，附问题、达标口径、去哪看和脚本给的样本
    C = json.load(open(os.path.join(ROOT, "standard", "criteria.json"), encoding="utf-8"))
    todo = []
    for it in C["items"]:
        r = c.R.get(it["id"])
        if r and r["result"] in ("达标", "未达标", "证据未提供", "不适用"): continue
        todo.append({"id": it["id"], "question": it["question"], "pass": it["pass"], "where": it["where"],
                     "rulings": [f"{x['when']}：{x['then']}" for x in C["rulings"] if it["id"] in x["items"]], "script": r or None, "result": carry.get(it["id"], ("", ""))[0], "evidence": carry.get(it["id"], ("", ""))[1]})
    json.dump({"note": "逐条填写 result（达标／未达标／证据未提供）和 evidence（命令＋输出、文件＋行号或平台记录编号）。先看 rulings（这一条的裁定），符合就直接按它判。不要改 id，不要删条目。填完运行 tools/score.py。",
               "rulings_for_all": [f"{x['when']}：{x['then']}" for x in C["rulings"] if x.get("scope") == "全部条目"],
               "items": todo}, open(os.path.join(out, "manual.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not os.path.exists(os.path.join(out, "review.json")): dump(review.BLANK, os.path.join(out, "review.json"))
    if a.launch:
        scen = read_json(os.path.join(ROOT, "standard", "scenarios.json"))
        prev = [x for x in (sheet_old, read_json(os.path.join(os.path.abspath(a.reuse), "launch.json")) if a.reuse else None) if x and x.get("commit") != commit]
        forced = sorted({g for x in prev for g in gate.failed_groups(x, scen)})
        if forced: print("上次大考有严重场景没通过，这次整组重做：" + "、".join(f"{g['id']} {g['name']}" for g in scen["groups"] if g["id"] in forced))
        B = bank.load(a.bank, scen, C["launch"]["features"], repo) if a.bank else None; F = gate.facts(c, commit, C["launch"], today, scen, forced, B); dump(F, os.path.join(out, "gate.json")); L = gate.sheet(C["launch"], F)
        if sheet_old and sheet_old.get("commit") == commit:      # 同一个提交重跑：保留已填内容
            keep = {x["id"]: x for x in sheet_old["items"]}
            for x in L["items"]:
                o = keep.get(x["id"], {}); x.update({k: o[k] for k in x if k in o and k not in ("question", "pass", "where", "script", "parts")})
                done = {p["text"]: p for p in o.get("parts", [])}
                for p in x.get("parts", []): p.update({k: done[p["text"]][k] for k in ("result", "evidence", "owner", "due") if p["text"] in done and k in done[p["text"]]})
        dump(L, os.path.join(out, "launch.json"))
        if B:
            ids = [p["id"] for p in F["parts"]["L-11"] if p.get("private")]; bank.record(B, commit, ids); left = bank.pick(B, commit, F["features"], len(ids))[1]
            print(f"独立题库：抽了 {len(ids)} 题，这个项目还有 {left} 题没用过" + ("，请补新题" if left < 2 * len(ids) else "") + "。launch.json 里有题目原文，不要发给项目组，也不要提交到仓库")
        else: print("提示：没有给独立题库（--bank），L-11 只能是“没验”，不能上线")
        print(f"\n上线大考：{commit[:12]}，必考项 {len(C['launch']['items'])} 项，脚本已判 {sum(1 for v in F['script'].values() if v['result'])} 项，不适用 {len(F['not_applicable'])} 项，待填 {len(L['items'])} 项：{os.path.join(out, 'launch.json')}")
        hard = gate.early(C, c.R, F)
        if hard: print("已经可以确定：这个版本不能上线。先解决：" + "".join("\n - " + x for x in hard) + "\n其余项目可以等这些解决后，在新的提交上再验。")
        lack = [p["id"] for p in F["parts"]["L-12"] if p.get("missing")]
        if lack: print("提示：这些假设在项目约定里没有回答或没写兜底（assumptions），L-12 只能是“没验”：" + "、".join(lack))
        for k, name in (("business_rules", "业务规则"), ("core_journeys", "核心流程")):
            if not S.get(k): print(f"提示：项目约定里没有写{name}（{k}），对应必考项只能是“没验”")
    print(f"\n快照与结果：{out}\n脚本已判 {100 - len(todo)} 条，待人工 {len(todo)} 条：请填写 {os.path.join(out, 'manual.json')}，然后运行 python {os.path.join('tools', 'score.py')} {out}")
    missing = [k for k in ("github", "dev_branch", "tickets") if not S.get(k) and not (k == "tickets" and S.get("ticket_regex"))]
    if missing: print("提示：以下快照信息没有识别到，相关条目已按“证据未提供”或单主干处理：", "、".join(missing), "（可用 --config 或 .quality-review.json 补充）")

if __name__ == "__main__":
    main()

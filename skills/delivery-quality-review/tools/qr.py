#!/usr/bin/env python3
"""一键评审入口：给出仓库路径，自动生成快照、跑公共检查、生成人工判定清单。
用法：
  python tools/qr.py <仓库路径>                      评审上一个自然月（默认）
  python tools/qr.py <仓库路径> --month 2026-11      指定评审月
  python tools/qr.py <仓库路径> --current [--days 30] 直接评审当前版本（PR 取最近 N 天）
可选：--config <json>（缺陷关联方式、分支名等，见 tools/snapshot.example.json；也可放在被审仓库根目录 .quality-review.json）
      --out <目录>（默认 ./qr-out/<仓库名>-<评审期>）  --no-fetch（不更新远端分支引用）
之后：评审按 manual.json 逐条填写结论和证据，再运行  python tools/score.py <输出目录>"""
import argparse, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import check  # noqa: E402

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

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo"); ap.add_argument("--month"); ap.add_argument("--current", action="store_true"); ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--config"); ap.add_argument("--out"); ap.add_argument("--no-fetch", action="store_true"); ap.add_argument("--remote", default="origin")
    a = ap.parse_args()
    repo = os.path.abspath(a.repo)
    if not git(repo, "rev-parse", "--git-dir"): sys.exit(f"不是 git 仓库：{repo}")
    if not a.no_fetch and git(repo, "remote", "get-url", a.remote):
        subprocess.run(["git", "-C", repo, "fetch", "--prune", "--quiet", a.remote], capture_output=True)   # 只更新远端分支引用，不动工作区
    S = {"repo_path": repo, "remote": a.remote, "tz": "+08:00", **detect(repo, a.remote)}
    cfg_text = git(repo, "show", "HEAD:.quality-review.json")
    for cfg in ([json.loads(cfg_text)] if cfg_text else []) + ([json.load(open(a.config, encoding="utf-8"))] if a.config else []):
        S.update({k: v for k, v in cfg.items() if v not in (None, "")})
    if a.current: S["mode"], S["days"] = "current", a.days
    else: S["mode"] = "month"; S["month"] = a.month or S.get("month") or ""
    if not S.get("release_branch"): sys.exit("找不到发布分支：请在 --config 或 .quality-review.json 里写 release_branch")
    period = f"current-{a.days}d" if a.current else (S["month"] or "last-month")
    out = os.path.abspath(a.out or os.path.join("qr-out", f"{os.path.basename(repo)}-{period}"))
    os.makedirs(out, exist_ok=True)
    json.dump(S, open(os.path.join(out, "snapshot.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    c = check.main(os.path.join(out, "snapshot.json"), out)
    # 人工判定清单：脚本没判的、判为“待人工”的，全部列出，附问题、达标口径、去哪看和脚本给的样本
    C = json.load(open(os.path.join(ROOT, "standard", "criteria.json"), encoding="utf-8"))
    todo = []
    for it in C["items"]:
        r = c.R.get(it["id"])
        if r and r["result"] in ("达标", "未达标", "证据未提供", "不适用"): continue
        todo.append({"id": it["id"], "question": it["question"], "pass": it["pass"], "where": it["where"],
                     "script": r or None, "result": "", "evidence": ""})
    json.dump({"note": "逐条填写 result（达标／未达标／证据未提供）和 evidence（命令＋输出、文件＋行号或平台记录编号）。不要改 id，不要删条目。填完运行 tools/score.py。",
               "items": todo}, open(os.path.join(out, "manual.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n快照与结果：{out}\n脚本已判 {100 - len(todo)} 条，待人工 {len(todo)} 条：请填写 {os.path.join(out, 'manual.json')}，然后运行 python {os.path.join('tools', 'score.py')} {out}")
    missing = [k for k in ("github", "dev_branch", "tickets") if not S.get(k) and not (k == "tickets" and S.get("ticket_regex"))]
    if missing: print("提示：以下快照信息没有识别到，相关条目已按“证据未提供”或单主干处理：", "、".join(missing), "（可用 --config 或 .quality-review.json 补充）")

if __name__ == "__main__":
    main()

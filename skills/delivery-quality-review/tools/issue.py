#!/usr/bin/env python3
"""出具正式报告：PDF，出具后不改。只有它能作为“能不能发给客户”和“这个月研发方式怎么样”的依据；.md 都是草稿。
用法：
  python tools/issue.py <输出目录> --project <项目名> [--monthly] [--to <报告目录>]   出具报告。大考目录默认出上线大考报告，加 --monthly 出月度报告
  python tools/issue.py --allow <提交> --to <报告目录>     发布流程调用：这个提交有有效的放行报告才返回 0，否则返回 1，把发布拦住
  python tools/issue.py --verify <报告.pdf>                核对 PDF 有没有被改过
可选：--by <出具人>、--audience <分发范围>，印在封面上；<输出目录>/findings.json，评审写的最要紧的问题，最多 5 个，格式 [{"title","certainty","saw","evidence","means","fix"}]，certainty 写“已证实”“合理怀疑”或“未知风险”

规则：
- 分数和结论在出具时重新计算，不读 score.json、launch-result.json，手改它们没有用。
- 要有 review.json：写明评审人和利益冲突，异议都处理完。评审人都有冲突、又没人复核的，不出报告。
- 同样的内容不重复出具；内容变了就出新编号，旧报告保留，登记在 issued.json。
- 检查结果和现在的标准前两位版本不同，不出报告。
- 人工条目没填完，通常不能出报告。例外：只凭脚本就能确定不能上线的，直接出具，写明还有多少条没评。
- 需要 Chrome、Edge 或 Chromium 来生成 PDF；找不到时用环境变量 QR_BROWSER 指定。
- 核对靠文件指纹（SHA-256），能发现改动和拿错文件；要防止有意伪造，请把指纹另外登记在改不了的地方，例如发布记录。"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate, paper, review, score  # noqa: E402
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASS = ("可以上线", "有条件上线"); FIELDS = {"title": "问题", "saw": "我们看到了什么", "evidence": "证据", "means": "这意味着什么", "fix": "怎么改"}; SURE = ("已证实", "合理怀疑", "未知风险")

def read(p, default=None):
    if not os.path.exists(p): return default
    with open(p, encoding="utf-8") as f: return json.load(f)
def sha(b): return hashlib.sha256(b).hexdigest()
def filehash(p):
    with open(p, "rb") as f: return sha(f.read())

def collect(out, monthly=False):
    """从原始记录重新算一遍。返回（报告内容，错误）。"""
    C = read(os.path.join(ROOT, "standard", "criteria.json")); CR = read(os.path.join(out, "check-results.json"))
    if not CR: return None, [f"{out} 里没有 check-results.json，先运行 tools/qr.py"]
    same = lambda v: str(v).split(".")[:2]
    if same(CR["snapshot"].get("script_version")) != same(C["version"]): return None, [f"检查结果是用 v{CR['snapshot'].get('script_version')} 做的，现在的标准是 v{C['version']}，口径不同，请重新运行 tools/qr.py"]
    M = read(os.path.join(out, "manual.json"), {"items": []}); res, errors = score.score(C, CR, M); S = CR["snapshot"]
    head = os.path.join(out, "snapshot-header.txt"); R = {"kind": "月度", "month": S.get("month") or "", "commit": S.get("release_sha", ""), "standard_version": C["version"], "res": res, "left": 0, "launch": None}
    if os.path.exists(head):
        with open(head, encoding="utf-8") as f: R["snapshot"] = f.read().strip()
    F = None if monthly else read(os.path.join(out, "gate.json"))
    if F:
        R.update(kind="大考", commit=F["commit"], month=F["month"])
        if not errors:
            R["launch"], errors = gate.decide(C, res, F, read(os.path.join(out, "launch.json"), {"items": []}))
        hard = gate.early(C, CR["results"], F)
        if errors and hard:                 # 没评完，但已经能确定：先把它拦住
            R["left"] = len([x for x in M.get("items", []) if not x.get("result")]); errors = []
            R["launch"] = {"verdict": "不能上线", "commit": F["commit"], "exam_date": F["exam_date"], "stop": hard, "wait": [], "conditions": [], "items": {}, "agreement": F.get("agreement", "")}
        if R["launch"]: R["verdict"] = R["launch"]["verdict"]
    elif not errors: R["verdict"] = f"{res['score']} 分，{res['grade']}"
    V = read(os.path.join(out, "review.json")); bad = review.check(V, {i["id"] for i in C["items"] + C["launch"]["items"]}, script_only=bool(R["left"])); gone = review.void(V)
    if not errors and gone:
        if R["kind"] == "月度": return None, ["这一轮作废，不能出月度报告，要重新评审：" + gone]
        R["launch"]["stop"].insert(0, "这一轮作废：" + gone); R["launch"]["verdict"] = R["verdict"] = "不能上线"
    errors = errors + bad
    if errors: return None, errors
    R["review"] = {k: V.get(k) or [] for k in ("reviewers", "objections")}; R["bank"] = (F or {}).get("bank") or {}
    fs = read(os.path.join(out, "findings.json"), [])
    if len(fs) > 5: return None, ["findings.json 最多写 5 个问题"]
    for n, x in enumerate(fs, 1):
        miss = [v for k, v in FIELDS.items() if not str(x.get(k) or "").strip()]
        if x.get("certainty") not in SURE: return None, [f"findings.json 第 {n} 个问题的 certainty 要写“已证实”“合理怀疑”或“未知风险”"]
        if miss: return None, [f"findings.json 第 {n} 个问题没写：{'、'.join(miss)}"]
    R["findings"] = fs; R["scope"] = {k: S.get(k) for k in SCOPE if S.get(k) not in (None, "")}; R["status"] = statuses(C, CR, M, res)
    R["exam"], R["parts"] = exam_rows(C, F, read(os.path.join(out, "launch.json"), {"items": []})) if F else ([], {}); return R, []

SCOPE = ("github", "release_branch", "release_sha", "dev_branch", "dev_sha", "window_start", "cutoff", "pr_count", "pr_count_release", "languages", "script_version", "agreement_source")
def statuses(C, CR, M, res):
    """100 条各自的结果。没评完时，脚本已判的照样列出，其余写“还没评”。"""
    if res: return {i: {"result": v["result"], "evidence": str(v.get("evidence") or ""), "by": v["by"]} for i, v in res["items"].items()}
    na, man, out = score.not_applicable(C, CR["snapshot"]), {x["id"]: x for x in M.get("items", [])}, {}
    for it in C["items"]:
        i = it["id"]; r, m = CR["results"].get(i) or {}, man.get(i) or {}
        if i in na: v = ("不适用", na[i], "脚本")
        elif r.get("result") in ("达标", "未达标", "证据未提供"): v = (r["result"], r["evidence"], "脚本")
        elif m.get("result") in score.MANUAL_OK and str(m.get("evidence") or "").strip(): v = (m["result"], m["evidence"], "人工")
        else: v = (paper.OPEN, "", "")
        out[i] = dict(zip(("result", "evidence", "by"), (v[0], str(v[1] or ""), v[2])))
    return out

def exam_rows(C, F, L):
    """必考项逐项的结果。还没填的都是“没验”，不会写成通过。"""
    rows, out, parts = {x["id"]: x for x in L.get("items", [])}, [], {}
    for it in C["launch"]["items"]:
        i = it["id"]; r, ev, acc, err = gate.judge(it, rows.get(i), F, C["launch"])
        if err: r, ev = "没验", (F["script"].get(i) or {}).get("evidence", "") if not str((rows.get(i) or {}).get("result") or "") else err
        out.append({"id": i, "area": it["area"], "question": it["question"], "result": r, "evidence": ev, "accepted": acc})
        if F["parts"].get(i): got = {str(p["id"]): p for p in (rows.get(i) or {}).get("parts", [])}; parts[i] = [{"id": p.get("id"), "text": p.get("public") or p.get("text"), "missing": p.get("missing"), "result": got.get(str(p["id"]), {}).get("result") or ""} for p in F["parts"][i]]
    return out, parts

def browser():
    P = [os.environ.get("QR_BROWSER", "")] + [shutil.which(n) or "" for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "chrome", "msedge")]
    for b in (os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")): P += [os.path.join(b, "Google", "Chrome", "Application", "chrome.exe"), os.path.join(b, "Microsoft", "Edge", "Application", "msedge.exe")] if b else []
    P += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    return next((p for p in P if p and os.path.isfile(p)), None)

def to_pdf(text):
    exe = browser()
    if not exe: sys.exit("找不到 Chrome、Edge 或 Chromium，不能生成 PDF。安装其中一个，或用环境变量 QR_BROWSER 写明它的路径")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        src, pdf = os.path.join(t, "r.html"), os.path.join(t, "r.pdf")
        with open(src, "w", encoding="utf-8") as f: f.write(text)
        args = [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", f"--user-data-dir={os.path.join(t, 'p')}", "--no-pdf-header-footer", "--generate-pdf-document-outline", f"--print-to-pdf={pdf}", "file:///" + src.replace(os.sep, "/").lstrip("/")]
        try: p = subprocess.run(args, capture_output=True, timeout=120)
        except subprocess.TimeoutExpired: sys.exit("生成 PDF 超过 2 分钟，已停止")
        if not os.path.exists(pdf): sys.exit("生成 PDF 失败：" + p.stderr.decode("utf-8", "replace")[-400:])
        with open(pdf, "rb") as f: b = f.read()
    if not b.startswith(b"%PDF-") or b"%%EOF" not in b[-64:]: sys.exit("生成的 PDF 不完整")
    return b

# ---------- 出具、核对、放行 ----------
def issue(out, project, to, monthly=False, make=to_pdf, day=None, by="", audience=""):
    R, errors = collect(out, monthly)
    if errors: sys.exit(f"不能出具报告：{len(errors)} 处问题" + "".join(f"\n - {e}" for e in errors[:20]))
    C = read(os.path.join(ROOT, "standard", "criteria.json")); book = os.path.join(to, "issued.json"); B = read(book, []); day = day or date.today().isoformat()
    content = sha(json.dumps({**R, "project": project}, ensure_ascii=False, sort_keys=True).encode())
    same = [b for b in B if b["project"] == project and b["kind"] == R["kind"] and (b["commit"] == R["commit"] if R["kind"] == "大考" else b["month"] == R["month"] and b["period"] == period(R))]
    if same and same[-1]["content"] == content: sys.exit(f"内容没有变化，已经出具过：{same[-1]['file']}")
    n = len(same) + 1; no = f"{'LAUNCH' if R['kind'] == '大考' else 'MONTH'}-{period(R)}-{n:02d}"; name = re.sub(r'[\\/:*?"<>|\s]+', "-", project).strip("-.") + f"-{no}.pdf"; os.makedirs(to, exist_ok=True); path = os.path.join(to, name)
    pdf = make(paper.render(R, C, {**read(os.path.join(ROOT, "standard", "explain.json")), "src": read(os.path.join(ROOT, "standard", "sources.json"))}, project, no, day, content, same[-1]["no"] if same else "", by, audience))
    try:
        with open(path, "xb") as f: f.write(pdf)          # 已经存在就失败，绝不覆盖
    except FileExistsError: sys.exit(f"{path} 已经存在，正式报告不能覆盖")
    os.chmod(path, 0o444); until = sorted(x["accepted_by"]["until"] for x in ((R["launch"] or {}).get("items") or {}).values() if x.get("accepted_by"))
    B.append({"no": no, "project": project, "kind": R["kind"], "period": period(R), "month": R["month"], "commit": R["commit"], "verdict": R["verdict"], "until": until[0] if until else "", "issued": day, "standard_version": R["standard_version"], "file": name, "sha256": sha(pdf), "content": content})
    tmp = book + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f: json.dump(B, f, ensure_ascii=False, indent=1)
    os.replace(tmp, book); return path, B[-1]

def period(R): return R["commit"][:12] if R["kind"] == "大考" else R["month"] or f"current-{R['commit'][:12]}"

def verify(path):
    b = next((x for x in read(os.path.join(os.path.dirname(os.path.abspath(path)), "issued.json"), []) if x["file"] == os.path.basename(path)), None)
    if not os.path.exists(path): return False, "文件不存在"
    if not b: return False, "旁边的 issued.json 里没有登记这份报告"
    return (True, f"没有改动：{b['no']}，{b['verdict']}，出具于 {b['issued']}") if filehash(path) == b["sha256"] else (False, "内容和出具时不一致，这份文件作废")

def allow(commit, to, today=None):
    """只认这个提交最新的一份大考报告。"""
    if not re.fullmatch(r"[0-9a-f]{12,40}", commit): return False, "提交号至少写 12 位"
    got = [b for b in read(os.path.join(to, "issued.json"), []) if b["kind"] == "大考" and b["commit"].startswith(commit)]
    if not got: return False, f"{commit[:12]} 没有上线大考报告，不能发给客户"
    b = got[-1]; ok, why = verify(os.path.join(to, b["file"]))
    if not ok: return False, f"{b['no']}：{why}"
    version = read(os.path.join(ROOT, "standard", "criteria.json"))["version"]
    if str(b.get("standard_version")).split(".")[:2] != version.split(".")[:2]:
        return False, f"{b['no']} 与 v{version} 的上线口径不同，请按当前标准重考"
    if b["verdict"] not in PASS: return False, f"{b['no']} 的结论是“{b['verdict']}”，不能发给客户"
    if b["until"] and b["until"] < (today or date.today().isoformat()): return False, f"{b['no']} 的例外已在 {b['until']} 到期，要补上后重考"
    return True, f"{b['no']}：{b['verdict']}" + (f"，例外最晚 {b['until']} 补上" if b["until"] else "")

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?"); ap.add_argument("--project"); ap.add_argument("--monthly", action="store_true"); ap.add_argument("--to"); ap.add_argument("--by", default=""); ap.add_argument("--audience", default=""); ap.add_argument("--allow"); ap.add_argument("--verify"); a = ap.parse_args(argv)
    if a.verify or a.allow:
        if a.allow and not a.to: ap.error("--allow 要同时写 --to <报告目录>")
        ok, why = verify(a.verify) if a.verify else allow(a.allow.lower(), a.to); print(("通过：" if ok else "拦住：" if a.allow else "没通过：") + why); return 0 if ok else 1
    if not a.out or not str(a.project or "").strip(): ap.error("要写 <输出目录> 和 --project <项目名>")
    path, b = issue(os.path.abspath(a.out), a.project.strip(), os.path.abspath(a.to or os.path.join(a.out, "issued")), a.monthly, by=a.by, audience=a.audience)
    print(f"已出具：{path}\n结论：{b['verdict']}\n文件指纹（SHA-256）：{b['sha256']}"); return 0

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

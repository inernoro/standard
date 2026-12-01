#!/usr/bin/env python3
"""研发质量审查标准 v0.2 · 公共检查脚本

同一份快照，谁来跑结果都一样：只读 git 对象和 GitHub GET 接口，不读工作区，不写任何东西。
用法：python check_v02.py <snapshot.json> <输出目录>

snapshot.json 字段：
  repo_path       本地克隆路径
  github          owner/name
  release_branch  发布分支名（如 main）      release_sha  被审提交
  dev_branch      开发分支名（如 test，可空） dev_sha      开发分支提交（可空）
  window_start    统计窗口起点 YYYY-MM-DD    cutoff       取样截止 ISO 时间（含时区）
  ticket_regex    工单或需求编号的正则（可空，空则 1-07 判证据未提供）
"""
import json, os, re, subprocess, sys
from datetime import datetime, timedelta

S = json.load(open(sys.argv[1], encoding="utf-8")); OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
REPO, GH, REL = S["repo_path"], S["github"], S["release_branch"]
DEV = S.get("dev_branch") or ""
TZ = S.get("tz", "+08:00")
# 默认评审上一个自然月：月初 00:00:00 到月末 23:59:59（快照时区）
import calendar
Y, M = map(int, S["month"].split("-"))
START = datetime.fromisoformat(f"{Y:04d}-{M:02d}-01T00:00:00{TZ}")
CUT = datetime.fromisoformat(f"{Y:04d}-{M:02d}-{calendar.monthrange(Y, M)[1]:02d}T23:59:59{TZ}")
S["window_start"] = START.isoformat(); S["cutoff"] = CUT.isoformat()
def _tip(b):
    ref = S.get("remote", "origin") + "/" + b
    out = subprocess.run(["git", "-C", REPO, "rev-list", "-1", "--first-parent", f"--before={CUT.isoformat()}", ref], capture_output=True).stdout.decode().strip()
    if not out: raise RuntimeError(f"{ref} 在 {CUT} 之前没有提交，先 git fetch")
    return out
SHA = _tip(REL); DSHA = _tip(DEV) if DEV else ""
S["release_sha"], S["dev_sha"] = SHA, DSHA
R = {}  # 条目 -> {result, evidence, detail}

def git(*a, check=True):
    p = subprocess.run(["git", "-C", REPO, *a], capture_output=True)
    if check and p.returncode: raise RuntimeError(p.stderr.decode("utf-8", "replace"))
    return p.stdout.decode("utf-8", "replace")

def gh(path, paginate=False):
    args = ["gh", "api", path] + (["--paginate"] if paginate else [])
    p = subprocess.run(args, capture_output=True)
    if p.returncode:
        return None, p.stderr.decode("utf-8", "replace").strip()[:200]
    t = p.stdout.decode("utf-8")
    if paginate and t.count("][") : t = "[" + t.strip()[1:-1].replace("][", ",") + "]"
    return json.loads(t) if t.strip() else None, ""

def put(i, result, evidence, detail=None):
    R[i] = {"result": result, "evidence": evidence, **({"detail": detail} if detail is not None else {})}

FILES = git("ls-tree", "-r", "--name-only", SHA).splitlines()
def show(path):
    return git("show", f"{SHA}:{path}", check=False)

# ---------- 分支规则：1-01 1-02 1-04 ----------
def branch_rules(b):
    rules, err = gh(f"repos/{GH}/rules/branches/{b}")
    prot, perr = gh(f"repos/{GH}/branches/{b}/protection")
    appr, checks, pr_rule = 0, [], False
    for r in rules or []:
        if r.get("type") == "pull_request":
            pr_rule = True
            appr = max(appr, r.get("parameters", {}).get("required_approving_review_count", 0))
        if r.get("type") == "required_status_checks":
            checks += [c.get("context") for c in r.get("parameters", {}).get("required_status_checks", [])]
    if prot:
        rv = prot.get("required_pull_request_reviews") or {}
        if rv: pr_rule = True; appr = max(appr, rv.get("required_approving_review_count", 0))
        checks += (prot.get("required_status_checks") or {}).get("contexts", []) or []
    return {"approvals": appr, "checks": sorted(set(checks)), "pr_required": pr_rule,
            "rules_api": "ok" if rules is not None else err, "legacy_protection": "有" if prot else "无"}

branches = [REL] + ([DEV] if DEV else [])
BR = {b: branch_rules(b) for b in branches}
ev = "；".join(f"{b}：审批数 {v['approvals']}，必需检查 {v['checks'] or '无'}，须经 PR {'是' if v['pr_required'] else '否'}" for b, v in BR.items())
put("1-01", "达标" if all(v["approvals"] >= 1 for v in BR.values()) else "未达标", "gh api rules/branches＋branches/protection：" + ev)
TESTY = re.compile(r"test|测试|verify|check|ci", re.I)
ok2 = all(v["checks"] and any(TESTY.search(c or "") for c in v["checks"]) for v in BR.values())
put("1-02", "达标" if ok2 else "未达标", ev + "（达标还须人工确认必需检查里包含测试）")
put("1-04", "达标" if all(v["pr_required"] for v in BR.values()) else "未达标", ev + "（放行名单需管理员权限才能读，脚本不判）")

# ---------- 1-05 CODEOWNERS 候选 ----------
co = next((p for p in (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS") if p in FILES), None)
if not co: put("1-05", "未达标", "被审提交中没有 CODEOWNERS 文件")
else:
    txt = show(co); kinds = {k: bool(re.search(p, txt, re.I)) for k, p in
        {"迁移": r"migration|changelog|liquibase|flyway", "鉴权": r"auth|security|permission", "资金": r"pay|finance|account|wallet|fund"}.items()}
    put("1-05", "待人工", f"{co}：覆盖 {kinds}；还须确认分支规则开启代码所有者审核", kinds)

# ---------- 1-06 PR 模板 ----------
tpl = [p for p in FILES if re.match(r"(?i)^\.github/(pull_request_template\.md|pull_request_template/.+\.md)$", p)]
if not tpl: put("1-06", "未达标", "被审提交的 .github 下没有 PR 模板文件")
else:
    t = show(tpl[0]); has = [bool(re.search(p, t, re.I)) for p in (r"目的|概要|概述|summary|why", r"范围|scope|变更", r"自测|测试|验证|test|verif")]
    put("1-06", "达标" if all(has) else "未达标", f"{tpl[0]}：目的/范围/自测 = {has}")

# ---------- PR 抽样：1-07 1-08 1-09 3-04 9-06 10-02 ----------
def run_retry(args, tries=4):
    import time
    for k in range(tries):
        p = subprocess.run(args, capture_output=True)
        if p.returncode == 0: return p.stdout.decode("utf-8")
        time.sleep(3 * (k + 1))
    raise RuntimeError(p.stderr.decode("utf-8", "replace"))

def merged_prs(base):
    out = run_retry(["gh", "pr", "list", "-R", GH, "--state", "merged", "--base", base, "--limit", "1000",
                     "--search", f"merged:{(START - timedelta(days=1)).date().isoformat()}..{(CUT + timedelta(days=1)).date().isoformat()}",
                     "--json", "number,title,body,mergedAt,headRefName,author,labels,additions,deletions"])
    prs = json.loads(out)
    return [x for x in prs if START <= datetime.fromisoformat(x["mergedAt"].replace("Z", "+00:00")) <= CUT]

def enrich(x):
    x["files"] = json.loads("[" + run_retry(["gh", "api", "--paginate", f"repos/{GH}/pulls/{x['number']}/files?per_page=100"]).strip()[1:-1].replace("][", ",") + "]")
    x["files"] = [{"path": f["filename"], "additions": f["additions"], "deletions": f["deletions"]} for f in x["files"]]
    rv = json.loads(run_retry(["gh", "api", f"repos/{GH}/pulls/{x['number']}/reviews?per_page=100"]))
    x["reviews"] = [{"state": r["state"], "author": {"login": (r.get("user") or {}).get("login")}} for r in rv]

allpr = {}
for b in branches:
    for x in merged_prs(b): x["_base"] = b; allpr[x["number"]] = x
sample = sorted(allpr.values(), key=lambda x: (x["mergedAt"], x["number"]), reverse=True)  # 评审月合并的全部 PR
for x in sample: enrich(x)
json.dump([{k: x[k] for k in ("number", "_base", "mergedAt", "headRefName", "title")} for x in sample],
          open(os.path.join(OUT, "sample-prs.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
nums = "、".join(f"#{x['number']}" for x in sample)

LOCK = re.compile(r"(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|poetry\.lock|Pipfile\.lock|go\.sum|Cargo\.lock|composer\.lock)$|(^|/)(dist|build|generated|target)/|\.min\.(js|css)$")
def size(x):
    if x.get("files") and len(x["files"]) < 100:
        return sum(f["additions"] + f["deletions"] for f in x["files"] if not LOCK.search(f["path"]))
    return x["additions"] + x["deletions"]
small = [x for x in sample if size(x) <= 400]
put("1-08", "达标" if len(small) * 100 >= 80 * len(sample) else "未达标", f"评审月合并的 {len(sample)} 个 PR 中改动 ≤400 行的 {len(small)} 个（{len(small)*100//max(1,len(sample))}%）", {"样本": nums})

def approved_by_other(x):
    a = x["author"]["login"]
    return any(r.get("state") == "APPROVED" and (r.get("author") or {}).get("login") != a for r in x.get("reviews") or [])
ap = [x for x in sample if approved_by_other(x)]
put("1-09", "达标" if len(ap) * 100 >= 90 * len(sample) else "未达标", f"评审月合并的 {len(sample)} 个 PR 中有作者以外的人批准的 {len(ap)} 个")

if S.get("ticket_regex"):
    tre = re.compile(S["ticket_regex"])
    tk = [x for x in sample if tre.search((x["title"] or "") + "\n" + (x["body"] or ""))]
    put("1-07", "达标" if len(tk) * 100 >= 80 * len(sample) else "未达标", f"按快照正则 {S['ticket_regex']}，评审月合并的 {len(sample)} 个 PR 中写了编号的 {len(tk)} 个")
else:
    put("1-07", "证据未提供", "快照没有给出工单或需求编号格式")

if DEV:
    rel = [x for x in sample if x["_base"] == REL]
    good = [x for x in rel if x["headRefName"] == DEV or any(re.search("hotfix|热修", l["name"], re.I) for l in x["labels"])]
    put("3-04", "达标" if len(good) * 100 >= 90 * len(rel) else "未达标", f"评审月合入 {REL} 的 {len(rel)} 个 PR 中来自 {DEV} 或带热修复标签的 {len(good)} 个")
else:
    put("3-04", "不适用", "单主干，没有开发分支")

AI = re.compile(r"^(codex|claude|cursor|copilot|ai|devin)[/-]", re.I)
ai = [x for x in sample if AI.search(x["headRefName"]) or any(re.search(r"\bai\b|codex|claude", l["name"], re.I) for l in x["labels"])]
put("9-06", "达标" if ai else "未达标", f"评审月合并的 {len(sample)} 个 PR 中按分支前缀或标签可识别为 AI 产出的 {len(ai)} 个")

CONV = re.compile(r"^(fix|feat|feature|chore|docs|refactor|test|perf|build|ci|style|revert|hotfix)(\(.+?\))?!?[:：]", re.I)
s20 = sample; cv = [x for x in s20 if CONV.search(x["title"] or "") or any(re.search(r"bug|feature|enhancement|需求|缺陷", l["name"], re.I) for l in x["labels"])]
put("10-02", "达标" if len(cv) * 100 >= 90 * len(s20) else "未达标", f"评审月合并的 {len(s20)} 个 PR 中标题带类型前缀或带类型标签的 {len(cv)} 个")

# ---------- 工作流：3-01 5-10 ----------
WF = [p for p in FILES if re.match(r"^\.github/workflows/[^/]+\.ya?ml$", p)]
SKIP = re.compile(r"-DskipTests\b|-Dmaven\.test\.skip=true|--skip-tests|-x\s+test\b|skipTests\s*[:=]\s*true")
hits = []
for p in WF:
    t = show(p)
    if re.search(r"(?i)deploy|release|publish|cicd|(^|/)cd\.ya?ml$|image", p + "\n" + t):
        for n, line in enumerate(t.splitlines(), 1):
            if SKIP.search(line): hits.append(f"{p}:{n}")
pom_skip = [p for p in FILES if p.endswith("pom.xml") and re.search(r"<skipTests>\s*true", show(p))]
put("3-01", "未达标" if hits or pom_skip else "达标", f"发布/部署类工作流中跳过测试的位置：{hits or '无'}；pom 默认跳过测试：{pom_skip or '无'}")
noperm = [p for p in WF if not re.search(r"(?m)^permissions\s*:", show(p))]
put("5-10", "未达标" if noperm else "达标", f"{len(WF)} 个工作流中没有顶层 permissions 声明的：{noperm or '无'}")

# ---------- 3-05 迁移 ----------
MIG = re.compile(r"(db/migration|db/changelog|migrations?/|liquibase|flyway|changelog/)", re.I)
ws = git("rev-list", "-1", "--first-parent", f"--before={START.isoformat()}", SHA).strip()
if not ws: put("3-05", "证据未提供", "窗口起点之前没有提交")
else:
    old = set(p for p in git("ls-tree", "-r", "--name-only", ws).splitlines() if MIG.search(p) and re.search(r"\.(sql|xml|ya?ml|json)$", p))
    changed = [l for l in git("diff", "--name-status", "--diff-filter=MD", ws, SHA).splitlines() if l.split("\t")[-1] in old]
    put("3-05", "未达标" if changed else "达标", f"评审月初版本 {ws[:10]} 已存在的迁移文件 {len(old)} 个，到 {SHA[:10]} 净修改或删除 {len(changed)} 个", changed[:20])

# ---------- 5-02 运行时文件 ----------
RT = re.compile(r"\.(rdb|aof|hprof|jfr|log|dump|heapdump|pid)$|(^|/)appendonlydir/|(^|/)\.idea/workspace\.xml$", re.I)
tracked = [p for p in FILES if RT.search(p)]
gi = show(".gitignore") if ".gitignore" in FILES else ""
need = ["*.rdb", "*.aof", "*.hprof", "*.jfr", "*.log"]
miss = [n for n in need if not re.search(r"(?m)^\s*" + re.escape(n) + r"\s*$", gi)]
put("5-02", "未达标" if tracked or miss else "达标", f"跟踪的运行时文件 {len(tracked)} 个；.gitignore 缺少 {miss or '无'}", tracked[:30])

# ---------- 5-09 锁文件 ----------
pk = [p for p in FILES if p.endswith("package.json") and "node_modules/" not in p]
nolock = []
for p in pk:
    d = os.path.dirname(p); ok = False
    while True:
        if any(os.path.join(d, n).replace("\\", "/").lstrip("/") in FILES for n in ("package-lock.json", "pnpm-lock.yaml", "yarn.lock")): ok = True; break
        if not d: break
        d = os.path.dirname(d)
    if not ok: nolock.append(p)
req = [p for p in FILES if re.search(r"(^|/)requirements[^/]*\.txt$", p)]
unpinned = [p for p in req if any(l.strip() and not l.strip().startswith(("#", "-")) and "==" not in l for l in show(p).splitlines())]
mvn_float = [p for p in FILES if p.endswith("pom.xml") and re.search(r"<version>\s*(LATEST|RELEASE|\[|\()", show(p))]
put("5-09", "未达标" if nolock or unpinned or mvn_float else "达标", f"package.json 无锁文件：{nolock or '无'}；requirements 未固定版本：{unpinned or '无'}；Maven 浮动版本：{mvn_float or '无'}")

# ---------- 8-01 规范配置 ----------
be = any(re.search(r"(^|/)(checkstyle[^/]*\.xml|pmd[^/]*\.xml|spotbugs[^/]*\.xml)$", p) for p in FILES) or \
     any(p.endswith("pom.xml") and re.search(r"maven-checkstyle-plugin|spotless-maven-plugin|maven-pmd-plugin|spotbugs-maven-plugin", show(p)) for p in FILES)
fe_eslint = any(re.search(r"(^|/)(\.eslintrc(\.\w+)?|eslint\.config\.\w+)$", p) for p in FILES)
fe_fmt = any(re.search(r"(^|/)(\.prettierrc(\.\w+)?|prettier\.config\.\w+)$", p) for p in FILES)
has_fe = bool(pk)
put("8-01", "达标" if be and (not has_fe or (fe_eslint and fe_fmt)) else "未达标",
    f"后端规范插件或配置：{'有' if be else '无'}；前端 ESLint：{'有' if fe_eslint else '无'}；前端 Prettier：{'有' if fe_fmt else '无'}")

# ---------- 8-05 超大文件 ----------
EXT = (".java", ".kt", ".ts", ".tsx", ".vue", ".js", ".jsx", ".mjs", ".go", ".py")
EXC = re.compile(r"(^|/)(test|tests|__tests__|e2e|node_modules|dist|build|target|generated|vendor|third[-_]?party|scripts?|tools|\.agents|\.claude|\.codex|\.cursor|\.github)(/|$)|\.(spec|test)\.|\.d\.ts$|\.min\.js$", re.I)
src = [p for p in FILES if p.endswith(EXT) and not EXC.search(p)]
big = []
for p in src:
    n = git("cat-file", "-p", f"{SHA}:{p}", check=False).count("\n")
    if n > 1000: big.append(p)
pct = 100 * len(big) / max(1, len(src))
put("8-05", "达标" if pct <= 2 else "未达标", f"主代码源文件 {len(src)} 个，超过 1000 行 {len(big)} 个，占 {pct:.2f}%")

# ---------- 抽样清单：5-04 7-07 7-12 ----------
def recent_methods(want, ann_re, n=5):
    """按最近修改时间倒序，找改动行落在方法内、且方法带指定注解的 Java 方法。"""
    out, seen = [], set()
    log = git("log", "--first-parent", f"--since={START.isoformat()}", "--format=%H %cI", SHA, "--", "*.java").splitlines()
    for line in log:
        c, when = line.split(" ", 1)
        for f in git("diff-tree", "--no-commit-id", "-r", "--name-only", "--diff-filter=AM", c).splitlines():
            if not f.endswith(".java") or EXC.search(f) or f not in FILES: continue
            body = show(f).splitlines()
            ranges = []
            for h in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", git("show", "-U0", "--format=", c, "--", f), re.M):
                s0, ln = int(h.group(1)), int(h.group(2) or 1); ranges.append((s0, s0 + max(ln, 1) - 1))
            anns = [k for k, l in enumerate(body, 1) if re.search(ann_re, l)]
            for a in anns:
                m = next((k for k in range(a, min(a + 8, len(body)) + 1) if re.search(r"\b(public|protected|private)\b[^=;]*\(", body[k-1])), None)
                if not m: continue
                name = re.search(r"(\w+)\s*\(", body[m-1]).group(1)
                if want and not re.search(want, name, re.I) and not re.search(want, body[a-1], re.I): continue
                end = next((k for k in range(m + 1, len(body) + 1) if re.search(r"^\s*@\w+|\b(public|protected|private)\b[^=;]*\(", body[k-1])), len(body))
                key = (f, name)
                if key in seen: continue
                if any(lo <= end and hi >= a for lo, hi in ranges):
                    seen.add(key); out.append({"file": f, "method": name, "line": m, "commit": c[:10], "when": when})
                    if len(out) >= n: return out
    return out

put("7-07", "待人工", "评审月内改动过的事务方法，按改动时间倒序前 5 个（评审逐个确认方法内是否有远程调用）", recent_methods("", r"@Transactional\b"))
put("7-12", "待人工", "评审月内改动过的列表或导出接口，按改动时间倒序前 5 个（逐个确认有无分页或上限）",
    recent_methods(r"list|page|export|query|search|列表|导出", r"@(Get|Post|Request)Mapping\b"))
put("5-04", "待人工", "评审月内改动过的带资源编号的接口，按改动时间倒序前 5 个（逐个确认服务端是否校验数据归属）",
    recent_methods(r"\{\w*[iI]d\}|[Ii]d\b|ById|Detail|Get|Update|Delete", r"@(Get|Post|Put|Delete|Request)Mapping\b[^\n]*\{"))

S["pr_count"] = len(sample); S["pr_count_release"] = len([x for x in sample if x["_base"] == REL]); S["script"] = "check_v02.py"
head = (f"评审月 {S['month']}（{START.isoformat()} ～ {CUT.isoformat()}）｜{REL} {SHA[:12]}" + (f"｜{DEV} {DSHA[:12]}" if DEV else "") +
        f"｜评审月合并 PR {S['pr_count']} 个（其中进 {REL} 的 {S['pr_count_release']} 个）")
open(os.path.join(OUT, "snapshot-header.txt"), "w", encoding="utf-8").write(head + chr(10))
print(head)
json.dump({"snapshot": S, "results": R}, open(os.path.join(OUT, "check-results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for k in sorted(R, key=lambda s: tuple(int(x) for x in s.split("-"))):
    print(k, R[k]["result"], "|", R[k]["evidence"][:150])

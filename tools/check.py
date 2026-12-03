#!/usr/bin/env python3
"""研发质量审查标准 · 公共检查脚本（v0.2.1）

同一份快照，谁来跑结果都一样：只读 git 对象和 GitHub GET 接口，不读工作区、不写任何东西。
用法：python check.py <snapshot.json> <输出目录>

结果状态（脚本永远不会因为“没有样本”给出达标）：
  达标 / 未达标         脚本能直接判定
  待人工               脚本给出样本或线索，由评审按标准原句判；reason 写明原因：
                       无样本、语言暂不支持、需人工确认、脚本出错
  证据未提供           需要的数据拿不到（没有 GitHub、没有权限、快照没配置）
  不适用               只限标准规则 3 列出的情形（例如没有开发分支时的 3-04）

snapshot.json 字段：
  repo_path        本地克隆路径（必填）
  github           owner/name；留空表示没有 GitHub，相关条目判“证据未提供”
  remote           远端名，默认 origin；找不到远端分支时退回本地分支
  release_branch   发布分支名（必填）
  dev_branch       开发分支名；留空或不存在时按单主干处理
  mode             month（默认，评审上一个自然月）或 current（评审当前版本）
  month            mode=month 时的评审月，YYYY-MM；留空 = 运行当天的上一个自然月
  days             mode=current 时向前取多少天的 PR，默认 30
  tz               时区，默认 +08:00
  tickets          缺陷或需求关联方式，任一种命中即算关联，例如：
                   [{"type": "regex", "pattern": "工单\\s*#?\\d+"},
                    {"type": "link",  "pattern": "https://tracker.example.com/"},
                    {"type": "commit","pattern": "(fix|close)s? #\\d+"}]
                   regex/link 在 PR 标题和正文里找；commit 在 PR 的提交信息里找。
                   兼容旧字段 ticket_regex（等同一条 regex）。
"""
import calendar, hashlib, json, os, re, subprocess, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

VERSION = "0.6.1"

# ———————————————————————— 基础 ————————————————————————
class Ctx:
    def __init__(self, S):
        self.S = S; self.R = {}
        self.repo = S["repo_path"]; self.gh = (S.get("github") or "").strip()
        self.REL = S["release_branch"]; self.DEV = (S.get("dev_branch") or "").strip()

    def git(self, *a, check=True):
        p = subprocess.run(["git", "-C", self.repo, *a], capture_output=True)
        if check and p.returncode: raise RuntimeError(p.stderr.decode("utf-8", "replace").strip()[:300])
        return p.stdout.decode("utf-8", "replace")

    _cat = None
    def blob(self, spec):
        """读取“提交:路径”的内容；用一个常驻的 git cat-file 进程，避免每个文件启动一次 git。"""
        if "\n" in spec: return self.git("show", spec, check=False)
        if not self._cat: self._cat = subprocess.Popen(["git", "-C", self.repo, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self._cat.stdin.write(spec.encode("utf-8") + b"\n"); self._cat.stdin.flush()
        head = self._cat.stdout.readline().split(b" ")
        if len(head) != 3 or head[1] not in (b"blob", b"tree", b"commit", b"tag"): return ""      # 文件不存在
        data = self._cat.stdout.read(int(head[2])); self._cat.stdout.read(1)
        return data.decode("utf-8", "replace") if head[1] == b"blob" else ""

    def close(self):
        if self._cat: self._cat.stdin.close(); self._cat.stdout.close(); self._cat.wait(); self._cat = None
    __del__ = close

    def show(self, path):
        return self.blob(f"{self.SHA}:{path}")

    def put(self, i, result, evidence, detail=None, reason=None):
        r = {"result": result, "evidence": evidence}
        if reason: r["reason"] = reason
        if detail is not None: r["detail"] = detail
        self.R[i] = r

class GHError(RuntimeError): pass

def run(args, tries=3):
    for k in range(tries):
        try: p = subprocess.run(args, capture_output=True)
        except FileNotFoundError: raise GHError(f"找不到命令 {args[0]}")
        if p.returncode == 0: return p.stdout.decode("utf-8")
        time.sleep(2 * (k + 1))
    raise (GHError if args[0] == "gh" else RuntimeError)(p.stderr.decode("utf-8", "replace").strip()[:300])

def gh_json(path, paginate=False):
    out = run(["gh", "api", path] + (["--paginate"] if paginate else []))
    out = out.strip()
    if paginate and "][" in out: out = "[" + out[1:-1].replace("][", ",") + "]"
    return json.loads(out) if out else None

def pct_ok(n_ok, n_all, need):   # need = 80 / 90 …; empty sample never passes
    return n_ok * 100 >= need * n_all

# ———————————————————————— 快照解析 ————————————————————————
def resolve(c):
    S = c.S; tz = S.get("tz", "+08:00"); mode = S.get("mode", "month")
    if mode == "current":
        days = int(S.get("days", 30))
        c.CUT = datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=int(tz[:3]), minutes=int(tz[0] + tz[4:6]))))
        c.START = c.CUT - timedelta(days=days)
        c.label = f"当前版本（向前 {days} 天）"
    else:
        if not S.get("month"):
            now = datetime.now(); y, m = (now.year, now.month - 1) if now.month > 1 else (now.year - 1, 12); S["month"] = f"{y:04d}-{m:02d}"
        Y, M = map(int, S["month"].split("-"))
        c.START = datetime.fromisoformat(f"{Y:04d}-{M:02d}-01T00:00:00{tz}")
        c.CUT = datetime.fromisoformat(f"{Y:04d}-{M:02d}-{calendar.monthrange(Y, M)[1]:02d}T23:59:59{tz}")
        c.label = f"评审月 {S['month']}"
    remote = S.get("remote", "origin")
    def tip(b):
        for ref in (f"{remote}/{b}", b):
            if c.git("rev-parse", "--verify", "-q", ref, check=False).strip():
                out = c.git("rev-list", "-1", "--first-parent", f"--before={c.CUT.isoformat()}", ref, check=False).strip()
                if out: return out, ref
        return "", ""
    c.SHA, c.relref = tip(c.REL)
    if not c.SHA: raise RuntimeError(f"找不到发布分支 {c.REL} 在 {c.CUT.isoformat()} 之前的提交（先 git fetch，或检查 remote 和分支名）")
    c.DSHA, c.devref = tip(c.DEV) if c.DEV else ("", "")
    if c.DEV and not c.DSHA: c.devnote = f"开发分支 {c.DEV} 不存在，按单主干处理"; c.DEV = ""
    else: c.devnote = ""
    c.FILES = c.git("ls-tree", "-r", "--name-only", c.SHA).splitlines()
    S.update(release_sha=c.SHA, dev_sha=c.DSHA, window_start=c.START.isoformat(), cutoff=c.CUT.isoformat(), script_version=VERSION)

# ———————————————————————— 语言 ————————————————————————
LANG_EXT = {".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".ts": "TypeScript", ".tsx": "TypeScript", ".vue": "Vue", ".js": "JavaScript", ".jsx": "JavaScript",
            ".mjs": "JavaScript", ".go": "Go", ".py": "Python", ".rb": "Ruby", ".php": "PHP", ".rs": "Rust", ".scala": "Scala", ".swift": "Swift", ".dart": "Dart", ".fs": "F#"}
# 不算主代码：测试、生成代码、第三方、脚本、构建产物、AI 规则目录、EF 迁移与设计器文件
EXC = re.compile(r"(^|/)(test|tests|__tests__|e2e|spec|specs|node_modules|dist|build|target|bin|obj|out|generated|vendor|third[-_]?party|scripts?|tools|migrations|\.agents|\.claude|\.codex|\.cursor|\.github)(/|$)"
                 r"|\.(spec|test)\.|Tests?\.cs$|\.d\.ts$|\.min\.js$|\.Designer\.cs$|\.g\.cs$|\.g\.i\.cs$|ModelSnapshot\.cs$", re.I)
BACKEND_LANGS = {"Java", "Kotlin", "C#", "Go", "Python", "Ruby", "PHP", "Rust", "Scala", "TypeScript", "JavaScript"}

def lang_census(c):
    cnt = {}
    for p in c.FILES:
        ext = os.path.splitext(p)[1].lower()
        if ext in LANG_EXT and not EXC.search(p): cnt[LANG_EXT[ext]] = cnt.get(LANG_EXT[ext], 0) + 1
    return dict(sorted(cnt.items(), key=lambda kv: -kv[1]))

# ———————————————————————— 分支规则 1-01 1-02 1-04 ————————————————————————
def branch_rules(c, b):
    rules = gh_json(f"repos/{c.gh}/rules/branches/{b}")
    try: prot = gh_json(f"repos/{c.gh}/branches/{b}/protection")
    except GHError: prot = None   # 404 = no classic protection
    appr, checks, pr_rule = 0, [], False
    for r in rules or []:
        if r.get("type") == "pull_request": pr_rule = True; appr = max(appr, r.get("parameters", {}).get("required_approving_review_count", 0))
        if r.get("type") == "required_status_checks": checks += [x.get("context") for x in r.get("parameters", {}).get("required_status_checks", [])]
    if prot:
        rv = prot.get("required_pull_request_reviews") or {}
        if rv: pr_rule = True; appr = max(appr, rv.get("required_approving_review_count", 0))
        checks += (prot.get("required_status_checks") or {}).get("contexts", []) or []
    return {"approvals": appr, "checks": sorted(set(x for x in checks if x)), "pr_required": pr_rule}

def check_branch_rules(c):
    if not c.gh:
        for i in ("1-01", "1-02", "1-04"): c.put(i, "证据未提供", "快照没有配置 GitHub 仓库，读不到分支规则", reason="没有 GitHub")
        return
    br = [c.REL] + ([c.DEV] if c.DEV else [])
    BR = {b: branch_rules(c, b) for b in br}
    ev = "；".join(f"{b}：审批数 {v['approvals']}，必需检查 {v['checks'] or '无'}，须经 PR {'是' if v['pr_required'] else '否'}" for b, v in BR.items()) + (f"（{c.devnote}）" if c.devnote else "")
    c.put("1-01", "达标" if all(v["approvals"] >= 1 for v in BR.values()) else "未达标", ev)
    TESTY = re.compile(r"test|测试|verify|check|ci", re.I)
    ok2 = all(v["checks"] and any(TESTY.search(x) for x in v["checks"]) for v in BR.values())
    c.put("1-02", "待人工" if ok2 else "未达标", ev, reason="需人工确认必需检查里包含测试" if ok2 else None)
    c.put("1-04", "达标" if all(v["pr_required"] for v in BR.values()) else "未达标", ev + "（放行名单需管理员权限才能读）")

# ———————————————————————— 1-05 1-06 ————————————————————————
def check_codeowners(c):
    co = next((p for p in (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS") if p in c.FILES), None)
    if not co: c.put("1-05", "未达标", "被审提交中没有 CODEOWNERS 文件"); return
    txt = c.show(co); kinds = {k: bool(re.search(p, txt, re.I)) for k, p in {"迁移": r"migration|changelog|liquibase|flyway", "鉴权": r"auth|security|permission", "资金": r"pay|finance|account|wallet|fund|billing"}.items()}
    c.put("1-05", "待人工", f"{co}：覆盖 {kinds}", kinds, reason="需人工确认分支规则开启了代码所有者审核")

PURPOSE = r"目的|概要|概述|摘要|背景|动机|说明|summary|why|what|description|overview|context|motivation"
SCOPE = r"范围|变更|改动|修改|diff|changes?|scope|影响"
TESTS = r"自测|测试|验证|验收|test|verif|qa"
def judge_pr_template(text):
    return [bool(re.search(p, text, re.I)) for p in (PURPOSE, SCOPE, TESTS)]

def check_pr_template(c):
    tpl = [p for p in c.FILES if re.match(r"(?i)^(\.github/|docs/)?(pull_request_template\.md|pull_request_template/.+\.md)$", p)]
    if not tpl: c.put("1-06", "未达标", "被审提交的 .github（或根目录、docs）下没有 PR 模板文件"); return
    has = judge_pr_template(c.show(tpl[0]))
    c.put("1-06", "达标" if all(has) else "未达标", f"{tpl[0]}：目的/范围/自测 = {has}")

# ———————————————————————— PR 抽样 1-07 1-08 1-09 3-04 9-06 10-02 ————————————————————————
LOCK = re.compile(r"(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|poetry\.lock|Pipfile\.lock|go\.sum|Cargo\.lock|composer\.lock|packages\.lock\.json)$|(^|/)(dist|build|generated|target|bin|obj)/|\.min\.(js|css)$|\.Designer\.cs$")
AI = re.compile(r"^(codex|claude|cursor|copilot|ai|devin|agent)[/-]", re.I)
CONV = re.compile(r"^(fix|feat|feature|chore|docs|refactor|test|perf|build|ci|style|revert|hotfix)(\(.+?\))?!?[:：]", re.I)

def fetch_prs(c, files=True):
    allpr = {}
    for b in [c.REL] + ([c.DEV] if c.DEV else []):
        d0 = (c.START - timedelta(days=1)).date()
        while d0 <= (c.CUT + timedelta(days=1)).date():   # weekly chunks keep each response small
            d1 = d0 + timedelta(days=6)
            out = run(["gh", "pr", "list", "-R", c.gh, "--state", "merged", "--base", b, "--limit", "1000",
                       "--search", f"merged:{d0.isoformat()}..{d1.isoformat()}", "--json", "number,title,mergedAt,headRefName,author,labels,additions,deletions"])
            for x in json.loads(out):
                m = datetime.fromisoformat(x["mergedAt"].replace("Z", "+00:00"))
                if c.START <= m <= c.CUT: x["_base"] = b; allpr[x["number"]] = x
            d0 = d1 + timedelta(days=1)
    sample = sorted(allpr.values(), key=lambda x: (x["mergedAt"], x["number"]), reverse=True)
    def detail(x):
        if files: x["files"] = [{"path": f["filename"], "n": f["additions"] + f["deletions"]} for f in gh_json(f"repos/{c.gh}/pulls/{x['number']}/files?per_page=100", paginate=True) or []]
        if files and ticket_rules(c.S): x["body"] = (gh_json(f"repos/{c.gh}/pulls/{x['number']}") or {}).get("body") or ""
        x["reviews"] = [{"state": r["state"], "login": (r.get("user") or {}).get("login")} for r in (gh_json(f"repos/{c.gh}/pulls/{x['number']}/reviews?per_page=100") or [])]
    with ThreadPoolExecutor(8) as ex: list(ex.map(detail, sample))     # 并行读取；顺序由 sample 决定，不影响结果
    return sample

def ticket_rules(S):
    T = list(S.get("tickets") or [])
    if S.get("ticket_regex"): T.append({"type": "regex", "pattern": S["ticket_regex"]})
    return T

def pr_checks(c, sample, commits_of=None):
    """纯函数：只依赖样本，便于测试。空样本一律“待人工（无样本）”。"""
    n = len(sample); nums = "、".join(f"#{x['number']}" for x in sample[:60]) + ("…" if n > 60 else "")
    empty = lambda i, what: c.put(i, "待人工", f"{c.label}内没有{what}，脚本无法判定", reason="无样本")
    # 1-08
    if n == 0: empty("1-08", "合并 PR")
    else:
        size = lambda x: sum(f["n"] for f in x["files"] if not LOCK.search(f["path"])) if x.get("files") else x["additions"] + x["deletions"]
        small = [x for x in sample if size(x) <= 400]
        c.put("1-08", "达标" if pct_ok(len(small), n, 80) else "未达标", f"{c.label}合并 {n} 个 PR，改动 ≤400 行的 {len(small)} 个（{len(small) * 100 // n}%）", {"样本": nums})
    # 1-09
    if n == 0: empty("1-09", "合并 PR")
    else:
        ap = [x for x in sample if any(r["state"] == "APPROVED" and r["login"] and r["login"] != x["author"]["login"] for r in x.get("reviews", []))]
        c.put("1-09", "达标" if pct_ok(len(ap), n, 90) else "未达标", f"{c.label}合并 {n} 个 PR，有作者以外的人批准的 {len(ap)} 个")
    # 1-07
    T = ticket_rules(c.S)
    if not T: c.put("1-07", "证据未提供", "快照没有声明缺陷或需求的关联方式（编号、链接或提交关联）", reason="快照未配置")
    elif n == 0: empty("1-07", "合并 PR")
    else:
        def linked(x):
            text = (x.get("title") or "") + "\n" + (x.get("body") or "")
            for r in T:
                if r["type"] in ("regex", "link") and re.search(r["pattern"] if r["type"] == "regex" else re.escape(r["pattern"]), text, re.I): return r["type"]
                if r["type"] == "commit" and commits_of and any(re.search(r["pattern"], m, re.I) for m in commits_of(x)): return "commit"
            return None
        hits = [(x, linked(x)) for x in sample]; ok = [h for h in hits if h[1]]
        how = {}
        for _, t in ok: how[t] = how.get(t, 0) + 1
        c.put("1-07", "达标" if pct_ok(len(ok), n, 80) else "未达标", f"{c.label}合并 {n} 个 PR，按快照声明的关联方式命中 {len(ok)} 个，按方式统计 {how}")
    # 3-04
    if not c.DEV: c.put("3-04", "不适用", "单主干，没有开发分支" + (f"（{c.devnote}）" if c.devnote else ""))
    else:
        rel = [x for x in sample if x["_base"] == c.REL]
        if not rel: empty("3-04", f"合入 {c.REL} 的 PR")
        else:
            good = [x for x in rel if x["headRefName"] == c.DEV or any(re.search("hotfix|热修", l["name"], re.I) for l in x["labels"])]
            c.put("3-04", "达标" if pct_ok(len(good), len(rel), 90) else "未达标", f"{c.label}合入 {c.REL} 的 {len(rel)} 个 PR 中来自 {c.DEV} 或带热修复标签的 {len(good)} 个")
    # 9-06
    if n == 0: empty("9-06", "合并 PR")
    else:
        ai = [x for x in sample if AI.search(x["headRefName"]) or any(re.search(r"\bai\b|codex|claude|copilot", l["name"], re.I) for l in x["labels"])]
        c.put("9-06", "达标" if ai else "待人工", f"{c.label}合并 {n} 个 PR，按分支前缀或标签可识别为 AI 产出的 {len(ai)} 个", reason=None if ai else "需人工确认是否用了其他标识方式（如提交尾注）")
    # 10-02
    if n == 0: empty("10-02", "合并 PR")
    else:
        cv = [x for x in sample if CONV.search(x["title"] or "") or any(re.search(r"bug|feature|enhancement|需求|缺陷", l["name"], re.I) for l in x["labels"])]
        c.put("10-02", "达标" if pct_ok(len(cv), n, 90) else "未达标", f"{c.label}合并 {n} 个 PR，标题带类型前缀或带类型标签的 {len(cv)} 个")

def check_prs(c):
    ids = ("1-07", "1-08", "1-09", "3-04", "9-06", "10-02")
    if not c.gh:
        for i in ids: c.put(i, "证据未提供", "快照没有配置 GitHub 仓库，读不到合并 PR", reason="没有 GitHub")
        if not c.DEV: c.put("3-04", "不适用", "单主干，没有开发分支")
        return
    sample = fetch_prs(c)
    c.S["pr_count"] = len(sample); c.S["pr_count_release"] = len([x for x in sample if x["_base"] == c.REL])
    json.dump([{k: x[k] for k in ("number", "_base", "mergedAt", "headRefName", "title")} for x in sample], open(os.path.join(c.OUT, "sample-prs.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cache = {}
    def commits_of(x):
        if x["number"] not in cache: cache[x["number"]] = [m["commit"]["message"] for m in (gh_json(f"repos/{c.gh}/pulls/{x['number']}/commits?per_page=100") or [])]
        return cache[x["number"]]
    pr_checks(c, sample, commits_of)

# ———————————————————————— 工作流 3-01 5-10 ————————————————————————
SKIP = re.compile(r"-DskipTests\b|-Dmaven\.test\.skip=true|--skip-tests|-x\s+test\b|skipTests\s*[:=]\s*true|--no-test|-p:SkipTests=true|SKIP_TESTS\s*[:=]\s*(1|true)", re.I)
def check_workflows(c):
    WF = [p for p in c.FILES if re.match(r"^\.github/workflows/[^/]+\.ya?ml$", p) or p in (".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml") or re.match(r"^\.circleci/config\.ya?ml$", p)]
    pom_skip = [p for p in c.FILES if p.endswith("pom.xml") and re.search(r"<skipTests>\s*true", c.show(p))]
    rel_wf = [p for p in WF if re.search(r"(?i)deploy|release|publish|cicd|(^|/)cd\.ya?ml$|image|docker", p + "\n" + c.show(p))]
    hits = [f"{p}:{n}" for p in rel_wf for n, line in enumerate(c.show(p).splitlines(), 1) if SKIP.search(line)]
    if hits or pom_skip: c.put("3-01", "未达标", f"发布/部署流程中跳过测试的位置：{hits or '无'}；pom 默认跳过测试：{pom_skip or '无'}")
    elif not rel_wf: c.put("3-01", "待人工", f"仓库里没有可识别的发布或部署流程（CI 配置 {len(WF)} 个）", reason="无样本：发布流程可能在仓库外，需人工确认")
    else: c.put("3-01", "达标", f"{len(rel_wf)} 个发布/部署流程中没有跳过测试的参数：{rel_wf}")
    gwf = [p for p in WF if p.startswith(".github/workflows/")]
    if not gwf: c.put("5-10", "待人工", "仓库里没有 GitHub 工作流", reason="无样本：CI 若在其他平台，需人工确认其权限配置")
    else:
        noperm = [p for p in gwf if not re.search(r"(?m)^permissions\s*:", c.show(p))]
        c.put("5-10", "未达标" if noperm else "达标", f"{len(gwf)} 个工作流中没有顶层 permissions 声明的：{noperm or '无'}")

# ———————————————————————— 3-05 迁移 ————————————————————————
MIG_PATTERNS = [
    (r"(db/migration|db/changelog|liquibase|flyway)/.+\.(sql|xml|ya?ml|json)$", "Flyway/Liquibase"),
    (r"(^|/)migrations?/.+\.sql$", "SQL 迁移"),
    (r"(^|/)Migrations/(?!.*(ModelSnapshot|\.Designer)\.cs$).+\.cs$", "EF Core"),
    (r"(^|/)alembic/versions/.+\.py$", "Alembic"),
    (r"(^|/)db/migrate/.+\.rb$", "Rails"),
    (r"(^|/)migrations/(?!__init__\.py$)[^/]+\.py$", "Django"),
    (r"(^|/)prisma/migrations/.+/migration\.sql$", "Prisma"),
]
def migration_files(files):
    out = {}
    for p in files:
        for pat, kind in MIG_PATTERNS:
            if re.search(pat, p, re.I) and not re.search(r"(^|/)(node_modules|scripts?)/", p): out[p] = kind; break
    return out

def check_migrations(c):
    ws = c.git("rev-list", "-1", "--first-parent", f"--before={c.START.isoformat()}", c.SHA, check=False).strip()
    now = migration_files(c.FILES)
    if not now: c.put("3-05", "待人工", "被审提交中没有识别到数据库迁移文件（已支持 Flyway、Liquibase、EF Core、Alembic、Rails、Django、Prisma、SQL 迁移目录）", reason="无样本：项目可能不用迁移，或用了未支持的方式，需人工确认"); return
    if not ws: c.put("3-05", "待人工", "评审期开始前没有提交，无法比较", reason="无样本"); return
    old = migration_files(c.git("ls-tree", "-r", "--name-only", ws).splitlines())
    changed = [l for l in c.git("diff", "--name-status", "--diff-filter=MD", ws, c.SHA).splitlines() if l.split("\t")[-1] in old]
    kinds = sorted(set(now.values()))
    c.put("3-05", "未达标" if changed else "达标", f"识别到迁移方式 {kinds}；评审期初版本 {ws[:10]} 已存在的迁移文件 {len(old)} 个，到 {c.SHA[:10]} 净修改或删除 {len(changed)} 个", changed[:20])

# ———————————————————————— 5-02 运行时文件 ————————————————————————
def check_runtime_files(c):
    RT = re.compile(r"\.(rdb|aof|hprof|jfr|log|dump|heapdump|pid|dmp)$|(^|/)appendonlydir/|(^|/)\.idea/workspace\.xml$|(^|/)\.vs/", re.I)
    tracked = [p for p in c.FILES if RT.search(p)]
    gi = c.show(".gitignore") if ".gitignore" in c.FILES else ""
    need = ["*.rdb", "*.aof", "*.hprof", "*.jfr", "*.log"]
    miss = [n for n in need if not re.search(r"(?m)^\s*" + re.escape(n) + r"\s*$", gi)]
    c.put("5-02", "未达标" if tracked or miss else "达标", f"跟踪的运行时文件 {len(tracked)} 个；.gitignore 缺少 {miss or '无'}", tracked[:30])

# ———————————————————————— 5-09 锁文件 ————————————————————————
def check_locks(c):
    F = set(c.FILES); probs = []; managers = []
    def has_up(p, names):
        d = os.path.dirname(p)
        while True:
            if any((d + "/" + n if d else n) in F for n in names): return True
            if not d: return False
            d = os.path.dirname(d)
    for p in c.FILES:
        if "node_modules/" in p: continue
        b = os.path.basename(p)
        if b == "package.json": managers.append("npm"); has_up(p, ("package-lock.json", "pnpm-lock.yaml", "yarn.lock")) or probs.append(f"{p} 无锁文件")
        elif re.search(r"requirements[^/]*\.txt$", b): managers.append("pip"); [probs.append(f"{p} 未固定版本") for _ in [0] if any(l.strip() and not l.strip().startswith(("#", "-")) and "==" not in l for l in c.show(p).splitlines())]
        elif b == "pyproject.toml": managers.append("python"); has_up(p, ("poetry.lock", "uv.lock", "pdm.lock", "requirements.txt")) or probs.append(f"{p} 无锁文件")
        elif b == "go.mod": managers.append("go"); has_up(p, ("go.sum",)) or probs.append(f"{p} 无 go.sum")
        elif b == "Cargo.toml": managers.append("cargo"); has_up(p, ("Cargo.lock",)) or probs.append(f"{p} 无 Cargo.lock")
        elif b == "pom.xml": managers.append("maven"); re.search(r"<version>\s*(LATEST|RELEASE|\[|\()", c.show(p)) and probs.append(f"{p} 有浮动版本")
        elif b.endswith(".csproj") or b == "Directory.Packages.props": managers.append("nuget"); re.search(r'Version\s*=\s*"[^"]*[\*\[\(]', c.show(p)) and probs.append(f"{p} 有浮动版本")
    if not managers: c.put("5-09", "待人工", "没有识别到包管理器", reason="语言暂不支持或无依赖，需人工确认"); return
    c.put("5-09", "未达标" if probs else "达标", f"包管理器 {sorted(set(managers))}；问题：{probs[:20] or '无'}")

# ———————————————————————— 8-01 规范配置 ————————————————————————
def check_lint(c, langs):
    F = c.FILES; show = c.show
    be_langs = [l for l in langs if l in BACKEND_LANGS - {"TypeScript", "JavaScript"}]
    found = {}
    if any(l in ("Java", "Kotlin") for l in be_langs):
        found["Java/Kotlin"] = any(re.search(r"(^|/)(checkstyle[^/]*\.xml|pmd[^/]*\.xml|spotbugs[^/]*\.xml|detekt[^/]*\.ya?ml|\.editorconfig)$", p) for p in F) or \
            any(p.endswith(("pom.xml", "build.gradle", "build.gradle.kts")) and re.search(r"checkstyle|spotless|pmd|spotbugs|ktlint|detekt", show(p)) for p in F)
    if "C#" in be_langs:
        found["C#"] = any(re.search(r"(^|/)(\.editorconfig|\.globalconfig|stylecop\.json)$", p) for p in F) or \
            any(p.endswith(("Directory.Build.props", ".csproj")) and re.search(r"AnalysisLevel|EnforceCodeStyleInBuild|TreatWarningsAsErrors|StyleCop|Analyzers", show(p)) for p in F)
    if "Go" in be_langs: found["Go"] = any(re.search(r"(^|/)\.golangci\.ya?ml$", p) for p in F)
    if "Python" in be_langs: found["Python"] = any(re.search(r"(^|/)(\.flake8|ruff\.toml|\.ruff\.toml|\.pylintrc|setup\.cfg)$", p) for p in F) or any(p.endswith("pyproject.toml") and re.search(r"\[tool\.(ruff|black|flake8|pylint)", show(p)) for p in F)
    has_fe = any(p.endswith("package.json") and "node_modules/" not in p for p in F)
    if has_fe:
        found["前端 ESLint"] = any(re.search(r"(^|/)(\.eslintrc(\.\w+)?|eslint\.config\.\w+|biome\.jsonc?)$", p) for p in F)
        found["前端格式化"] = any(re.search(r"(^|/)(\.prettierrc(\.\w+)?|prettier\.config\.\w+|biome\.jsonc?)$", p) for p in F)
    unsupported = [l for l in be_langs if l not in ("Java", "Kotlin", "C#", "Go", "Python")]
    if not found: c.put("8-01", "待人工", f"没有识别到受支持的语言（主代码语言 {langs}）", reason="语言暂不支持"); return
    ok = all(found.values())
    c.put("8-01", ("达标" if ok else "未达标") if not unsupported else ("未达标" if not ok else "待人工"), f"规范与格式化配置：{found}" + (f"；暂不支持的语言 {unsupported}" if unsupported else ""), reason="语言暂不支持（部分）" if unsupported and ok else None)

# ———————————————————————— 8-05 超大文件 ————————————————————————
def check_size(c, langs):
    src = [p for p in c.FILES if os.path.splitext(p)[1].lower() in LANG_EXT and not EXC.search(p)]
    if not src: c.put("8-05", "待人工", "没有识别到主代码源文件", reason="语言暂不支持"); return
    big = []
    for p in src:
        if c.show(p).count("\n") > 1000: big.append(p)
    pct = 100 * len(big) / len(src)
    c.put("8-05", "达标" if pct <= 2 else "未达标", f"主代码源文件 {len(src)} 个（{langs}），超过 1000 行 {len(big)} 个，占 {pct:.2f}%", big[:30])

# ———————————————————————— 抽样 5-04 7-07 7-12：语言适配器 ————————————————————————
# 每种语言一个适配器，产出同一种候选：{file, line, name, route}。所有适配器必须通过 tests 里的同一套合同测试
# （带编号的接口、列表或导出接口、事务各至少抽到一个），保证换语言不换口径。
# mode：deco = 标记在方法上方（注解、特性、装饰器）；line = 标记行本身就是接口（路由注册）；inner = 标记在方法体内（显式事务）
JVM_SIG = r"\b(public|protected|private|internal|fun)\b[^=;]*\("
PY_SIG = r"^\s*(async\s+)?def\s+\w+\s*\("
GO_SIG = r"^func\s"
TS_SIG = r"^\s*(export\s+)?(public\s+|private\s+|protected\s+)?(static\s+)?(async\s+)?(function\s+)?(?!(if|for|while|switch|return|catch|await|new|super|this)\b)\w+\s*(<[^>]*>)?\s*\("
NAME = {"jvm": r"(\w+)\s*(<[^>]*>)?\s*\(", "py": r"def\s+(\w+)", "go": r"func\s*(?:\([^)]*\)\s*)?(\w+)", "ts": r"(?:function\s+)?(\w+)\s*(?:<[^>]*>)?\s*\("}
ADAPTERS = [
    # 语言, 后缀, 类别, 模式, 标记, 方法签名, 名称规则
    ("Java/Kotlin", (".java", ".kt"), "endpoint", "deco", r"@(Get|Post|Put|Delete|Patch|Request)Mapping\b", JVM_SIG, "jvm"),
    ("Java/Kotlin", (".java", ".kt"), "tx", "deco", r"@Transactional\b", JVM_SIG, "jvm"),
    ("C#", (".cs",), "endpoint", "deco", r"\[(Http(Get|Post|Put|Delete|Patch))\b", JVM_SIG, "jvm"),
    ("C#", (".cs",), "endpoint", "line", r"\.Map(Get|Post|Put|Delete|Patch)\s*\(", None, None),
    ("C#", (".cs",), "tx", "inner", r"\b(BeginTransaction(Async)?\s*\(|new\s+TransactionScope\s*\(|StartSession(Async)?\s*\()|\[Transaction", JVM_SIG, "jvm"),
    ("Python", (".py",), "endpoint", "deco", r"@\w+(\.\w+)*\.(get|post|put|delete|patch|route|api_route)\s*\(", PY_SIG, "py"),
    ("Python", (".py",), "tx", "deco", r"@(transaction\.)?atomic\b", PY_SIG, "py"),
    ("Python", (".py",), "tx", "inner", r"\b(transaction\.atomic\s*\(|session\.begin(_nested)?\s*\(|\.begin\(\)\s*(as|:))", PY_SIG, "py"),
    ("Go", (".go",), "endpoint", "line", r"\.(GET|POST|PUT|DELETE|PATCH|Get|Post|Put|Delete|Patch|HandleFunc|Handle)\s*\(\s*\"", None, None),
    ("Go", (".go",), "tx", "inner", r"\.(Begin|BeginTx|Transaction)\s*\(", GO_SIG, "go"),
    ("TypeScript/JavaScript", (".ts", ".js", ".mjs"), "endpoint", "line", r"\b(app|router|server|api|routes?)\.(get|post|put|delete|patch)\s*\(\s*['\"`]", None, None),
    ("TypeScript/JavaScript", (".ts",), "endpoint", "deco", r"@(Get|Post|Put|Delete|Patch)\s*\(", TS_SIG, "ts"),
    ("TypeScript/JavaScript", (".ts", ".js", ".mjs"), "tx", "inner", r"\$transaction\s*\(|\.transaction\s*\(|startTransaction\s*\(", TS_SIG, "ts"),
]
SAMPLE_LANGS = {"Java", "Kotlin", "C#", "Python", "Go", "TypeScript", "JavaScript"}
LISTY = r"list|paged|paginat|pageable|export|query|search|列表|导出|分页|\bpage(No|Num|Index|Size)?\b\s*[:=,)]"
IDY = r"\{\w*[iI]d\b[^}]*\}|\{id\}|<(int:|str:|uuid:)?\w*id>|(^|[\x27\x22/]):\w*[iI]d\b|ById|Detail|/\{"
TYPE_DECL = r"\b(class|interface|record|struct)\s+\w+"
ROUTE = r"""["'`]([^"'`]*)["'`]"""

def spans(body, ad):
    """一个适配器在一个文件里找到的候选：(起始行, 结束行, 名称, 路由或注解文本)。"""
    lang, ex, kind, mode, mark, sig, nm = ad
    lines = body.splitlines(); out = []
    for a in [k for k, l in enumerate(lines, 1) if re.search(mark, l)]:
        if mode == "line":
            r = re.search(ROUTE, lines[a - 1]); route = r.group(1) if r else lines[a - 1].strip()[:60]
            out.append((a, min(len(lines), a + 15), route, lines[a - 1])); continue
        if mode == "inner":   # enclosing function: nearest signature above
            s = next((k for k in range(a, 0, -1) if re.search(sig, lines[k - 1])), None)
            if not s: continue
            n = re.search(NAME[nm], lines[s - 1]); end = next((k for k in range(a + 1, len(lines) + 1) if re.search(sig, lines[k - 1])), len(lines))
            out.append((s, end, n.group(1) if n else "?", lines[a - 1])); continue
        m = next((k for k in range(a + (1 if lang == "Python" else 0), min(a + 10, len(lines)) + 1) if re.search(sig, lines[k - 1]) or re.search(TYPE_DECL, lines[k - 1])), None)
        if not m or re.search(TYPE_DECL, lines[m - 1]): continue   # a class-level mapping is not an endpoint
        n = re.search(NAME[nm], lines[m - 1])
        end = next((k for k in range(m + 1, len(lines) + 1) if re.search(r"^\s*(@\w+|\[\w+)", lines[k - 1]) or re.search(sig, lines[k - 1])), len(lines))
        out.append((a, end, n.group(1) if n else "?", "\n".join(lines[a - 1:m - 1] if m > a else lines[a - 1:a])))   # this method's own annotations only
    return out

def changed_ranges(c):
    """评审期初版本到被审版本之间，每个文件改动过的行（新版本行号）。按净变化算，合并提交、多次修改都一样。"""
    ws = c.git("rev-list", "-1", "--first-parent", f"--before={c.START.isoformat()}", c.SHA, check=False).strip()
    exts = sorted({e for ad in ADAPTERS for e in ad[1]})
    diff = c.git("diff", "-U0", "--diff-filter=AM", ws, c.SHA, "--", *[f"*{e}" for e in exts]) if ws else \
        "".join(f"+++ b/{p}\n@@ -0,0 +1,999999 @@\n" for p in c.FILES if p.endswith(tuple(exts)))
    R, cur = {}, None
    for line in diff.splitlines():
        if line.startswith("+++ "): cur = line[6:] if line.startswith("+++ b/") else None; continue
        h = re.match(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)
        if h and cur: s0, ln = int(h.group(1)), int(h.group(2) or 1); R.setdefault(cur, []).append((s0, s0 + max(ln, 1) - 1))
    return R

def candidates(c, kind, want=None):
    if not hasattr(c, "_ranges"): c._ranges = changed_ranges(c)
    res = []
    for f, ranges in c._ranges.items():
        if EXC.search(f) or f not in c.FILES: continue
        ads = [ad for ad in ADAPTERS if ad[2] == kind and f.endswith(ad[1])]
        if not ads: continue
        body = c.show(f)
        for ad in ads:
            for (a, e, name, ctx) in spans(body, ad):
                if want and not (re.search(want, name, re.I) or re.search(want, ctx, re.I)): continue
                if any(lo <= e and hi >= a for lo, hi in ranges): res.append({"file": f, "line": a, "name": name, "lang": ad[0]})
    uniq = {(x["file"], x["line"]): x for x in res}
    return list(uniq.values())

def seeded(c, items, n=5):
    """用被审提交号做种子排序后取前 n 个：同一快照谁跑都一样，评审期结束前猜不到会抽到谁。"""
    return sorted(items, key=lambda x: hashlib.sha256(f"{c.SHA}|{x['file']}|{x['line']}".encode()).hexdigest())[:n]

def check_samples(c, langs):
    backend = [l for l in langs if l in BACKEND_LANGS]
    unsup = [l for l in backend if l not in SAMPLE_LANGS]
    for i, kind, want, what in (("7-07", "tx", None, "事务方法（逐个确认方法内是否有远程调用）"), ("7-12", "endpoint", LISTY, "列表或导出接口（逐个确认有无分页或上限）"), ("5-04", "endpoint", IDY, "带资源编号的接口（逐个确认服务端是否校验数据归属）")):
        pool = candidates(c, kind, want); s = seeded(c, pool)
        if s: c.put(i, "待人工", f"{c.label}内改动过的{what.split('（')[0]}共 {len(pool)} 个，按被审提交号随机抽 {len(s)} 个（{what.split('（')[1].rstrip('）')}）", s, reason="需人工确认")
        elif backend and not any(l in SAMPLE_LANGS for l in backend): c.put(i, "待人工", f"后端语言 {unsup} 暂不支持自动抽样", reason="语言暂不支持")
        else: c.put(i, "待人工", f"{c.label}内没有改动过的{what.split('（')[0]}" + (f"；另有暂不支持的语言 {unsup}" if unsup else ""), reason="无样本")

# ———————————————————————— 防突击：持续性与临时整改迹象 ————————————————————————
PERSIST = ("1-05", "1-06", "3-01", "5-02", "5-09", "5-10", "8-01")   # 配置类条目：评审期开始时就要满足
# 规范类文件：CI 流程、分支相关配置、CODEOWNERS、PR 模板、AI 总规则与钩子、代码规范与格式化配置、.gitignore（不含依赖清单和技能正文）
GOVERN = re.compile(r"(^|/)(\.github/workflows/[^/]+|\.github/CODEOWNERS|CODEOWNERS|\.github/pull_request_template[^/]*|\.github/dependabot\.ya?ml|\.gitlab-ci\.ya?ml|Jenkinsfile|AGENTS\.md|CLAUDE\.md|\.claude/settings[^/]*\.json"
                    r"|\.editorconfig|\.globalconfig|\.gitignore|\.eslintrc[^/]*|eslint\.config\.\w+|\.prettierrc[^/]*|prettier\.config\.\w+|biome\.jsonc?|checkstyle[^/]*\.xml|pmd[^/]*\.xml|stylecop\.json"
                    r"|Directory\.Build\.props|\.golangci\.ya?ml|ruff\.toml|\.flake8|\.pre-commit-config\.ya?ml|\.husky/[^/]+|\.gitleaks\.toml)$", re.I)

def persistence(c, langs):
    """把配置类检查在评审期初版本上再跑一遍：期末满足、期初不满足的，判“期内整改”，本期不计分。"""
    ws = c.git("rev-list", "-1", "--first-parent", f"--before={c.START.isoformat()}", c.SHA, check=False).strip()
    if not ws: return
    old = Ctx(dict(c.S)); old.repo, old.SHA, old.DEV, old.devnote, old.label, old.START, old.CUT = c.repo, ws, c.DEV, c.devnote, c.label, c.START, c.CUT
    old.FILES = c.git("ls-tree", "-r", "--name-only", ws).splitlines(); old.OUT = c.OUT
    for fn in (check_codeowners, check_pr_template, check_workflows, check_runtime_files, check_locks, lambda o: check_lint(o, langs)):
        try: fn(old)
        except Exception: pass
    for i in PERSIST:
        if c.R.get(i, {}).get("result") == "达标" and i in old.R and old.R[i]["result"] != "达标":
            r = c.R[i]; r["result"] = "未达标"; r["reason"] = "期内整改：评审期开始时还不满足，下一期起计分"; r["evidence"] += f"；期初版本 {ws[:10]}：{old.R.get(i, {}).get('evidence', '')[:120]}"

def ruleset_freshness(c):
    """分支规则在评审期内才创建或修改的，1-01、1-02、1-04 的达标本期不计分。"""
    if not c.gh: return
    try: rs = gh_json(f"repos/{c.gh}/rulesets?per_page=100") or []
    except GHError: return
    fresh = [r for r in rs if r.get("updated_at") and datetime.fromisoformat(r["updated_at"].replace("Z", "+00:00")) > c.START]
    if not fresh: return
    note = f"分支规则在评审期内有修改（{len(fresh)} 条，最近 {max(r['updated_at'] for r in fresh)[:10]}）"
    for i in ("1-01", "1-02", "1-04"):
        r = c.R.get(i)
        if r and r["result"] in ("达标", "待人工"): r["result"] = "未达标"; r["reason"] = "期内整改：" + note + "，下一期起计分"
        elif r: r["evidence"] += "；" + note

def late_changes(c, days=7):
    """评审期最后几天集中修改规范类文件的，列为“临时整改迹象”（只提示，不直接扣分）。"""
    base = c.git("rev-list", "-1", "--first-parent", f"--before={(c.CUT - timedelta(days=days)).isoformat()}", c.SHA, check=False).strip()
    if not base: return []
    # 比较“最后 7 天开始时”和期末两个版本的净改动，合并提交带进来的改动也算；按文件去重
    out = c.git("diff", "--name-status", base, c.SHA, check=False)
    return [f"{l.split(chr(9))[0][0]} {l.split(chr(9))[-1]}" for l in out.splitlines() if l and GOVERN.search(l.split("\t")[-1])]

# ———————————————————————— 主流程 ————————————————————————
def main(snap_path, out_dir):
    S = json.load(open(snap_path, encoding="utf-8")); os.makedirs(out_dir, exist_ok=True)
    c = Ctx(S); c.OUT = out_dir
    resolve(c)
    langs = lang_census(c); S["languages"] = langs
    steps = [("1-01 1-02 1-04", lambda: check_branch_rules(c)), ("1-05", lambda: check_codeowners(c)), ("1-06", lambda: check_pr_template(c)),
             ("1-07 1-08 1-09 3-04 9-06 10-02", lambda: check_prs(c)), ("3-01 5-10", lambda: check_workflows(c)), ("3-05", lambda: check_migrations(c)),
             ("5-02", lambda: check_runtime_files(c)), ("5-09", lambda: check_locks(c)), ("8-01", lambda: check_lint(c, list(langs))),
             ("8-05", lambda: check_size(c, list(langs))), ("5-04 7-07 7-12", lambda: check_samples(c, list(langs)))]
    for ids, fn in steps:
        try: fn()
        except Exception as e:   # one failing check never stops the others
            msg = str(e).splitlines()[0][:200] if str(e) else type(e).__name__
            gh_fail = isinstance(e, GHError)
            for i in ids.split():
                if i not in c.R: c.put(i, "证据未提供" if gh_fail else "待人工", f"脚本出错：{msg}", reason="GitHub 读取失败" if gh_fail else "脚本出错")
    for extra in (lambda: persistence(c, list(langs)), lambda: ruleset_freshness(c)):
        try: extra()
        except Exception as e: print("提示：防突击检查未完成：", e)
    try: S["late_changes"] = late_changes(c)
    except Exception: S["late_changes"] = []
    head = (f"{c.label}（{c.START.isoformat()} ～ {c.CUT.isoformat()}）｜{c.REL} {c.SHA[:12]}" + (f"｜{c.DEV} {c.DSHA[:12]}" if c.DEV else "｜单主干")
            + (f"｜合并 PR {S.get('pr_count')} 个" if "pr_count" in S else "｜合并 PR 未读取") + f"｜检查脚本 v{VERSION}")
    open(os.path.join(out_dir, "snapshot-header.txt"), "w", encoding="utf-8").write(head + "\n")
    json.dump({"snapshot": S, "results": c.R}, open(os.path.join(out_dir, "check-results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(head)
    cnt = {}
    for k in sorted(c.R, key=lambda s: tuple(int(x) for x in s.split("-"))):
        r = c.R[k]; cnt[r["result"]] = cnt.get(r["result"], 0) + 1
        print(k, r["result"] + (f"（{r['reason']}）" if r.get("reason") else ""), "|", r["evidence"][:150])
    print("合计", cnt)
    if S.get("late_changes"): print("临时整改迹象（评审期最后 7 天改了规范类文件）：", len(S["late_changes"]), "处")
    return c

if __name__ == "__main__":
    if len(sys.argv) != 3: print(__doc__); sys.exit(2)
    main(sys.argv[1], sys.argv[2])

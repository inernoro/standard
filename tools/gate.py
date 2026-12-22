"""上线大考：针对准备上线的那个提交，生成必考项清单，并给出唯一的上线结论。
由 tools/qr.py --launch 和 tools/score.py 调用，不单独使用。

上线要同时满足三样：
1. 平时分：上一个完整自然月的 100 条得分达到 min_score；
2. 流程红线：这个月一直守住（process_red_lines）；
3. 上线必考项：在准备上线的那个提交上逐项通过，任意一项不通过就不能上线。
流程看整月，状态看这个版本。“没验”不是产品缺陷，但也不能当作通过。"""
import hashlib, re, subprocess
from datetime import date, datetime
import bank as banks, check, release_review

RESULTS = ("通过", "不通过", "没验")
DUMPS = re.compile(r"\.(rdb|aof|hprof|heapdump|dump|dmp)$|(^|/)appendonlydir/", re.I)
BAD_RUN = ("failure", "timed_out", "cancelled", "action_required", "startup_failure", "stale")

def named(x, n):
    """项目约定里的一条：可以写成字符串，也可以写成 {"id": …, "rule": …}。"""
    if isinstance(x, dict): return str(x.get("id") or n), str(x.get("rule") or x.get("name") or "").strip()
    return str(n), str(x).strip()

def draw(scen, launch, commit, features, forced=(), bank=None):
    """从公开场景和独立题库各抽一部分。有题库时，抽题还用到题库里的随机种子，拿不到题库就算不出抽到哪几题。上次没过的严重场景，整组都要重做。"""
    salt = bank["salt"] if bank else ""
    on = [x for x in scen["items"] if not (x["applies_if"] and features.get(x["applies_if"]) is False)]
    order = sorted(on, key=lambda x: hashlib.sha256(f"{commit}:{salt}:{x['id']}".encode()).hexdigest())
    pick = {x["id"] for sev, n in ((True, launch["draw"]["severe"]), (False, launch["draw"]["normal"])) for x in [y for y in order if y["severe"] is sev][:n]}
    pick |= {x["id"] for x in on if x["group"] in forced}
    out = [{"id": x["id"], "text": f"【{'严重' if x['severe'] else '一般'}】{x['title']}。做法：{x['do']}。应该：{x['expect']}", "severe": x["severe"]} for x in on if x["id"] in pick]
    if not bank: return out + [{"id": "独立题库", "text": f"从不公开的题库抽 {launch['draw']['private']} 题", "severe": True, "missing": "没有提供独立题库（qr.py --bank），只考公开场景不算数"}]
    got, left = banks.pick(bank, commit, features, launch["draw"]["private"]); grade = lambda x: "严重" if x["severe"] else "一般"
    return out + [{"id": x["id"], "text": f"【{grade(x)}】{x['ability']}。做法：{x['do']}。应该：{x['expect']}", "public": f"【{grade(x)}】{x['ability']}（独立题库，做法不公开）", "severe": x["severe"], "group": x["group"], "private": True} for x in got]

def assumptions(launch, given):
    """必答假设加上项目自己的假设。没回答的、没写兜底的，只能是“没验”。"""
    mine = {str(x.get("id")): x for x in given if isinstance(x, dict)}; out = []
    for i, name in launch["required_assumptions"].items():
        x = mine.pop(i, None)
        if not x: out.append({"id": i, "text": name, "missing": "项目约定没有回答这条必答假设"}); continue
        out.append(one_assumption(i, name, x))
    return out + [one_assumption(i, str(x.get("assume", "")), x) for i, x in mine.items()]

def one_assumption(i, name, x):
    if str(x.get("not_relied", "")).strip(): return {"id": i, "text": f"{name}。项目说不依赖它：{x['not_relied']}"}
    r = {"id": i, "text": f"{name}。万一不成立：{x.get('if_broken', '')}"}
    if not str(x.get("if_broken", "")).strip(): r["missing"] = "项目约定没有写不成立时怎么兜底"
    return r

def failed_groups(sheet_, scen):
    """上一次大考里没通过的严重场景属于哪几组。"""
    G = {x["id"]: x for x in scen["items"]}
    bad = [p for r in (sheet_ or {}).get("items", []) if r["id"] == "L-11" for p in r.get("parts", []) if p.get("result") == "不通过"]
    return sorted({G[p["id"]]["group"] for p in bad if p["id"] in G and G[p["id"]]["severe"]} | {p["group"] for p in bad if p.get("private") and p.get("severe")})

def facts(c, commit, launch, today, scen, forced=(), bank=None):
    """脚本能查清的事实。c 是已经跑完平时检查的上下文（评审月、分支、GitHub 地址都在里面）。"""
    S = c.S; F = {"commit": commit, "exam_date": today.isoformat(), "month": S["month"], "month_end": c.CUT.isoformat(), "script": {}, "parts": {}, "not_applicable": {}}
    F["features"] = S.get("features") or {}; F["agreement"] = S.get("agreement_source", "")
    F["repository"] = c.gh or S.get("review_repository", "")
    F["coverage_exclusions"] = S.get("coverage_exclusions") or {}
    for it in launch["items"]:
        if it["applies_if"] and F["features"].get(it["applies_if"]) is False:
            F["not_applicable"][it["id"]] = f"项目约定声明：没有“{launch['features'][it['applies_if']]}”"
        if it["parts"] == "scenarios": F["parts"][it["id"]] = draw(scen, launch, commit, F["features"], forced, bank)
        elif it["parts"] == "assumptions": F["parts"][it["id"]] = assumptions(launch, S.get("assumptions") or [])
        elif it["parts"]:
            F["parts"][it["id"]] = [dict(zip(("id", "text"), named(x, n))) for n, x in enumerate(S.get(it["parts"]) or [], 1)]
            if len({p["id"] for p in F["parts"][it["id"]]}) < len(F["parts"][it["id"]]): raise SystemExit(f"项目约定 {it['parts']} 里有重复的编号")
    F["bank"] = {"name": bank.get("name", ""), "version": str(bank.get("version", "")), "count": len(bank["items"]), "sha256": bank["sha256"]} if bank else {}
    load = S.get("target_load")
    F["script"]["L-13"] = {"result": None, "evidence": f"项目约定的目标访问量：{load}" if load else "项目约定里没有写目标访问量（target_load），请先补写再压测"}
    F["on_release_branch"] = ok(c, "merge-base", "--is-ancestor", commit, c.relref)
    tracked = [p for p in c.git("ls-tree", "-r", "--name-only", commit).splitlines() if DUMPS.search(p)]
    if tracked: F["script"]["L-04"] = {"result": "不通过", "evidence": f"git ls-tree {commit[:12]}：仓库跟踪了 {len(tracked)} 个缓存快照或内存转储文件，例如 {tracked[0]}"}
    F["script"].update({k: v for k, v in (("L-19", ci_runs(c, commit)), ("L-20", late_prs(c, commit))) if v})
    return F

def ok(c, *a):
    return subprocess.run(["git", "-C", c.repo, *a], capture_output=True).returncode == 0

def ci_runs(c, commit):
    if not c.gh: return {"result": None, "evidence": "没有 GitHub 地址，脚本读不到这个提交的检查记录"}
    try:
        runs, page = [], 1
        while True:
            got = (check.gh_json(f"repos/{c.gh}/commits/{commit}/check-runs?per_page=100&page={page}") or {}).get("check_runs", [])
            runs += got; page += 1
            if len(got) < 100: break
    except check.GHError as e: return {"result": None, "evidence": f"读取检查记录失败：{str(e)[:120]}"}
    return judge_runs(runs, commit)

def judge_runs(runs, commit):
    if not runs: return {"result": "不通过", "evidence": f"提交 {commit[:12]} 上没有任何自动检查记录"}
    latest = {}
    for r in sorted(runs, key=lambda r: r.get("started_at") or ""): latest[r["name"]] = r
    bad = sorted(n for n, r in latest.items() if r.get("status") != "completed" or r.get("conclusion") in BAD_RUN)
    if bad: return {"result": "不通过", "evidence": f"提交 {commit[:12]} 上 {len(latest)} 个检查中，{len(bad)} 个失败或没跑完：{'、'.join(bad[:8])}"}
    ok = sorted(n for n, r in latest.items() if r.get("conclusion") == "success"); skip = len(latest) - len(ok)
    return {"result": None, "evidence": f"提交 {commit[:12]} 上 {len(latest)} 个检查：成功 {len(ok)} 个（{'、'.join(ok[:12])}），跳过或中性 {skip} 个。请确认其中包含后端和前端的全量测试，跳过的不算通过"}

def late_prs(c, commit):
    """评审月末到上线提交之间合并的 PR：平时分看不到这一段，必须逐个有人复核。"""
    n = len(c.git("rev-list", f"{c.SHA}..{commit}", check=False).splitlines())
    if n == 0: return {"result": "通过", "evidence": f"评审月末版本 {c.SHA[:12]} 到 {commit[:12]} 之间没有新提交"}
    if c.S.get("mode") != "month": raise RuntimeError("大考只用整月评审")
    if not c.gh: return {"result": None, "evidence": f"月末之后有 {n} 个新提交；没有 GitHub 地址，脚本读不到评审记录"}
    k = check.Ctx(dict(c.S)); k.DEV, k.START = c.DEV, c.CUT
    k.CUT = datetime.fromisoformat(c.git("show", "-s", "--format=%cI", commit).strip())
    if k.CUT <= k.START: return {"result": None, "evidence": f"月末之后有 {n} 个新提交，但提交时间早于月末，请人工核对来源"}
    try: prs = check.fetch_prs(k, files=False)
    except check.GHError as e: return {"result": None, "evidence": f"读取 PR 失败：{str(e)[:120]}"}
    def included(x):      # 能确认在上线版本里才直接判；压缩合并后的提交找不到来源，交给人工
        sha = (check.gh_json(f"repos/{c.gh}/pulls/{x['number']}") or {}).get("merge_commit_sha") or ""
        return bool(sha) and ok(c, "merge-base", "--is-ancestor", sha, commit)
    return judge_late(prs, n, included)

def judge_late(prs, commits, included=lambda x: True):
    if not prs: return {"result": None, "evidence": f"月末之后有 {commits} 个新提交，但没有查到合并的 PR，请确认是不是直接推送的"}
    bad_prs = [x for x in prs if not any(r["state"] == "APPROVED" and r["login"] and r["login"] != x["author"]["login"] for r in x.get("reviews", []))]
    bad = [x["number"] for x in bad_prs if included(x)]; unsure = [x["number"] for x in bad_prs if x["number"] not in bad]
    if bad: return {"result": "不通过", "evidence": f"月末之后合并 {len(prs)} 个 PR，其中 {len(bad)} 个没有作者以外的人批准：" + "、".join(f"#{b}" for b in bad[:20])}
    if unsure: return {"result": None, "evidence": f"月末之后合并 {len(prs)} 个 PR，其中 {len(unsure)} 个没有作者以外的人批准，且脚本不能确认它们是否在上线版本里，请逐个核对：" + "、".join(f"#{b}" for b in unsure[:20])}
    return {"result": "通过", "evidence": f"月末之后合并 {len(prs)} 个 PR，全部有作者以外的人批准"}

def early(C, R, F):
    """只凭脚本结论就能确定不能上线的原因；不用等人工项填完。"""
    Q = {x["id"]: x["question"] for x in C["items"] + C["launch"]["items"]}
    out = [] if F["on_release_branch"] else [f"提交 {F['commit'][:12]} 不在发布分支上"]
    out += [f"流程红线 {i} {Q[i]}这个月没做到：{str(R[i].get('evidence') or '')[:160]}" for i in C["launch"]["process_red_lines"] if (R.get(i) or {}).get("result") == "未达标"]
    return out + [f"{i} {Q[i]}没通过：{v['evidence'][:120]}" for i, v in sorted(F["script"].items()) if v["result"] == "不通过"]

def sheet(launch, F):
    """给评审和负责人填写的清单。脚本已经判定的、不适用的不列进来。"""
    todo = []
    for it in launch["items"]:
        i = it["id"]; s = F["script"].get(i)
        if i != "L-23" and (i in F["not_applicable"] or (s and s["result"])): continue
        row = {"id": i, "question": it["question"], "pass": it["pass"], "where": it["where"], "script": s and s["evidence"]}
        if it["kind"] == "sign": row.update(signer="", date="", commit="")
        else:
            if it["parts"]: row["parts"] = [{"id": p["id"], "text": p["text"], "result": "", "evidence": "", **({"owner": "", "due": ""} if p.get("severe") is False else {}), **({k: p[k] for k in ("private", "severe", "group", "public")} if p.get("private") else {})} for p in F["parts"][i] if not p.get("missing")]
            else: row["result"] = ""; row["evidence"] = ""
            row["tested_commit" if it["bind"] == "commit" else "date"] = ""
            if it["waivable"]: row["accepted_by"] = {"who": "", "reason": "", "until": ""}
        if i == "L-23": row.update(release_review.template(F))
        todo.append(row)
    return {"note": "每项填 result（通过／不通过／没验）和 evidence（命令＋输出、文件＋行号或平台记录编号）。在运行中的版本上验的，tested_commit 填当时验的提交号；演练类填 date（YYYY-MM-DD）。"
                    "L-11 里的一般场景不通过时，填 owner（谁来改）和 due（改完日期）；严重场景不通过就是不能上线。"
                    "L-13 没有条件压测时，填“没验”，并由负责人在 accepted_by 里写明谁接受、为什么、到哪天为止。L-23 按附录 L 填多轮审核、覆盖和两类回归。L-22 必须由有权决定上线的人本人填写，评审和 AI 不能代签。",
            "commit": F["commit"], "items": todo}

def day(s):
    try: return date.fromisoformat(str(s).strip())
    except ValueError: return None

def same_commit(x, commit): x = str(x or "").strip().lower(); return len(x) >= 7 and commit.startswith(x)

def judge(it, row, F, launch):
    """一项的最终结论。返回 (结论, 依据, 负责人接受, 填写错误)。"""
    i = it["id"]; exam = day(F["exam_date"])
    if i == "L-23":
        if not row: return None, "", None, "L-23：清单里缺少这一项，不能删"
        result, reason = release_review.judge(row, F)
        return result, reason, None, None
    if i in F["not_applicable"]: return "不适用", F["not_applicable"][i], None, None
    s = F["script"].get(i)
    if s and s["result"]: return s["result"], s["evidence"] + "（脚本）", None, None
    if not row: return None, "", None, f"{i}：清单里缺少这一项，不能删"
    if it["kind"] == "sign":
        if not str(row.get("signer", "")).strip(): return "没验", "负责人还没有签字", None, None
        d = day(row.get("date"))
        if not d or d < exam: return None, "", None, f"{i}：签字日期要写成 YYYY-MM-DD，且不早于大考日期 {F['exam_date']}"
        if not same_commit(row.get("commit"), F["commit"]): return None, "", None, f"{i}：签字的提交号和准备上线的提交 {F['commit'][:12]} 不一致"
        return "通过", f"{row['signer']} 于 {row['date']} 对 {F['commit'][:12]} 签字", None, None
    if it["parts"]:
        want = F["parts"][i]
        if not want: return "没验", f"项目约定里没有写 {it['parts']}，无从验起", None, None
        got = {str(p.get("id")): p for p in row.get("parts", [])}; rs, ev = [], []
        for w in want:
            name = (w.get("public") or w["text"])[:34]          # 独立题库的做法不写进结论和报告
            if w.get("missing"): rs.append("没验"); ev.append(f"{w['id']} {name}：{w['missing']}"); continue
            p = got.get(w["id"], {}); r = p.get("result")
            if r not in RESULTS: return None, "", None, f"{i}：“{name}”还没有结论"
            if r != "没验" and not str(p.get("evidence", "")).strip(): return None, "", None, f"{i}：“{name}”缺少证据"
            note = ""
            if r == "不通过" and w.get("severe") is False:
                u = day(p.get("due"))
                if not str(p.get("owner", "")).strip() or not u or u < exam or (u - exam).days > launch["max_age_days"]: return None, "", None, f"{i}：“{name}”没通过，要写明谁来改（owner）和 {launch['max_age_days']} 天以内的改完日期（due）"
                note = f"，{p['owner']} 在 {u} 前改完"
            rs.append("通过" if note else r); ev.append(f"{w['id']} {name}：{r}{note}" + (f"，{p['evidence']}" if p.get("evidence") else ""))
        res, evidence = ("不通过" if "不通过" in rs else "没验" if "没验" in rs else "通过"), "；".join(ev)
    else:
        res, evidence = row.get("result"), str(row.get("evidence", "")).strip()
        if res not in RESULTS: return None, "", None, f"{i}：还没有结论（通过／不通过／没验）"
        if res != "没验" and not evidence: return None, "", None, f"{i}：缺少证据"
    if res == "通过":
        if it["bind"] == "commit" and not same_commit(row.get("tested_commit"), F["commit"]): return None, "", None, f"{i}：验的不是准备上线的提交 {F['commit'][:12]}（tested_commit 填的是“{row.get('tested_commit', '')}”）"
        if it["bind"] == "recent":
            d = day(row.get("date"))
            if not d: return None, "", None, f"{i}：演练日期要写成 YYYY-MM-DD"
            if d > exam: return None, "", None, f"{i}：演练日期晚于大考日期"
            if (exam - d).days > launch["max_age_days"]: return "没验", f"上次演练是 {d}，超过 {launch['max_age_days']} 天，已过期", None, None
    if res == "没验" and it["waivable"]:
        a = row.get("accepted_by") or {}
        if str(a.get("who", "")).strip():
            u = day(a.get("until"))
            if not str(a.get("reason", "")).strip() or not u: return None, "", None, f"{i}：负责人接受要写明原因和截止日期（YYYY-MM-DD）"
            if u <= exam or (u - exam).days > launch["max_age_days"]: return None, "", None, f"{i}：接受的截止日期要在大考之后 {launch['max_age_days']} 天以内"
            return "没验", evidence or "没有实测", a, None
    return res, evidence or "没有写明原因", None, None

def decide(C, res, F, sheet_):
    """唯一的上线结论。res 是 score.score 的结果。"""
    G = C["launch"]; rows = {x["id"]: x for x in sheet_.get("items", [])}; errors, items = [], {}
    if len(rows) != len(sheet_.get("items", [])): errors.append("launch.json 里有重复的必考项编号")
    if sheet_.get("commit") != F["commit"]: errors.append("launch.json 对应的提交和这次大考不一致")
    for it in G["items"]:
        r, ev, accepted, err = judge(it, rows.get(it["id"]), F, G)
        if err: errors.append(err); continue
        items[it["id"]] = {"result": r, "evidence": ev, **({"accepted_by": accepted} if accepted else {})}
    if res["snapshot"].get("month") != F["month"]: errors.append(f"平时分的评审月是 {res['snapshot'].get('month')}，大考要求 {F['month']}")
    if errors: return None, errors
    stop, wait, cond = [], [], []; Q = {x["id"]: x["question"] for x in C["items"]}
    if not F["on_release_branch"]: stop.append(f"准备上线的提交 {F['commit'][:12]} 不在发布分支上")
    best = round(100 * (res["points"] + res["points_missing"]) / res["points_applicable"], 1)
    if res["score"] < G["min_score"]:
        if best < G["min_score"]: stop.append(f"平时分 {res['score']}，不到 {G['min_score']}")
        else: wait.append(f"平时分 {res['score']}，还有 {len(res['evidence_missing'])} 条证据未提供，补齐后最高 {best}")
    for i in G["process_red_lines"]:
        r = res["items"][i]["result"]; q = Q[i]
        if r == "未达标": stop.append(f"流程红线 {i} {q}这个月没做到：{res['items'][i].get('evidence', '')}")
        elif r == "证据未提供": wait.append(f"流程红线 {i} {q}缺证据")
    for it in G["items"]:
        x = items[it["id"]]
        if x["result"] == "不通过": stop.append(f"{it['id']} {it['question']}没通过：{x['evidence']}")
        elif x["result"] == "没验": (cond if x.get("accepted_by") else wait).append(f"{it['id']} {it['question']}还要做：{x['evidence'] if it['id'] == 'L-23' else it['pass']}")
    verdict = "不能上线" if stop else "暂不能上线：证据不足" if wait else "有条件上线" if cond else "可以上线"
    return {"verdict": verdict, "commit": F["commit"], "exam_date": F["exam_date"], "month": F["month"], "score": res["score"], "stop": stop, "wait": wait, "conditions": cond,
            "items": items, "features": F["features"], "agreement": F.get("agreement", ""), "standard_version": C["version"]}, []

def report(L, C):
    say = {"不能上线": "有必须先解决的问题。", "暂不能上线：证据不足": "没有发现必须先解决的问题，但还有内容没验过，验完再定。",
           "有条件上线": "必考项都过了，只有负责人书面接受的例外，到期前必须补上。", "可以上线": "平时分、流程红线和全部必考项都满足。"}
    o = [f"# 上线大考：{L['verdict']}", "", f"> 准备上线的提交：`{L['commit']}` · 大考日期：{L['exam_date']} · 平时分评审月：{L['month']} · 标准 v{L['standard_version']}", f"> 项目约定来自：{L['agreement'] or '没有找到'}", "> 结论只对这个提交有效，换了提交要重考。", "", say[L["verdict"]], ""]
    for t, k in (("必须先解决", "stop"), ("还没验或缺证据", "wait"), ("负责人书面接受的例外", "conditions")):
        if L[k]: o += [f"## {t}", ""] + [f"- {x}" for x in L[k]] + [""]
    red = "；".join(x.split(" ")[1] + (" 没做到" if x in L["stop"] else " 缺证据") for x in L["stop"] + L["wait"] if x.startswith("流程红线"))
    o += ["## 三样条件", "", "| 条件 | 结果 |", "|---|---|", f"| 平时分 ≥ {C['launch']['min_score']} | {L['score']} |",
          f"| 流程红线（{'、'.join(C['launch']['process_red_lines'])}） | {red or '守住了'} |"]
    n = {r: sum(v["result"] == r for v in L["items"].values()) for r in (*RESULTS, "不适用")}
    o += [f"| 上线必考项 {len(L['items'])} 项 | " + "，".join(f"{k} {v}" for k, v in n.items()) + " |", "", "## 必考项明细", "", "| 编号 | 问题 | 结论 | 依据 |", "|---|---|---|---|"]
    for it in C["launch"]["items"]:
        x = L["items"][it["id"]]; a = x.get("accepted_by"); ev = x["evidence"] + (f"；{a['who']} 接受，原因：{a['reason']}，截止 {a['until']}" if a else "")
        o.append(f"| {it['id']} | {it['question']} | {x['result']}{'（负责人接受）' if a else ''} | {ev.replace('|', '/').replace(chr(10), ' ')[:900]} |")
    return "\n".join(o) + "\n"

def today(tz="+08:00"):
    return datetime.now(datetime.fromisoformat("2000-01-01T00:00:00" + tz).tzinfo).date()

def last_month(d):
    return f"{d.year - 1}-12" if d.month == 1 else f"{d.year}-{d.month - 1:02d}"

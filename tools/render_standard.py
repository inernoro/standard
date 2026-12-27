#!/usr/bin/env python3
"""从 standard/criteria.json（唯一数据源）生成 README 的“检查清单”“裁定表”和“必考清单”，并同步技能包里的标准副本。
用法：python tools/render_standard.py          写入
      python tools/render_standard.py --check  只检查是否一致（不一致退出码 1，测试和 CI 用）"""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START, END = "<!-- criteria:start -->", "<!-- criteria:end -->"
LSTART, LEND = "<!-- launch:start -->", "<!-- launch:end -->"
CSTART, CEND = "<!-- categories:start -->", "<!-- categories:end -->"
USTART, UEND = "<!-- rulings:start -->", "<!-- rulings:end -->"
RSTART, REND = "<!-- repo-only:start -->", "<!-- repo-only:end -->"
JUDGE = {"script": "脚本", "manual": "人工", "script+manual": "脚本＋人工"}

def render(C):
    out = []
    for cat in C["categories"]:
        its = [i for i in C["items"] if i["category"] == cat["id"]]
        assert len(its) == cat["count"], (cat, len(its))
        out += [f"### {cat['id']} {cat['name']}（{cat['count']} 条，权重 {sum(i['weight'] for i in its)}）", "", "| 编号 | 权重 | 问题 | 怎样算达标 | 去哪看 | 判定 |", "|---|---|---|---|---|---|"]
        out += [f"| {i['id']} | {i['weight']}{' 红线' if i['red_line'] else ''} | {i['question']} | {i['pass']} | {i['where']} | {JUDGE[i['judge']]} |" for i in its]
        out.append("")
    return "\n".join(out).rstrip() + "\n"

def render_categories(C):
    W = lambda c, n=None: sum(i["weight"] if n is None else i["weight"] == n for i in C["items"] if i["category"] == c["id"])
    total = sum(W(c) for c in C["categories"]); out = ["| 大类 | 问的是什么 | 条数 | 其中关键 | 权重 | 占比 |", "|---:|---|---:|---:|---:|---:|"]
    out += [f"| {c['id']} | {c['name']} | {c['count']} | {W(c, 3)} | {W(c)} | {100 * W(c) / total:.1f}% |" for c in C["categories"]]
    return "\n".join(out + [f"| | **合计** | **{len(C['items'])}** | **{sum(W(c, 3) for c in C['categories'])}** | **{total}** | **100%** |"]) + "\n"

def render_scenarios(S, G):
    out = ["# 附录 A 场景库", "", "<!-- 由 tools/render_standard.py 从 standard/scenarios.json 生成，不要手工改 -->", "",
           f"对应考核：L-11。共 {len(S['items'])} 个场景，其中严重 {sum(x['severe'] for x in S['items'])} 个。", "",
           "用户不会按我们设想的顺序操作。这些场景就是真实用户、真实网络和真实故障会做的事。", "", "## 怎么用", "",
           "- **平时**：改到哪个功能，就从对应的组里挑相关场景做一遍。能自动化的写成测试，以后每次都会跑。",
           "- **验收前**：把适用的场景全部过一遍，每个记下结果、证据和版本。",
           f"- **大考**：脚本从这里随机抽 {G['draw']['severe']} 个严重的、{G['draw']['normal']} 个一般的，再从不公开的独立题库抽 {G['draw']['private']} 个。规则见标准第九节。",
           "- **交给 AI 测**：给它代码仓库、隔离的测试环境和测试账号。要求它记录每一次失败、按严重程度排序，没得到同意之前不修改；做不了的写出步骤，不能说已通过。",
           "- **只在测试环境做**。输错密码、并发、断网、写满磁盘这类操作，不要在生产环境试。", "",
           "“什么时候不用做”只看项目约定里的声明：明确写了没有，才不用做。", "",
           "## 考试范围", "", "能力是公开的，独立题库里的题都落在下面的范围内。只会做这 60 个例子不够，要把能力做到。", "", "| 组 | 考什么能力 |", "|---|---|"] + [f"| {g['id']} {g['name']} | {'、'.join(g['abilities'])} |" for g in S["groups"]] + [""]
    for g in S["groups"]:
        its = [x for x in S["items"] if x["group"] == g["id"]]
        out += [f"## {g['id']} 组：{g['name']}（{len(its)}）", "", "| 编号 | 程度 | 场景 | 怎么做 | 应该看到什么 | 什么时候不用做 |", "|---|---|---|---|---|---|"]
        out += [f"| {x['id']} | {'严重' if x['severe'] else '一般'} | {x['title']} | {x['do']} | {x['expect']} | {'没有' + G['features'][x['applies_if']] if x['applies_if'] else '—'} |" for x in its] + [""]
    return "\n".join(out).rstrip() + "\n"

def scope_of(i, C):
    """适用范围只看脚本真正执行的规则，不另写一份。"""
    n = C["not_applicable"]; f = C["launch"]["features"]
    if i["id"] in n["no_frontend"]: return "有前端的项目"
    if i["id"] in n["single_trunk"]: return "开发和发布分开的项目"
    if i.get("applies_if"): return f"有{f[i['applies_if']]}的项目"
    return "所有准备上线的版本" if i["id"][0] == "L" else "所有项目"

def render_sources(C, R):
    S = R["sources"]; cite = lambda b: "；".join(f"[{S[k]['name']}]({S[k]['url']})" + (f" {w}" if w else "") for k, w in b["refs"]) or "自定"
    n = sum(bool(b["refs"]) for b in R["items"].values()); row = lambda i: f"| {i['id']} | {i['question']} | {cite(R['items'][i['id']])} | {scope_of(i, C)} | {R['items'][i['id']]['own'] or '—'} |"
    out = ["# 附录 H 每一条的依据", "", "<!-- 由 tools/render_standard.py 从 standard/sources.json 生成，不要手工改 -->", "",
           f"共 {len(R['items'])} 条：{n} 条有公开来源，{len(R['items']) - n} 条是自定的。自定的写明为什么这样定、有什么局限。数字门槛（百分比、抽几个、几天内）大多是自定的，公开来源给的是做法，不是数字。", "",
           f"收录前核对过网址能打开、条款编号或章节名存在，核对日期 {R['checked']}。来源更新后，以本标准写的版本为准，升级时再核对。", "", "## 来源、版本和适用范围", "", "| 来源 | 版本 | 适用范围 |", "|---|---|---|"]
    out += [f"| [{s['name']}]({s['url']}) | {s['version']}{'（' + R['checked'] + ' 核对）' if s['version'] == '网页版' or s['version'] == '最新版' else ''} | {s['scope']} |" for s in S.values()]
    H = ["| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |", "|---|---|---|---|---|"]
    for c in C["categories"]: out += ["", f"## {c['id']} {c['name']}", "", *H] + [row(i) for i in C["items"] if i["category"] == c["id"]]
    out += ["", "## 上线必考项", "", *H] + [row(i) for i in C["launch"]["items"]]
    P = C["same_cause"]; out += ["", "## 同一件事，不重复扣分", "", P["note"], "", "| 两条都没做到时 | 为什么是同一件事 |", "|---|---|"] + [f"| {a}、{b} | {w} |" for a, b, w in P["pairs"]]
    return "\n".join(out).rstrip() + "\n"

def span(ids, order):
    """连续三个以上的编号写成 1-07～1-09。"""
    out, n = [], 0
    while n < len(ids):
        m = n
        while m + 1 < len(ids) and ids[m + 1][:-2] == ids[m][:-2] and order.index(ids[m + 1]) == order.index(ids[m]) + 1: m += 1
        out += [f"{ids[n]}～{ids[m]}"] if m - n >= 2 else ids[n:m + 1]; n = m + 1
    return "、".join(out)

def render_rulings(C):
    order = [i["id"] for i in C["items"] + C["launch"]["items"]]
    return "\n".join(["| 情况 | 判定 | 涉及条目 |", "|---|---|---|"] + [f"| {r['when']} | {r['then']} | {r.get('scope') or span(r['items'], order)} |" for r in C["rulings"]]) + "\n"

def render_launch(G):
    na = lambda i: "约定声明没有" + G["features"][i["applies_if"]].strip() if i["applies_if"] else "—"
    out = ["| 编号 | 方面 | 问题 | 怎样算通过 | 去哪看 | 什么时候不适用 |", "|---|---|---|---|---|---|"]
    out += [f"| {i['id']} | {i['area']} | {i['question']} | {i['pass']} | {i['where']} | {na(i)} |" for i in G["items"]]
    return "\n".join(out) + "\n"

def between(text, start, end, body):
    i, j = text.index(start), text.index(end)
    return text[:i + len(start)] + "\n\n" + body + "\n" + text[j:]

def skill_copy(readme):
    # 技能包里的副本：去掉只在仓库首页有意义的部分，链接改成技能包里的位置
    s = re.sub(re.escape(RSTART) + r".*?" + re.escape(REND) + r"\n", "", readme, flags=re.S)
    s = s.replace("](VALUES.md)", "](values.md)")
    s = s.replace("](REVIEW-ARCHITECTURE.md)", "](review-architecture.md)")
    s = re.sub(r"\]\((tools/|standard/|LICENSE)", r"](../\1", s)
    return re.sub(r"\]\((CHANGELOG|CONTRIBUTING)\.md\)", r"](https://github.com/inernoro/standard/blob/main/\1.md)", s)

def review_arch_skill_copy(text):
    # 审查体系全景架构同步到技能包 references/review-architecture.md 时修正相对链接
    s = text.replace("](README.md)", "](standard.md)").replace("](VALUES.md)", "](values.md)")
    s = s.replace("](QUICKSTART.md)", "](https://github.com/inernoro/standard/blob/main/QUICKSTART.md)")
    s = re.sub(r"\]\((tools/[^)]+)\)", r"](../\1)", s)
    s = re.sub(r"\]\((policy/[^)]+|templates/[^)]+)\)", r"](https://github.com/inernoro/standard/blob/main/\1)", s)
    return s

SKILL = os.path.join(ROOT, "skills", "delivery-quality-review")
# 技能包要能单独复制使用：目录结构与仓库一致（tools/ 与 standard/），教材放在 references/handbook/
COPIES = [(f"tools/{n}", f"tools/{n}") for n in ("check.py", "qr.py", "score.py", "gate.py", "issue.py", "paper.py", "bank.py", "review.py")] + [("standard/criteria.json", "standard/criteria.json"), ("standard/scenarios.json", "standard/scenarios.json"), ("standard/explain.json", "standard/explain.json"), ("standard/sources.json", "standard/sources.json"), ("tools/snapshot.example.json", "templates/snapshot.json"), ("VALUES.md", "references/values.md"), ("LICENSE", "LICENSE"), ("LICENSE-MIT", "LICENSE-MIT")]

def wanted(readme_new):
    out = {
        os.path.join(SKILL, "references", "standard.md"): skill_copy(readme_new),
        os.path.join(SKILL, "references", "review-architecture.md"): review_arch_skill_copy(open(os.path.join(ROOT, "REVIEW-ARCHITECTURE.md"), encoding="utf-8").read()),
        os.path.join(SKILL, "references", "playbook-deep-review.md"): open(os.path.join(ROOT, "templates", "map-review-report", "PLAYBOOK.md"), encoding="utf-8").read(),
    }
    for src, dst in COPIES: out[os.path.join(SKILL, dst)] = open(os.path.join(ROOT, src), encoding="utf-8").read()
    C, S = (json.load(open(os.path.join(ROOT, "standard", n), encoding="utf-8")) for n in ("criteria.json", "scenarios.json"))
    scen = render_scenarios(S, C["launch"]); out[os.path.join(ROOT, "appendix", "A-scenarios.md")] = scen
    out[os.path.join(SKILL, "references", "appendix", "A-scenarios.md")] = scen
    src = render_sources(C, json.load(open(os.path.join(ROOT, "standard", "sources.json"), encoding="utf-8"))); out[os.path.join(ROOT, "appendix", "H-sources.md")] = src; out[os.path.join(SKILL, "references", "appendix", "H-sources.md")] = src
    for d in ("handbook", "appendix"):
        for n in sorted(os.listdir(os.path.join(ROOT, d))):
            # 技能包里核心价值观全文叫 references/values.md
            if n.endswith(".md") and n not in ("A-scenarios.md", "H-sources.md"): out[os.path.join(SKILL, "references", d, n)] = open(os.path.join(ROOT, d, n), encoding="utf-8").read().replace("](../VALUES.md)", "](../values.md)")
    return out

def main(check):
    C = json.load(open(os.path.join(ROOT, "standard", "criteria.json"), encoding="utf-8"))
    assert len(C["items"]) == 100 and len({i["id"] for i in C["items"]}) == 100
    rp = os.path.join(ROOT, "README.md"); readme = open(rp, encoding="utf-8").read()
    new = readme
    for x in ((START, END, render(C)), (USTART, UEND, render_rulings(C)), (LSTART, LEND, render_launch(C["launch"])), (CSTART, CEND, render_categories(C))): new = between(new, *x)
    files = wanted(new)
    if check:
        bad = ([rp] if new != readme else []) + [p for p, s in files.items() if not os.path.exists(p) or open(p, encoding="utf-8").read() != s]
        print("一致" if not bad else "不一致：请运行 python tools/render_standard.py\n" + "\n".join(bad)); sys.exit(0 if not bad else 1)
    open(rp, "w", encoding="utf-8").write(new)
    for p, s in files.items():
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w", encoding="utf-8").write(s)
    print("已生成", rp, "并同步技能包", len(files), "个文件")

if __name__ == "__main__":
    main("--check" in sys.argv)

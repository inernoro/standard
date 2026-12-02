#!/usr/bin/env python3
"""从 standard/criteria.json（唯一数据源）生成 README 的“检查清单”一节，并同步技能包里的标准副本。
用法：python tools/render_standard.py          写入
      python tools/render_standard.py --check  只检查是否一致（不一致退出码 1，测试和 CI 用）"""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START, END = "<!-- criteria:start -->", "<!-- criteria:end -->"
JUDGE = {"script": "脚本", "manual": "人工", "script+manual": "脚本＋人工"}

def render(C):
    out = []
    for cat in C["categories"]:
        its = [i for i in C["items"] if i["category"] == cat["id"]]
        assert len(its) == cat["count"], (cat, len(its))
        out += [f"### {cat['id']} {cat['name']}（{cat['count']}）", "", "| 编号 | 问题 | 怎样算达标 | 去哪看 | 判定 |", "|---|---|---|---|---|"]
        out += [f"| {i['id']} | {i['question']} | {i['pass']} | {i['where']} | {JUDGE[i['judge']]} |" for i in its]
        out.append("")
    return "\n".join(out).rstrip() + "\n"

def skill_copy(readme):
    # 技能包里的副本：去掉只在仓库首页有意义的指引行
    return "\n".join(l for l in readme.split("\n") if not l.startswith("> 公共检查脚本") and not l.startswith("> 评审技能包") and not l.startswith("> 教材"))

SKILL = os.path.join(ROOT, "skills", "delivery-quality-review")
# 技能包要能单独复制使用：目录结构与仓库一致（tools/ 与 standard/），教材放在 references/handbook/
COPIES = [(f"tools/{n}", f"tools/{n}") for n in ("check.py", "qr.py", "score.py")] + [("standard/criteria.json", "standard/criteria.json"), ("tools/snapshot.example.json", "templates/snapshot.json")]

def wanted(readme_new):
    out = {os.path.join(SKILL, "references", "standard.md"): skill_copy(readme_new)}
    for src, dst in COPIES: out[os.path.join(SKILL, dst)] = open(os.path.join(ROOT, src), encoding="utf-8").read()
    hb = os.path.join(ROOT, "handbook")
    for n in sorted(os.listdir(hb)):
        if n.endswith(".md"): out[os.path.join(SKILL, "references", "handbook", n)] = open(os.path.join(hb, n), encoding="utf-8").read()
    return out

def main(check):
    C = json.load(open(os.path.join(ROOT, "standard", "criteria.json"), encoding="utf-8"))
    assert len(C["items"]) == 100 and len({i["id"] for i in C["items"]}) == 100
    rp = os.path.join(ROOT, "README.md"); readme = open(rp, encoding="utf-8").read()
    i, j = readme.index(START), readme.index(END)
    new = readme[:i + len(START)] + "\n\n" + render(C) + "\n" + readme[j:]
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

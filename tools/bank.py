#!/usr/bin/env python3
"""独立题库：上线大考用的不公开场景。公开的是考什么能力（scenarios.json 每组的 abilities），不公开的是具体怎么测。
用法：
  python tools/bank.py new <题库.json>      新建一个空题库（带随机种子和一道示例题）
  python tools/bank.py check <题库.json>    检查题库能不能用
规则：
- 题库放在被审项目和本标准仓库之外，只有评审能看。开发人员和他们用的 AI 看得到，就不算独立。
- 每道题必须落在公开的能力范围里（group 和 ability），不能考没声明过的能力。
- 题目不能照抄公开场景。没用过的题不够时，要补新题。
- 抽题用提交号加题库里的随机种子，拿不到题库就算不出会抽到哪几题。抽过的题记在旁边的 .used.json，下次优先抽没用过的。"""
import hashlib, json, os, re, secrets, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); MIN = 12
def read(p):
    with open(p, encoding="utf-8") as f: return json.load(f)
def norm(s): return re.sub(r"\W", "", str(s)).lower()

def problems(B, scen, features):
    """题库的问题。空列表才能用。"""
    G = {g["id"]: g for g in scen["groups"]}; pub = {norm(x["do"]) for x in scen["items"]}; out, seen = [], set()
    if len(str(B.get("salt") or "")) < 16: out.append("salt（随机种子）至少 16 位")
    for x in B.get("items") or []:
        i = str(x.get("id") or "")
        if not re.fullmatch(r"X-\d\d\d?", i) or i in seen: out.append(f"{i or '（没编号）'}：编号要写成 X-01 这样，而且不能重复")
        seen.add(i)
        if x.get("group") not in G: out.append(f"{i}：group 不在公开的分组里"); continue
        if x.get("ability") not in G[x["group"]]["abilities"]: out.append(f"{i}：ability 不在公开的能力范围里，{G[x['group']]['name']}可以考：{'、'.join(G[x['group']]['abilities'])}")
        if not isinstance(x.get("severe"), bool): out.append(f"{i}：severe 要写 true 或 false")
        if x.get("applies_if") not in (None, *features): out.append(f"{i}：applies_if 不认识")
        for k in ("do", "expect"):
            if len(norm(x.get(k))) < 6: out.append(f"{i}：{k} 没写清楚")
        if norm(x.get("do")) in pub: out.append(f"{i}：做法照抄了公开场景，不算独立")
    if len(seen) < MIN: out.append(f"只有 {len(seen)} 题，至少 {MIN} 题")
    return out

def ledger(path): p = path + ".used.json"; return read(p) if os.path.exists(p) else {}

def load(path, scen, features, repo=""):
    """读取题库并核对。放错地方、不合格都直接停下。"""
    path = os.path.abspath(path)
    if not os.path.exists(path): raise SystemExit(f"找不到题库：{path}")
    for d, n in ((repo, "被审项目"), (ROOT, "本标准仓库")):
        if d and os.path.normcase(path).startswith(os.path.normcase(os.path.realpath(d)) + os.sep) or d and os.path.normcase(os.path.realpath(path)).startswith(os.path.normcase(os.path.realpath(d)) + os.sep): raise SystemExit(f"题库不能放在{n}里，否则不算独立：{path}")
    B = read(path); bad = problems(B, scen, features)
    if bad: raise SystemExit("题库不能用：" + "".join(f"\n - {x}" for x in bad[:20]))
    with open(path, "rb") as f: B["sha256"] = hashlib.sha256(f.read()).hexdigest()
    B["path"], B["used"] = path, ledger(path); return B

def pick(B, commit, features, n):
    """抽 n 道：先抽没在别的提交上用过的，再按提交号加种子排序。同一个提交重跑，抽到的一样。"""
    on = [x for x in B["items"] if not (x["applies_if"] and features.get(x["applies_if"]) is False)]
    other = lambda x: len([c for c in B["used"].get(x["id"], []) if c != commit]); key = lambda x: hashlib.sha256(f"{commit}:{B['salt']}:{x['id']}".encode()).hexdigest()
    mine = [x for x in on if commit in B["used"].get(x["id"], [])]
    got = mine[:n] if len(mine) >= n else sorted(on, key=lambda x: (other(x), key(x)))[:n]
    if len(got) < n: raise SystemExit(f"题库里这个项目适用的题只有 {len(on)} 道，不够抽 {n} 道")
    left = sum(other(x) == 0 for x in on) - len(got); return sorted(got, key=lambda x: x["id"]), left

def record(B, commit, ids):
    for i in ids:
        if commit not in B["used"].setdefault(i, []): B["used"][i].append(commit)
    tmp = B["path"] + ".used.json.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f: json.dump(B["used"], f, ensure_ascii=False, indent=1)
    os.replace(tmp, B["path"] + ".used.json")

def main(a):
    if len(a) != 2 or a[0] not in ("new", "check"): print(__doc__); return 2
    scen, C = read(os.path.join(ROOT, "standard", "scenarios.json")), read(os.path.join(ROOT, "standard", "criteria.json"))
    if a[0] == "new":
        x = {"name": "写明是谁的题库", "version": "1", "salt": secrets.token_hex(16), "items": [{"id": "X-01", "group": "B", "ability": "语言和字符", "severe": True, "applies_if": None, "do": "示例，换成自己的题：用法语姓名走完整个流程，检查每一处显示和导出", "expect": "重音字符处处显示正确，导出的文件里也没有变成问号"}]}
        with open(a[1], "x", encoding="utf-8", newline="\n") as f: json.dump(x, f, ensure_ascii=False, indent=1)
        print(f"已新建：{a[1]}\n再写到至少 {MIN} 题，然后运行 check"); return 0
    B = load(a[1], scen, C["launch"]["features"]); print(f"可以用：{len(B['items'])} 题，其中严重 {sum(x['severe'] for x in B['items'])} 题，用过 {len(B['used'])} 题。文件指纹 {B['sha256'][:16]}"); return 0

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))

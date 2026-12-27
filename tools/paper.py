"""正式报告的版面：封面、文件控制表、编号章节、逐条明细、核对与签字。由 tools/issue.py 调用，只负责排版，不算分、不下结论。
配色和“检验单”式版面参考 everyone_is_a_product_manager（MIT，johnsonnoronathan）。只用系统字体，生成时不联网。"""
import copy, html, re
E = lambda s: html.escape(str(s), quote=True)
OPEN = "还没评"; TONE = {"达标": "ok", "通过": "ok", "做到了": "ok", "守住了": "ok", "未达标": "bad", "不通过": "bad", "没守住": "bad", "没做到": "bad", "没满足": "bad", "没验": "wait", "证据未提供": "wait", "还没评": "wait", "还没算出": "wait", "缺证据": "wait", "负责人接受": "wait"}
SAY = {"可以上线": "这个版本可以发给客户。", "有条件上线": "可以发给客户，但列出的例外必须按期补上。", "暂不能上线：证据不足": "先不要发给客户。没有发现必须先解决的问题，但有些内容还没验过。", "不能上线": "不要发给客户。先解决列出的问题，再用新的提交重考。"}

CSS = """
@page{size:A4;margin:20mm 17mm 19mm;
 @top-left{content:"__HEAD__";font:8pt "Noto Sans SC","Microsoft YaHei","PingFang SC",sans-serif;color:#4D554D;border-bottom:.25mm solid #20261F;padding-bottom:1.5mm;vertical-align:bottom;margin-bottom:5mm}
 @top-right{content:"__NO__";font:8pt Consolas,monospace;color:#4D554D;border-bottom:.25mm solid #20261F;padding-bottom:1.5mm;vertical-align:bottom;margin-bottom:5mm}
 @bottom-left{content:"内容指纹 __MARK__";font:7.5pt Consolas,"Noto Sans SC","Microsoft YaHei",monospace;color:#4D554D}
 @bottom-right{content:"第 " counter(page) " 页，共 " counter(pages) " 页";font:8pt "Noto Sans SC","Microsoft YaHei",sans-serif;color:#4D554D}}
@page :first{margin:0;@top-left{content:none;border:0}@top-right{content:none;border:0}@bottom-left{content:none}@bottom-right{content:none}}
:root{--ink:#20261F;--mute:#4D554D;--line:#D4D3CE;--paper:#F1F0EC;--ok:#166534;--okb:#E6F2EB;--bad:#B91C1C;--badb:#FCEAEA;--wait:#854D0E;--waitb:#FBF3E0;--acc:#3F5D45}
*{box-sizing:border-box}html{-webkit-print-color-adjust:exact;print-color-adjust:exact}body{margin:0;color:var(--ink);font:10pt/1.7 "Noto Sans SC","Source Han Sans SC","PingFang SC","Microsoft YaHei",sans-serif;overflow-wrap:break-word}
h1,h2,h3,.seal b,.big{font-family:"Noto Serif SC","Source Han Serif SC","Songti SC","STZhongsong",SimSun,serif}p{margin:0 0 2.5mm}a{color:inherit;text-decoration:none}
.mono{font-family:Consolas,"Cascadia Mono",Menlo,monospace;font-size:.93em}td .mono{white-space:nowrap}.mute{color:var(--mute)}.small{font-size:8.5pt;line-height:1.6}
.cover{height:297mm;padding:24mm 22mm 18mm;display:flex;flex-direction:column;break-after:page;background:var(--paper);border-top:5mm solid var(--ink)}
.cover .kick{font-size:10pt;letter-spacing:.22em;color:var(--mute)}.cover h1{font-size:31pt;line-height:1.28;margin:5mm 0 2mm;font-weight:800}.cover .sub{font-size:13pt;color:var(--mute);margin:0}
.seal{align-self:flex-start;margin:11mm 0 8mm 1mm;padding:5mm 9mm 5.5mm;border:1.1mm double currentColor;border-radius:2mm;transform:rotate(-2deg);text-align:center;color:var(--bad)}.seal.ok{color:var(--ok)}.seal.wait{color:var(--wait)}.seal.month{color:var(--acc)}
.seal small{display:block;font-size:9pt;letter-spacing:.3em;margin-bottom:1mm}.seal b{display:block;font-size:31pt;line-height:1.2;font-weight:900}.seal i{display:block;font:9pt Consolas,monospace;margin-top:1.5mm}
.cover .say{font-size:13.5pt;line-height:1.7;max-width:150mm;margin:0 0 6mm}.cover .ctl{margin-top:auto}.ctl table{background:#fff}.ctl th{width:30mm;background:#fff;color:var(--mute);font-weight:400;white-space:nowrap}
h2{font-size:17pt;line-height:1.35;font-weight:800;margin:0 0 1.5mm;break-after:avoid}h2 .n{font:700 17pt "Noto Serif SC","Source Han Serif SC",Cambria,serif;color:var(--bad);margin-right:3mm}.sec{break-before:page}.sec.flow{break-before:auto;margin-top:12mm}.lead{color:var(--mute);margin:0 0 5mm;padding-bottom:3mm;border-bottom:.3mm solid var(--ink);break-after:avoid}
h3{font-size:12pt;font-weight:700;margin:7mm 0 2.2mm;break-after:avoid}h3 .n{font:700 11pt "Noto Serif SC","Source Han Serif SC",Cambria,serif;color:var(--mute);margin-right:2mm}
table{border-collapse:collapse;width:100%;font-size:8.8pt;line-height:1.55;border-top:.35mm solid var(--ink);border-bottom:.35mm solid var(--ink)}th,td{text-align:left;vertical-align:top;padding:1.7mm 2.2mm;border-bottom:.18mm solid var(--line)}thead th{background:var(--paper);font-weight:600;color:var(--ink);white-space:nowrap;border-bottom:.25mm solid var(--ink)}thead{display:table-header-group}tr{break-inside:avoid}tbody tr:last-child>*{border-bottom:0}.fit{white-space:nowrap;width:1%}.fixed{table-layout:fixed}.fixed td{overflow-wrap:anywhere}.num{font-variant-numeric:tabular-nums;text-align:right}
.chip{display:inline-block;font-size:8.2pt;line-height:1;padding:1.1mm 2mm;border-radius:1mm;background:#e9edeb;color:var(--mute);white-space:nowrap}.chip.ok{background:var(--okb);color:var(--ok)}.chip.bad{background:var(--badb);color:var(--bad);font-weight:600}.chip.wait{background:var(--waitb);color:var(--wait)}
.call{border-left:1.1mm solid var(--bad);background:var(--badb);padding:4mm 5mm;margin:4mm 0;break-inside:avoid}.call.ok{border-color:var(--ok);background:var(--okb)}.call.wait{border-color:var(--wait);background:var(--waitb)}.call.info{border-color:var(--acc);background:#e8f1f6}.call b:first-child{display:block;margin-bottom:1mm}.call ul{margin:0;padding-left:5mm}.call p:last-child{margin:0}
.big{font-size:13pt;line-height:1.75;font-weight:600;margin:0 0 4mm}
.issue{border:.2mm solid var(--line);border-left:1.1mm solid var(--bad);padding:2.6mm 4.5mm;margin:0 0 2.8mm;break-inside:avoid}.issue h3{margin:1mm 0 1.6mm;font-size:12.5pt}.issue{font-size:9.2pt;line-height:1.5}.who{float:right;color:var(--mute)}.issue dl,.kv{display:grid;grid-template-columns:24mm 1fr;gap:1.2mm 4mm;margin:0}.issue dl{gap:.6mm 4mm}.two{columns:2;column-gap:8mm}.issue dt,.kv dt{color:var(--mute)}.issue dd,.kv dd{margin:0}
.tiles{display:grid;grid-template-columns:repeat(5,1fr);border:.2mm solid var(--line);margin:0 0 5mm;break-inside:avoid}.tiles div{padding:3.4mm 4mm;border-right:.2mm solid var(--line)}.tiles div:last-child{border:0}.tiles b{display:block;font:700 19pt/1.15 "Noto Serif SC","Source Han Serif SC",Cambria,serif}.tiles span{font-size:8.5pt;color:var(--mute)}
.bar{display:flex;width:52mm;height:3.2mm;background:#e4eae7;margin-top:1mm}.bar i{display:block;height:100%}.b-ok{background:var(--ok)}.b-bad{background:var(--bad)}.b-wait{background:#d9a441}.b-open{background:#cbd3cf}.legend{font-size:8.2pt;color:var(--mute);margin:2mm 0 0}.legend i{display:inline-block;width:3mm;height:3mm;margin:0 1.4mm 0 4mm;vertical-align:-.4mm}.keep{break-inside:avoid}
.toc{margin:0;padding:0;list-style:none}.toc li{display:grid;grid-template-columns:9mm 46mm 1fr;padding:2mm 0;border-bottom:.18mm solid var(--line)}.toc b{font:700 11pt "Noto Serif SC","Source Han Serif SC",Cambria,serif;color:var(--bad)}.toc strong{font-weight:600}.toc span{color:var(--mute)}
.sign td{height:15mm}.sec>h3{margin-top:6mm}.dense{font-size:8.3pt;line-height:1.45}.dense th,.dense td{padding:1.15mm 2mm}.grp td{background:var(--paper);font-weight:600;border-top:.25mm solid var(--ink);break-after:avoid}.trio{display:grid;grid-template-columns:repeat(3,1fr);border-top:.3mm solid var(--line);border-bottom:.3mm solid var(--line);margin:0 0 8mm}.trio div{padding:3.5mm 4mm 3.5mm 0}.trio b{display:block;font:800 17pt/1.3 "Noto Serif SC","Source Han Serif SC",Cambria,serif}.trio span{color:var(--mute);font-size:9pt}
"""

def plain(s):
    """脚本给的依据是给机器核对的写法，印出来时换成人话。只换说法，不改事实。"""
    s = re.sub(r"审批数 (\d+)，必需检查 (无|[^；（]+?)，须经 PR (是|否)", lambda m: f"需要 {m[1]} 人批准，{'没有必须通过的检查' if m[2] == '无' else '必须通过 ' + m[2]}，{'改动要走 PR' if m[3] == '是' else '可以不走 PR 直接推送'}", str(s))
    s = re.sub(r"\{('[^{}]*)\}", lambda m: "、".join(k.strip(" '") + (" 有" if v.strip() == "True" else " 没有") for k, _, v in (x.rpartition(":") for x in m[1].split(","))), s)
    s = re.sub(r"\[('[^\[\]]*)\]", lambda m: "、".join(x.strip(" '\"") for x in m[1].split(",")), s)
    s = re.sub(r"（([^（）]*)）", lambda m: "（" + "、".join(m[1].split("、")[:3]) + f" 等 {len(m[1].split('、'))} 项）" if m[1].count("、") > 6 else m[0], s)
    return re.sub(r"(\d{4}-\d\d)(合并|合入|内)", r"\1 \2", s.replace("（脚本）", "")).replace("git ls-tree ", "提交 ")
def when(s): return re.sub(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d):\d\d\S*", r"\1 \2", str(s))

def chip(t): return f"<span class='chip {TONE.get(t, '')}'>{E(t)}</span>"
WIDE = {"编号": 14, "权重": 12, "方面": 20, "程度": 12, "结果": 23}       # 毫米。有“问题”一列的表用固定列宽，长路径不会把它挤窄
def cols(head, q): return "<colgroup>" + "".join(f"<col style='width:{WIDE[h]}mm'>" if h in WIDE else f"<col style='width:{q}mm'>" if n == "q" else "<col>" for n, h in head) + "</colgroup>"
def table(head, rows, fit=(0,), q=None, cls=""):
    c = lambda n: f" class='{'' if q is not None else 'fit' if n in fit else ''}'"
    return f"<table class='{cls}{' fixed' if q is not None else ''}'>{cols([('q' if n == q else n, h) for n, h in enumerate(head)], 50) if q is not None else ''}<thead><tr>" + "".join(f"<th{c(n)}>{E(h)}</th>" for n, h in enumerate(head)) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td{c(n)}>{v}</td>" for n, v in enumerate(r)) + "</tr>" for r in rows) + "</tbody></table>"
def mono(s): return f"<span class=mono>{E(s)}</span>"
def count(xs, *names): return sum(x in names for x in xs)

class Doc:
    """按顺序编号的章节，同时生成目录。"""
    def __init__(self): self.secs, self.sub = [], 0
    def sec(self, title, lead, gist, flow=False, mark=""): self.secs.append([title, lead, gist, [], flow, mark or str(sum(not x[5].isalpha() for x in self.secs) + 1)]); self.sub = 0
    def add(self, *h): self.secs[-1][3] += h
    def h3(self, t): self.sub += 1; self.add(f"<h3><span class=n>{self.secs[-1][5]}.{self.sub}</span>{E(t)}</h3>")
    def toc(self): return "<ol class=toc>" + "".join(f"<li><b>{n}</b><strong><a href='#s{n}'>{E(t)}</a></strong><span>{E(g)}</span></li>" for t, _, g, _, _, n in self.secs) + "</ol>"
    def html(self): return "".join(f"<section class='sec{' flow' if fl else ''}' id=s{n}><h2><span class=n>{n}</span>{E(t)}</h2><p class=lead>{E(l)}</p>{''.join(b)}</section>" for t, l, _, b, fl, n in self.secs)

def basis(i, X):
    """这一条要求从哪来：公开来源和条款，再写自定的部分。"""
    b, S = X["src"]["items"].get(i), X["src"]["sources"]
    if not b: return ""
    return "；".join([S[k]["name"] + ("" if S[k]["version"] == "网页版" or S[k]["version"] in S[k]["name"] else " " + S[k]["version"]) + (f" {w}" if w else "") for k, w in b["refs"]] + ([b["own"]] if b["own"] else []))

def problem(i, evidence, X, C, label):
    """一个必须解决的问题：查到什么、后果、谁来改、怎么改、做到什么算完成。"""
    x = X["items"].get(i) or {}; Q = {a["id"]: a for a in C["items"] + C["launch"]["items"]}.get(i, {})
    rows = [("查到了什么", evidence), ("要求", Q.get("pass")), ("要求的依据", basis(i, X)), ("会有什么后果", x.get("risk")), ("怎么改", x.get("fix")), ("完成标准", x.get("done") or Q.get("pass"))]
    owner = x.get("owner") or X["owners"].get(str(Q.get("category")), "研发负责人")
    return f"<div class=issue>{mono(i) if Q else ''} {chip(label) if label else ''} <span class=who>{E(owner)}负责</span><h3>{E(x.get('fact') or Q.get('question') or i)}</h3><dl>" + "".join(f"<dt>{a}</dt><dd>{E(b)}</dd>" for a, b in rows if b) + "</dl></div>"

def split(s):
    """把“流程红线 1-01 ……没做到：依据”拆成编号和依据；没有编号的整句就是问题。"""
    m = re.search(r"(?:流程红线 )?(\d+-\d\d|L-\d\d) .*?(?:没做到|没通过)：(.*)$", s, re.S); return (m.group(1), m.group(2)) if m else ("", s)

def cover(R, C, project, no, day, mark, replaces, by, audience):
    L, v = R["launch"], R["verdict"]; tone = "month" if not L else "ok" if v == "可以上线" else "wait" if v != "不能上线" else ""
    seal = ("考核结论", v, R["commit"][:12]) if L else ("平时分", f"{R['res']['score']} 分", R["res"]["grade"])
    say = SAY[v] if L else "这份报告说明这个月的研发方式，不代表某个版本能不能上线。"
    S = R["scope"]; ctl = [("报告编号", mono(no)), ("被审项目", E(project) + (f"　{mono(S['github'])}" if S.get("github") else "")), ("准备上线的提交" if L else "被审提交", mono(R["commit"])), ("评审月", E(R["month"])), ("考试日期", E(L["exam_date"]) if L else ""), ("出具日期", E(day)), ("考核依据", f"《研发质量审查标准》v{E(R['standard_version'])}"), ("出具人", E(by)), ("分发范围", E(audience)), ("取代", mono(replaces) if replaces else "")]
    ex = [x["result"] for x in R["exam"]]; r = R["res"]
    trio = [(len(L["stop"]), "个问题必须先解决"), (f"{count(ex, '通过')} / {len(ex) - count(ex, '不适用')}", "必考项通过"), (f"{r['score']} 分" if r else "没评完", "平时分，要求不低于 75")] if L else [(f"{r['passed']} / {r['applicable']}", "条做到"), (len(r["red_lines_failed"]), "条红线没守住"), (len(r["evidence_missing"]), "条缺证据")]
    return f"""<div class=cover><div class=kick>{'R6 · 上线大考' if L else 'R5 · 月度考核'}　正式报告</div><h1>{E(project)}<br>{'能不能发给客户' if L else f"{E(R['month'])} 研发质量"}</h1><p class=sub>{'上线大考报告 · FW-REVIEW-STANDARD' if L else '研发方式月度报告 · FW-REVIEW-STANDARD'}</p>
<div class='seal {tone}'><small>{seal[0]}</small><b>{E(seal[1])}</b><i>{E(seal[2])}</i></div><p class=say>{E(say)}</p><div class=trio>{''.join(f'<div><b>{a}</b><span>{b}</span></div>' for a, b in trio)}</div>
<div class=ctl><table><tbody>{''.join(f'<tr><th>{a}</th><td>{b}</td></tr>' for a, b in ctl if b)}</tbody></table><p class='small mute' style='margin:4mm 0 0'>本报告出具后不再修改。情况变化时重新考核，出具新编号的报告。</p></div></div>"""

def conclusion(D, R, C, X):
    L, r, T = R["launch"], R["res"], R["status"]; G = C["launch"]; red = G["process_red_lines"]; n = len(R["exam"])
    stops = [split(s) for s in L["stop"]]; ex = [x["result"] for x in R["exam"]]; rs = [T[i]["result"] for i in red]; bad, unk = count(rs, "未达标"), count(rs, OPEN, "证据未提供")
    D.sec("结论", "能不能发给客户，为什么，先做什么。", "能不能上线、三样条件、先做哪几件事")
    top = {"不能上线": f"经考核，提交 {L['commit'][:12]} 不能上线。有 {len(L['stop'])} 个问题必须先解决。", "可以上线": f"经考核，提交 {L['commit'][:12]} 可以上线。平时分、流程红线和全部必考项都满足。",
           "有条件上线": f"经考核，提交 {L['commit'][:12]} 可以有条件上线。有 {len(L['conditions'])} 项由负责人书面接受，必须按期补上。"}.get(L["verdict"], f"提交 {L['commit'][:12]} 暂不能上线。没有发现必须先解决的问题，还有 {len(L['wait'])} 项没验或缺证据。")
    D.add(f"<p class=big>{E(top)}</p>")
    risks = [X["items"][i]["risk"] for i, _ in stops if i in X["items"]]
    if risks: D.add("<div class=call><b>如果现在就发给客户</b><ul>" + "".join(f"<li>{E(x)}</li>" for x in risks[:5]) + "</ul></div>")
    D.h3("上线要同时满足三样"); sc = f"{r['score']} 分" if r else f"100 条里还有 {R['left']} 条没评，没有算分"
    ok = "没满足" if bad else "还没评" if unk else "守住了"; low = r and r["score"] < G["min_score"]; exam = "没满足" if count(ex, "不通过") else "没验" if [x for x in R["exam"] if x["result"] == "没验" and not x["accepted"]] else "通过"
    D.add(table(["条件", "要求", "这次的情况", "结果"], [
        [f"平时分（{E(R['month'])}）", f"不低于 {G['min_score']} 分", E(sc), chip("还没算出" if not r else "没满足" if low else "做到了")],
        ["流程红线", f"{'、'.join(red)} 整月守住", f"{len(red)} 条里守住 {count(rs, '达标')} 条，没守住 {bad} 条" + (f"，{unk} 条还没评或缺证据" if unk else ""), chip(ok)],
        ["上线必考项", f"{n} 项在这个提交上全部通过", f"通过 {count(ex, '通过')} 项，不通过 {count(ex, '不通过')} 项，没验 {count(ex, '没验')} 项" + (f"，不适用 {count(ex, '不适用')} 项" if count(ex, "不适用") else ""), chip(exam)]]))
    if R["left"]: D.add(f"<p class='small mute' style='margin-top:2.5mm'>还有 {R['left']} 条人工条目没评。已查实的问题足以确定不能上线，评完也不会改变这个结论，所以先出具报告。</p>")
    todo = [(i, X["items"][i]) for i, _ in stops if i in X["items"]] or [(x["id"], X["items"][x["id"]]) for x in R["exam"] if x["result"] == "没验" and x["id"] in X["items"]]
    if todo: D.h3("先做这几件事"); D.add(table(["顺序", "做什么", "谁来做", "做到什么算完成"], [[str(n), f"{E(x['fix'])} {mono(i)}", E(x["owner"]), E(x["done"])] for n, (i, x) in enumerate(todo[:8], 1)], (0, 2)))
    if L["stop"]: D.add("<p class='small mute' style='margin-top:2.5mm'>流程红线看整月。现在改好，要从下一个完整自然月起算；这期间确实要发布，由有权决定的人另行承担责任，不能说是考核通过。</p>")

def month_conclusion(D, R, C, X):
    r = R["res"]; D.sec("结论", "这个月做得怎么样，下个月先改什么。", "分数、没守住的红线、先改哪几条")
    D.add(f"<p class=big>{E(R['month'])} 的平时分是 {r['score']} 分，等级“{E(r['grade'])}”。适用 {r['applicable']} 条，做到 {r['passed']} 条" + (f"，没守住的红线 {len(r['red_lines_failed'])} 条" if r["red_lines_failed"] else "，红线全部守住") + "。</p>")
    risks = [X["items"][i]["risk"] for i in r["red_lines_failed"] if i in X["items"]]
    if risks: D.add("<div class=call><b>红线没守住，会这样</b><ul>" + "".join(f"<li>{E(x)}</li>" for x in risks) + "</ul></div>")
    D.add("<p class='small mute'>分数 = 达标条目的权重之和 ÷ 适用条目的权重之和 × 100。这次是 " + f"{r['points']} ÷ {r['points_applicable']} × 100。红线有一条没守住，等级最高“待改进”。</p>")
    Q = {i["id"]: i for i in C["items"]}; todo = r["fix_order"][:5]
    if todo: D.h3("下个月先做这几件事"); D.add(table(["顺序", "做什么", "谁来做", "做到什么算完成"], [[str(n), E(X["items"].get(i, {}).get("fix") or f"照教材第 {Q[i]['category']} 章做到：{Q[i]['question']}") + " " + mono(i), E(X["items"].get(i, {}).get("owner") or X["owners"][str(Q[i]["category"])]), E(X["items"].get(i, {}).get("done") or Q[i]["pass"])] for n, i in enumerate(todo, 1)], (0, 2)))
    D.h3("哪几个方面最弱"); weak = sorted((c for c in r["categories"] if c["points_total"]), key=lambda c: c["points"] / c["points_total"])[:3]
    D.add(table(["方面", "得分", "没做到", "缺证据", "谁负责改进"], [[E(c["name"]), f"{c['points']} / {c['points_total']}", str(c["fail"]), str(c["missing"]), E(X["owners"][str(c["id"])])] for c in weak], (1, 2, 3, 4)))

def problems(D, R, C, X):
    L = R["launch"]; P = [split(s) for s in L["stop"]] if L else [(i, R["status"][i]["evidence"]) for i in (R["res"]["fix_order"][:5])]
    full = {**{i: v["evidence"] for i, v in R["status"].items()}, **{x["id"]: x["evidence"] for x in R["exam"]}}
    if P or R["findings"]:
        D.sec("必须先解决的问题" if L else "下个月先改这几条", "每个问题写清楚查到了什么、后果、谁来改、做到什么算完成。", f"{len(P) + len(R['findings'])} 个问题，逐个写明依据和完成标准")
        D.add(*[problem(i or s, (full.get(i) or s) if i else "", X, C, "拦住上线" if L else "") for i, s in P])
        for x in R["findings"]: D.add(f"<div class=issue>{chip(x['certainty'])}<h3>{E(x['title'])}</h3><dl>" + "".join(f"<dt>{a}</dt><dd>{E(x[k])}</dd>" for k, a in (("saw", "查到了什么"), ("evidence", "依据"), ("means", "会有什么后果"), ("fix", "怎么改"))) + "</dl></div>")
    if L and L["wait"] and L["items"]:
        D.sec("还没验或缺证据", "这些不是已经确认的缺陷，但验完之前不能上线。", f"{len(L['wait'])} 项"); D.add("<ol>" + "".join(f"<li>{E(x)}</li>" for x in L["wait"]) + "</ol>")
    if L and L["conditions"]:
        D.sec("负责人书面接受的例外", "到期前必须补上，过期后放行报告自动失效。", f"{len(L['conditions'])} 项")
        D.add(table(["编号", "例外", "谁接受", "原因", "截止日期"], [[x["id"], E(x["question"]), E(x["accepted"]["who"]), E(x["accepted"]["reason"]), E(x["accepted"]["until"])] for x in R["exam"] if x["accepted"]], (0, 4)))

def practice(D, R, C, X):
    r, T = R["res"], R["status"]; Q = {i["id"]: i for i in C["items"]}; on = {i: v for i, v in T.items() if v["result"] != "不适用"}; rs = [v["result"] for v in on.values()]; done = len(rs) - count(rs, OPEN)
    D.sec("这个月的研发方式", "版本是研发方式的结果。这一章看平时的习惯，用来督促改进。", f"{R['month']}，十个方面、六条红线和查到的事实")
    D.add("<div class=tiles>" + "".join(f"<div><b>{a}</b><span>{b}</span></div>" for a, b in ((r["score"] if r else "—", "平时分" if r else "平时分（没评完）"), (count(rs, "达标"), "做到"), (count(rs, "未达标"), "没做到"), (count(rs, "证据未提供"), "缺证据"), (f"{done}/{len(rs)}", "已评条数"))) + "</div>")
    D.h3("十个方面"); rows = []
    for c in C["categories"]:
        ids = [i for i in on if Q[i]["category"] == c["id"]]; v = [on[i]["result"] for i in ids]; t = max(1, len(v)); k = (("ok", "达标"), ("bad", "未达标"), ("wait", "证据未提供"), ("open", OPEN))
        rows.append([str(c["id"]), E(c["name"]), "<span class=bar>" + "".join(f"<i class=b-{a} style='width:{100 * count(v, b) / t:.1f}%'></i>" for a, b in k) + "</span>", *[f"<span class=num>{count(v, b) or '·'}</span>" for _, b in k], E(X["owners"][str(c["id"])])])
    D.add("<div class=keep>" + table(["", "方面", "情况", "做到", "没做到", "缺证据", "还没评", "谁负责改进"], rows, (0, 2, 3, 4, 5, 6, 7)) + "<p class=legend><i class=b-ok style='margin-left:0'></i>做到<i class=b-bad></i>没做到<i class=b-wait></i>缺证据<i class=b-open></i>还没评</p></div>")
    D.h3("六条红线"); say = lambda v: {"达标": "守住了", "未达标": "没守住", "证据未提供": "缺证据"}.get(v, v)
    D.add(table(["编号", "红线", "结果", "依据"], [[i, E(Q[i]["question"]) + (" <span class=chip>影响上线</span>" if i in C["launch"]["process_red_lines"] else ""), chip(say(T[i]["result"])), E(T[i]["evidence"] or "评审还没有给出结论")] for i in C["red_lines"]], (0, 2), 1))
    if r and r["same_cause"]: D.h3("同一件事，不重复扣分"); D.add("<p class=mute>这几条也没做到，但和已经扣分的条目是同一件事造成的，不再扣分。改好源头那一条以后，仍要逐条确认。</p>", table(["编号", "问题", "和哪条同源", "为什么"], [[i, E(Q[i]["question"]), E(v[0]), E(v[1])] for i, v in r["same_cause"].items()], (0, 2)))
    known = [i for i in on if T[i]["by"] == "脚本" and i not in C["red_lines"] and T[i]["result"] in ("达标", "未达标")]
    if known: D.h3("从仓库和记录里直接查到的"); D.add("<p class=mute>下面由脚本读取仓库、合并记录和规则得出，谁来查结果都一样。</p>", table(["编号", "问题", "结果", "查到的事实"], [[i, E(Q[i]["question"]), chip(T[i]["result"]), E(T[i]["evidence"][:260])] for i in sorted(known, key=lambda i: (T[i]["result"] == "达标", -Q[i]["weight"]))], (0, 2), 1))
    if r and (r["late_changes"] or r["in_period_fixes"]):
        D.h3("临近考核才改的"); D.add("<p>这些不直接扣分，下个月会重点看是不是还在执行。</p><ul>" + "".join(f"<li>{E(x)}</li>" for x in [f"{i} {Q[i]['question']}（月内才做到，本月不计分）" for i in r["in_period_fixes"]] + [str(x) for x in r["late_changes"][:15]]) + "</ul>")

def exam(D, R, C, X):
    if not R["exam"]: return
    ex = [x["result"] for x in R["exam"]]; D.sec("上线必考项", f"只看提交 {R['commit'][:12]}。任何一项不通过，这个版本都不能上线。", f"{len(ex)} 项，通过 {count(ex, '通过')}，不通过 {count(ex, '不通过')}，没验 {count(ex, '没验')}")
    def why(x):
        ps = R["parts"].get(x["id"]) or []
        if ps and x["result"] != "不通过":
            n = sum(p["result"] == "通过" for p in ps); lost = sum(bool(p.get("missing")) for p in ps); return f"{len(ps)} 条里通过 {n} 条" + (f"，{lost} 条项目约定没有回答" if lost else "") + (f"。<span class=mute>要做：{E(X['items'][x['id']]['fix'])}</span>" if x["result"] == "没验" else "")
        if x["accepted"]: return E(f"{x['evidence']}；{x['accepted']['who']} 接受，截止 {x['accepted']['until']}")
        return E(x["evidence"][:700]) + (("。" if x["evidence"] else "") + f"<span class=mute>要做：{E(X['items'][x['id']]['fix'])}</span>" if x["result"] == "没验" else "")
    D.add(table(["编号", "方面", "问题", "结果", "依据，或还要做什么"], [[x["id"], E(x["area"]), E(x["question"]), chip("负责人接受" if x["accepted"] else x["result"]), why(x)] for x in R["exam"]], (0, 1, 3), 2))
    P = R["parts"]
    if P.get("L-10"): D.h3("要连续走通 3 次的核心流程（L-10）"); D.add(table(["编号", "核心流程", "结果"], [[E(p["id"]), E(p["text"]), chip(p["result"] or "没验")] for p in P["L-10"]], (0, 2)))
    if P.get("L-11"):
        D.h3(f"这次要做的 {len(P['L-11'])} 个场景（L-11）"); D.add("<p class=mute>S 开头的来自公开场景库。X 开头的来自不公开的独立题库：考什么能力是公开的，具体怎么测不公开，所以这里只写能力和结果。</p>"); rows = []
        for p in P["L-11"]:
            m = re.match(r"【(.+?)】(.+?)。做法：(.+?)。?应该：(.+)$", p["text"], re.S); g = re.match(r"【(.+?)】(.+?)（独立题库", p["text"]); rows.append([E(p["id"]), *([E(m.group(1)), E(m.group(2)), E(m.group(4))] if m else [E(g.group(1)), E(g.group(2)), "<span class=mute>做法不公开</span>"] if g else ["", E(p["text"]), E(p.get("missing") or "")]), chip(p["result"] or "没验")])
        D.add(table(["编号", "程度", "场景", "应该看到什么", "结果"], rows, (0, 1, 4), 2))
    if P.get("L-12"): D.h3("默认的前提和兜底（L-12）"); D.add(table(["编号", "前提和兜底", "结果"], [[E(p["id"]), E(p["text"]) + (f" <span class=mute>{E(p['missing'])}</span>" if p.get("missing") else ""), chip(p["result"] or "没验")] for p in P["L-12"]], (0, 2)))

def method(D, R, C):
    S = R["scope"]; L = R["launch"]; langs = "、".join(f"{k} {v} 个文件" for k, v in (S.get("languages") or {}).items())
    D.sec("评审范围和方法", "看了哪些、怎么判的、没看到什么。", "范围、判定规则、没有覆盖的内容"); D.h3("范围")
    D.add("<table class=dense><tbody>" + "".join(f"<tr><th class=fit>{a}</th><td>{E(b)}</td></tr>" for a, b in (("仓库", S.get("github")), ("评审期", f"{when(S.get('window_start', ''))} 到 {when(S.get('cutoff', ''))}" if S.get("cutoff") else R["month"]), ("发布分支", f"{S.get('release_branch', '')}　{S.get('release_sha', '')}"), ("开发分支", f"{S.get('dev_branch') or ''}　{S.get('dev_sha') or ''}".strip()), ("合并的改动", f"{S['pr_count']} 个，其中进发布分支 {S.get('pr_count_release', 0)} 个" if "pr_count" in S else ""), ("代码规模", langs), ("项目约定", (L or {}).get("agreement") or S.get("agreement_source") or "没有找到"), ("检查脚本", f"v{S.get('script_version', '')}"), ("独立题库", f"{R['bank']['name']} 第 {R['bank']['version']} 版，{R['bank']['count']} 题，指纹 {R['bank']['sha256'][:16]}" if R["bank"] else "没有提供" if L else "")) if b) + "</tbody></table>")
    D.h3("怎么判的"); D.add("<ul class=two><li>每条只有做到和没做到，没有中间分。</li><li>能由脚本查清的由脚本判，人工不能改；其余由评审看证据判，没有证据不算做到。</li><li>需要抽样的，按提交号随机抽取，事前猜不到，事后可以重现。</li><li>流程看整月，状态看准备上线的这个提交。</li><li>同一件事造成两条没做到的，只扣权重高的一条。</li><li>分数和结论由脚本在出具报告时重新计算。</li></ul>")
    D.h3("谁评的，有没有利益冲突"); D.add(table(["评审", "角色", "利益冲突"], [[E(x.get("name")), E(x.get("role") or "评审"), E(x.get("conflict"))] for x in R["review"]["reviewers"] if x.get("name")], (0, 1)))
    if R["left"]: D.add("<p class='small mute' style='margin-top:2mm'>这份报告的结论全部由脚本根据查到的事实得出，没有人为判断。</p>")
    D.h3("异议和复核"); obj = R["review"]["objections"]
    D.add(table(["针对", "谁提的", "理由", "复核人", "结果"], [[E(o["item"]), E(f"{o['by']}，{o['date']}"), E(o["reason"]), E(f"{o['second']}，{o['decided']}"), E(f"{o['decision']}：{o['why']}")] for o in obj], (0, 1, 3)) if obj else "<p>到出具时，项目方没有提出异议。</p>", f"<p{' style=margin-top:3mm' if obj else ''}>不同意某一条，可以在报告出具后 10 个工作日内提出，写清楚编号、理由和新的证据。由另一位没有利益冲突的评审在 5 个工作日内复核。改判的重新出报告，旧报告保留；复核期间原结论有效。</p>")
    T = R["status"]; miss = [i for i, v in T.items() if v["result"] == "证据未提供"]; left = [i for i, v in T.items() if v["result"] == OPEN]; D.h3("没有覆盖的内容")
    D.add("<ul>" + "".join(f"<li>{x}</li>" for x in ([f"{len(left)} 条人工条目还没评，逐条列在附录 A，写明要去哪里看"] if left else []) + ([f"{len(miss)} 条缺证据，证据在评审没有权限的地方或没有提供，不算已确认的缺陷：{'、'.join(miss)}"] if miss else []) + ["考核只能发现标准覆盖到的问题，通过考核不保证没有缺陷。"]) + "</ul>")

def appendix(D, R, C, no, mark):
    T = R["status"]; D.sec("100 条逐条结果", "按十个方面排列。权重 3 是关键，2 是重要，1 是基础。", "每一条的结果和依据", mark="A")
    same = (R["res"] or {}).get("same_cause", {}); ev = lambda i: (f"<span class=chip>和 {same[i['id']][0]} 同源，不重复扣分</span> " if i["id"] in same else "") + E(T[i["id"]]["evidence"][:220]) or f"<span class=mute>要看：{E(i['where'])}</span>"; rows = ""
    for c in C["categories"]:
        its = [i for i in C["items"] if i["category"] == c["id"]]; rows += f"<tr class=grp><td colspan=5>{c['id']}　{E(c['name'])}</td></tr>" + "".join(f"<tr><td>{i['id']}</td><td>{i['weight']}</td><td>{E(i['question'])}</td><td>{chip(T[i['id']]['result'])}</td><td>{ev(i)}</td></tr>" for i in its)
    D.add("<table class='dense fixed'>" + cols([(0, "编号"), (1, "权重"), ("q", "问题"), (3, "结果"), (4, "")], 62) + "<thead><tr><th>编号</th><th>权重</th><th>问题</th><th>结果</th><th>依据，或要去哪里看</th></tr></thead><tbody>" + rows + "</tbody></table>")
    D.sec("核对和签收", "确认手里的这份就是出具时的那份。", "文件核对方法、签收栏", mark="B")
    D.add("<dl class=kv><dt>报告编号</dt><dd>" + mono(no) + "</dd><dt>内容指纹</dt><dd>" + mono(mark) + "</dd><dt>核对命令</dt><dd>" + mono("python tools/issue.py --verify 报告.pdf") + "</dd><dt>发布拦截</dt><dd>" + mono(f"python tools/issue.py --allow {R['commit'][:12]} --to 报告目录") + "</dd></dl><p class='small mute' style='margin-top:3mm'>核对命令会比较文件指纹和登记表 issued.json。指纹能发现改动和拿错文件；要防止有意伪造，请把文件指纹另外登记在改不了的地方。</p>")
    s = next((x["evidence"] for x in R["exam"] if x["id"] == "L-22" and x["result"] == "通过"), "")
    if s: D.add(f"<div class='call ok'><b>上线签字（L-22）</b><p>{E(s)}</p></div>")
    D.h3("签收"); D.add(table(["角色", "姓名", "意见", "日期"], [[a, "", "", ""] for a in ("出具人", "复核人", "项目负责人", "接收人")], (0,), cls="sign") + "<p class='small mute' style='margin-top:2mm'>签收只表示看过这份报告，不代替上线签字。</p>")

def guide(L):
    a = [[chip("做到了"), "有证据证明做到了。达标、通过、守住了是同一个意思。"], [chip("没做到"), "查到了没做到的证据。未达标、不通过、没守住是同一个意思。"], *([[chip("没验"), "还没有实际验过。不是缺陷，但也不能当作通过。"]] if L else []), [chip("缺证据"), "证据在评审没有权限的地方，或者没有提供。按没得分算，不算已确认的缺陷。"], [chip(OPEN), "评审还没有给出结论。"], [chip("不适用"), "项目没有这一类内容，不计入。"]]
    v = "<h3>四种结论</h3>" + table(["结论", "什么情况", "能不能发给客户"], [["可以上线", "平时分、流程红线、必考项都满足", "能"], ["有条件上线", "只剩访问量没有条件验，负责人书面接受并写明期限", "能，到期前补上"], ["暂不能上线：证据不足", "没有发现必须先解决的问题，但有内容没验过或缺证据", "先不要"], ["不能上线", "平时分不够、流程红线没守住、必考项不通过，或提交不在发布分支上", "不能"]], (0, 2)) if L else ""
    return "<h3>结果怎么看</h3>" + table(["结果", "是什么意思"], a) + v

def render(R, C, X, project, no, day, mark, replaces="", by="", audience=""):
    R = copy.deepcopy(R)
    for v in [*R["status"].values(), *R["exam"]]: v["evidence"] = plain(v["evidence"])
    if R["launch"]: R["launch"].update({k: [plain(x) for x in R["launch"][k]] for k in ("stop", "wait", "conditions")})
    D = Doc(); L = R["launch"]
    (conclusion if L else month_conclusion)(D, R, C, X); problems(D, R, C, X); practice(D, R, C, X)
    if L: exam(D, R, C, X)
    method(D, R, C); appendix(D, R, C, no, mark); q = lambda s: re.sub(r'[\\"\n<>]', " ", str(s))
    css = CSS.replace("__HEAD__", q(f"{project}　{'上线大考报告' if L else '研发质量月度报告'}")).replace("__NO__", q(no)).replace("__MARK__", mark[:16])
    return f"<!doctype html><html lang=zh-CN><head><meta charset=utf-8><title>{E(project)} {E(no)}</title><style>{css}</style></head><body>{cover(R, C, project, no, day, mark, replaces, by, audience)}<h2>目录</h2><p class=lead>{'只想知道能不能上线，看第 1 章。' if L else '只想知道这个月做得怎么样，看第 1 章。'}要改问题，看第 2 章。其余是依据。</p>{D.toc()}{guide(L)}{D.html()}</body></html>"

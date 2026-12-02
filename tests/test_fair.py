"""《审查机制核心价值观》的硬性规则：每条有依据、同一件事不重复扣分、题库独立、利益冲突和异议有人管、作弊作废。"""
import copy, json, os, random, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, ".."); sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, HERE)
import bank, gate, issue, review, score  # noqa: E402
from test_gate import BANK, C, G, SCEN, SHA, facts, full, monthly, row  # noqa: E402
IDS = [i["id"] for i in C["items"] + G["items"]]
def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read()

class Sources(unittest.TestCase):
    R = json.loads(read("standard", "sources.json"))
    def test_every_item_has_a_basis(self):
        self.assertEqual(list(self.R["items"]), IDS); S = self.R["sources"]
        for s in S.values(): self.assertTrue(all(s[k] for k in ("name", "version", "url", "scope")) and s["url"].startswith("https://"))
        for i, b in self.R["items"].items():
            self.assertTrue(b["refs"] or b["own"].startswith("自定"), i)
            for k, w in b["refs"]: self.assertIn(k, S); self.assertTrue(w, i)
        self.assertEqual(set(S), {k for b in self.R["items"].values() for k, _ in b["refs"]})
    def test_self_made_numbers_are_admitted(self):
        for i in C["items"] + G["items"]:
            if re.search(r"[≥≤<]\s?\d|\d+ ?%|随机抽 \d", i["pass"]) and i["id"] not in ("7-12", "5-04", "7-07"): self.assertTrue(self.R["items"][i["id"]]["own"], f"{i['id']} 有数字门槛，没说明是谁定的")
    def test_appendix_h_lists_every_item(self):
        h = read("appendix", "H-sources.md")
        for i in IDS: self.assertEqual(len(re.findall(rf"^\| {i} \|", h, re.M)), 1, i)

class SameCause(unittest.TestCase):
    def run_score(self, fail, missing=()):
        M = {"items": [{"id": i["id"], "result": "未达标" if i["id"] in fail else "证据未提供" if i["id"] in missing else "达标", "evidence": "x"} for i in C["items"]]}
        r, e = score.score(C, {"results": {}, "snapshot": {"dev_sha": "b", "has_frontend": True}}, M); self.assertEqual(e, []); return r
    def test_one_cause_is_charged_once(self):
        a, b = self.run_score(["1-01"]), self.run_score(["1-01", "1-09"]); self.assertEqual(a["points_applicable"], 200); self.assertEqual((b["points"], b["points_applicable"]), (194, 197)); self.assertEqual(b["same_cause"]["1-09"][0], "1-01"); self.assertEqual(self.run_score(["1-09"])["points_applicable"], 200)
        self.assertEqual(b["items"]["1-09"]["result"], "未达标"); self.assertNotIn("1-09", b["fix_order"]); self.assertIn("1-01", b["fix_order"])
    def test_heavier_one_is_charged(self): self.assertEqual(set(self.run_score(["7-01", "7-14"])["same_cause"]), {"7-01"})
    def test_chain_does_not_swallow_a_different_cause(self):
        r = self.run_score(["1-01", "1-02", "1-03", "1-09", "8-01", "8-02", "8-03", "9-05"]); self.assertEqual(set(r["same_cause"]), {"1-03", "1-09", "8-01"}); self.assertEqual(r["same_cause"]["8-01"][0], "8-02")
    def test_one_item_excuses_at_most_its_own_weight(self):
        W = {i["id"]: i["weight"] for i in C["items"]}; r = self.run_score(["1-02", "1-03", "8-02", "9-05"]); self.assertEqual(set(r["same_cause"]), {"1-03"}); self.assertLessEqual(sum(W[i] for i in r["same_cause"]), W["1-02"])
    def test_missing_evidence_and_red_lines_are_not_softened(self):
        self.assertEqual(self.run_score(["1-01"], ["1-09"])["same_cause"], {}); r = self.run_score(["1-01", "1-02", "2-02", "2-09"]); self.assertEqual(set(r["red_lines_failed"]), {"1-01", "1-02", "2-02"})
        self.assertFalse(set(C["red_lines"]) & {i for p in C["same_cause"]["pairs"] for i in self.run_score(p[:2])["same_cause"]}, "红线条目不能因为同源不扣分")
    def test_fixing_something_never_lowers_the_score(self):
        for a, b, _ in C["same_cause"]["pairs"]:
            both = self.run_score([a, b])["score"]
            for one in (a, b): self.assertGreaterEqual(self.run_score([one])["score"], both - 0.05, (a, b))
        linked = sorted({i for p in C["same_cause"]["pairs"] for i in p[:2]}); rest = [i["id"] for i in C["items"] if i["id"] not in linked]; rnd = random.Random(7)
        for _ in range(400):
            f = rnd.sample(linked, rnd.randint(2, len(linked))) + rnd.sample(rest, rnd.randint(0, 40)); r = self.run_score(f)
            for x in [i for i in f if i in linked]: t = self.run_score([i for i in f if i != x]); self.assertGreaterEqual(t["points"] * r["points_applicable"], r["points"] * t["points_applicable"], (x, sorted(f)))
    def test_pairs_are_valid(self):
        W = {i["id"] for i in C["items"]}
        for a, b, why in C["same_cause"]["pairs"]: self.assertTrue({a, b} <= W and a != b and why)

class Bank(unittest.TestCase):
    def setUp(self): self.t = tempfile.TemporaryDirectory(); self.p = os.path.join(self.t.name, "b.json"); self.put(BANK)
    def tearDown(self): self.t.cleanup()
    def put(self, B):
        with open(self.p, "w", encoding="utf-8") as f: json.dump({k: v for k, v in B.items() if k in ("name", "version", "salt", "items")}, f, ensure_ascii=False)
    def load(self, **kw): return bank.load(self.p, SCEN, G["features"], **kw)
    def ids(self, commit, B): return [x["id"] for x in bank.pick(B, commit, {}, 4)[0]]

    def test_no_bank_means_untested(self):
        F = facts(); F["parts"]["L-11"] = gate.draw(SCEN, G, SHA, {}); L = full(F); v, e = gate.decide(C, monthly(), F, L); self.assertEqual(e, []); self.assertEqual(v["verdict"], "暂不能上线：证据不足")
    def test_draws_from_both(self):
        D = gate.draw(SCEN, G, SHA, {}, (), self.load()); self.assertEqual((sum(not x.get("private") for x in D), sum(bool(x.get("private")) for x in D)), (8, 4)); self.assertIn("一共随机抽 12 个", next(i for i in G["items"] if i["id"] == "L-11")["pass"])
    def test_draw_cannot_be_predicted_without_the_bank(self):
        other = {**self.load(), "salt": "z" * 32}; pub = lambda B, c: [x["id"] for x in gate.draw(SCEN, G, c, {}, (), B) if not x.get("private")]; mine = self.load()
        self.assertTrue(any(pub(mine, f"{n:040x}") != pub(other, f"{n:040x}") for n in range(5))); self.assertEqual(pub(mine, SHA), pub(self.load(), SHA))
    def test_same_commit_same_questions_new_commit_new_questions(self):
        B = self.load(); a = self.ids(SHA, B); bank.record(B, SHA, a); B = self.load(); self.assertEqual(self.ids(SHA, B), a); b = self.ids("b" * 40, B); self.assertFalse(set(a) & set(b)); bank.record(B, "b" * 40, b); self.assertFalse((set(a) | set(b)) & set(self.ids("c" * 40, self.load())))
    def test_rerun_keeps_questions_even_after_the_bank_is_used_up(self):
        for c in "de": B = self.load(); bank.record(B, c * 40, self.ids(c * 40, B))          # 前面已经有人考过
        B = self.load(); first = self.ids(SHA, B); bank.record(B, SHA, first)
        for n in range(1, 9): B = self.load(); bank.record(B, f"{n:040x}", self.ids(f"{n:040x}", B)); self.assertEqual(self.ids(SHA, self.load()), first, n)
    def test_must_live_outside_the_project_and_this_repo(self):
        with self.assertRaises(SystemExit): self.load(repo=self.t.name)
        self.load(repo=self.t.name + "x")
        with self.assertRaises(SystemExit) as e: bank.load(os.path.join(ROOT, "standard", "scenarios.json"), SCEN, G["features"])
        self.assertIn("不能放在本标准仓库", str(e.exception))
    def test_bad_banks_are_refused(self):
        def bad(f):
            B = copy.deepcopy(BANK); f(B); return bank.problems(B, SCEN, G["features"])
        self.assertEqual(bad(lambda B: None), [])
        for f in (lambda B: B.update(salt="short"), lambda B: B["items"].pop(), lambda B: B["items"][0].update(ability="没声明过的能力"), lambda B: B["items"][0].update(group="Z"), lambda B: B["items"][0].update(id="X-02"), lambda B: B["items"][0].update(do=SCEN["items"][0]["do"] + "。"), lambda B: B["items"][0].update(expect=""), lambda B: B["items"][0].update(severe="是"), lambda B: B["items"][0].update(applies_if="x")): self.assertTrue(bad(f))
    def test_respects_declared_features(self):
        B = copy.deepcopy(BANK); [x.update(applies_if="file_upload") for x in B["items"][:6]]; B["used"] = {}
        for n in range(30): self.assertTrue({x["id"] for x in bank.pick(B, f"{n:040x}", {"file_upload": False}, 4)[0]} <= {x["id"] for x in B["items"][6:]})
        [x.update(applies_if="file_upload") for x in B["items"][:10]]
        with self.assertRaises(SystemExit): bank.pick(B, SHA, {"file_upload": False}, 4)
    def test_failed_private_question_brings_back_the_group(self):
        F = facts(); L = full(F); p = next(x for x in row(L, "L-11")["parts"] if x.get("private")); p["result"] = "不通过"; self.assertEqual(gate.failed_groups(L, SCEN), [p["group"]]); self.assertEqual(gate.decide(C, monthly(), F, L)[0]["verdict"], "不能上线")
    def test_questions_never_reach_the_result(self):
        F = facts(); L = full(F); v = json.dumps(gate.decide(C, monthly(), F, L)[0], ensure_ascii=False); rows, parts = issue.exam_rows(C, F, L); v += json.dumps([rows, parts], ensure_ascii=False)
        for x in BANK["items"]: self.assertNotIn(x["do"], v); self.assertNotIn(x["expect"], v)
        self.assertIn("独立题库", v)
    def test_command_line(self):
        p = os.path.join(self.t.name, "n.json"); r = lambda *a: subprocess.run([sys.executable, os.path.join(ROOT, "tools", "bank.py"), *a], capture_output=True, env=dict(os.environ, PYTHONIOENCODING="utf-8")).returncode; self.assertEqual([r("new", p), r("check", p), r("check", self.p), r("new", p)], [0, 1, 0, 1])

class Review(unittest.TestCase):
    OK = {"reviewers": [{"name": "甲", "role": "评审", "conflict": "没有"}], "objections": [], "void": {"reason": "", "evidence": ""}}
    OBJ = {"item": "1-01", "by": "项目组", "date": "2026-12-01", "reason": "规则已开启", "second": "乙", "second_conflict": "没有", "decision": "维持", "why": "月内没有生效", "decided": "2026-12-03"}
    def errors(self, f=lambda V: None, **kw): V = copy.deepcopy(self.OK); f(V); return review.check(V, set(IDS), **kw)
    def test_reviewer_and_conflict_are_required(self):
        self.assertEqual(self.errors(), []); self.assertTrue(review.check(None, set(IDS))); self.assertTrue(review.check(review.BLANK, set(IDS))); self.assertTrue(self.errors(lambda V: V["reviewers"][0].update(conflict="")))
    def test_someone_without_conflict_must_check(self):
        c = lambda V: V["reviewers"][0].update(conflict="参与过开发"); self.assertTrue(self.errors(c)); self.assertEqual(self.errors(lambda V: (c(V), V["reviewers"].append({"name": "乙", "role": "复核", "conflict": "没有"}))), [])
        self.assertEqual(self.errors(c, script_only=True), []); self.assertTrue(self.errors(lambda V: V["reviewers"][0].update(conflict=""), script_only=True))
    def test_objections_must_be_closed_by_another_person(self):
        o = lambda **k: self.errors(lambda V: V["objections"].append({**self.OBJ, **k})); self.assertEqual(o(), [])
        for k in ({"second": "甲"}, {"second": ""}, {"decision": ""}, {"why": ""}, {"second_conflict": "上下级"}, {"item": "99-99"}, {"reason": ""}, {"date": "昨天"}, {"decided": "2026-11-01"}): self.assertTrue(o(**k), k)
    def test_void_needs_reason_and_evidence(self):
        self.assertTrue(self.errors(lambda V: V["void"].update(reason="泄题"))); self.assertEqual(review.void(self.OK), ""); self.assertIn("泄题", review.void({"void": {"reason": "泄题", "evidence": "聊天记录"}}))

class Values(unittest.TestCase):
    def test_every_value_says_how_it_is_done(self):
        home = re.findall(r"^\| [^|]* \| (\d+) \| \*\*(.+?)\*\* \|", read("README.md"), re.M); rows = re.findall(r"^\| (\d+) \| (.+?) \| (.+?) \|(.*)\|$", read("appendix", "I-values.md"), re.M); self.assertEqual([r[:2] for r in rows], home); self.assertTrue(all(r[2].strip() for r in rows))

if __name__ == "__main__": unittest.main()

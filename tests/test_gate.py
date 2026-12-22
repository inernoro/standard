"""上线大考：任意一样条件不满足都不能上线；没验不等于通过；证据必须对应准备上线的那个提交。"""
import copy, json, os, shutil, subprocess, sys, tempfile, unittest
from datetime import date, timedelta
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.join(HERE, "..", "tools")
sys.path.insert(0, TOOLS); sys.path.insert(0, HERE)
import gate  # noqa: E402
from test_check import git, write, CONTROLLER_V1, CONTROLLER_V2  # noqa: E402

C = json.load(open(os.path.join(TOOLS, "..", "standard", "criteria.json"), encoding="utf-8")); G = C["launch"]
SCEN = json.load(open(os.path.join(TOOLS, "..", "standard", "scenarios.json"), encoding="utf-8"))
ASSUME = [{"id": i, "if_broken": "有兜底"} for i in G["required_assumptions"]]
BANK = {"name": "测试题库", "version": "1", "salt": "s" * 32, "used": {}, "sha256": "0" * 64,
        "items": [{"id": f"X-{n:02d}", "group": g["id"], "ability": g["abilities"][n % 2], "severe": n % 4 != 0, "applies_if": None, "do": f"不公开的做法第 {n} 号", "expect": f"不公开的预期第 {n} 号"} for n in range(1, 13) for g in [SCEN["groups"][n % 9]]]}
SHA = "a" * 40; DAY = date(2026, 12, 2)

def facts(**kw):
    F = {"repository": "org/app", "commit": SHA, "exam_date": DAY.isoformat(), "month": "2026-11", "features": {}, "not_applicable": {}, "on_release_branch": True,
         "parts": {"L-09": [{"id": "R1", "text": "一物一码"}, {"id": "R2", "text": "作废后不能再用"}], "L-10": [{"id": "1", "text": "下单"}], "L-11": gate.draw(SCEN, G, SHA, {}, (), BANK), "L-12": gate.assumptions(G, ASSUME)},
         "script": {"L-19": {"result": None, "evidence": "检查全部成功"}, "L-20": {"result": "通过", "evidence": "没有新提交"}}}
    F.update(kw); return F

def monthly(score=80.0, passed=80, missing=(), red=()):
    W = {i["id"]: i["weight"] for i in C["items"]}
    items = {i["id"]: {"result": "未达标" if i["id"] in red else "证据未提供" if i["id"] in missing else "达标"} for i in C["items"]}
    return {"score": score, "passed": passed, "applicable": 100, "evidence_missing": list(missing), "points": score * 2, "points_applicable": 200, "points_missing": sum(W[i] for i in missing), "items": items, "snapshot": {"month": "2026-11"}}

def full(F):
    L = gate.sheet(G, F)
    for x in L["items"]:
        if x["id"] == "L-22": x.update(signer="研发负责人", date=DAY.isoformat(), commit=SHA[:12]); continue
        if "parts" in x:
            for p in x["parts"]: p.update(result="通过", evidence="验收记录 1")
        else: x.update(result="通过", evidence="记录 1")
        if "tested_commit" in x: x["tested_commit"] = SHA[:12]
        if x["id"] == "L-23":
            x.update(tested_commit=SHA, release_id="REL1", implementer="丙", scope_result="通过", open_blockers=0, scope_evidence="范围表", security_check="安全记录",
                     business_check="业务记录", security_result="通过", business_result="通过")
            for n, r in enumerate(x["daybreak"]):
                r.update(run_id=f"run-{n}", status="completed", scope="在审范围", delta="无新增",
                         finished_at=f"2026-12-02T0{n}:00:00+08:00", reviewer="审核人", evidence=f"报告-{n}")
            for p in x["coverage"]:
                p.update(result="通过", owner="甲", reviewer="乙", objects=["目标"], verified=["目标"], evidence="检查单-" + p["id"])
                if "production_plan" in p: p["production_plan"] = "首批由乙核对，异常暂停"
        if "date" in x: x["date"] = (DAY - timedelta(days=10)).isoformat()
    return L

def row(L, i): return next(x for x in L["items"] if x["id"] == i)

class Decide(unittest.TestCase):
    def setUp(self): self.F = facts(); self.L = full(self.F); self.M = monthly()
    def verdict(self, **kw):
        v, err = gate.decide(C, kw.get("M", self.M), kw.get("F", self.F), self.L); self.assertFalse(err, err); return v
    def errors(self):
        v, err = gate.decide(C, self.M, self.F, self.L); self.assertIsNone(v); return err

    def test_all_good(self): self.assertEqual(self.verdict()["verdict"], "可以上线")

    def test_every_single_item_can_veto(self):
        for it in G["items"]:
            if it["kind"] == "sign": continue
            F = facts(); F["script"].pop(it["id"], None); self.L = full(F); x = row(self.L, it["id"])
            if "parts" in x: next(p for p in x["parts"] if "owner" not in p)["result"] = "不通过"
            else: x["result"] = "不通过"
            v = self.verdict(F=F); self.assertEqual(v["verdict"], "不能上线", it["id"]); self.assertTrue(v["stop"][0].startswith(it["id"]))

    def test_every_single_item_untested_blocks(self):
        for it in G["items"]:
            F = facts(); F["script"].pop(it["id"], None); self.L = full(F); x = row(self.L, it["id"])
            if it["kind"] == "sign": x["signer"] = ""
            elif "parts" in x: x["parts"][0].update(result="没验", evidence="")
            else: x.update(result="没验", evidence="")
            self.assertEqual(self.verdict(F=F)["verdict"], "暂不能上线：证据不足", it["id"])

    def test_low_score_stops(self): self.assertEqual(self.verdict(M=monthly(74.9, 75 - 1))["verdict"], "不能上线")

    def test_low_score_only_for_lack_of_evidence_waits(self):
        miss = [i["id"] for i in C["items"] if i["id"] not in C["red_lines"]][:10]
        self.assertEqual(self.verdict(M=monthly(70.0, 70, miss))["verdict"], "暂不能上线：证据不足")
        self.assertEqual(self.verdict(M=monthly(60.0, 60, miss))["verdict"], "不能上线")

    def test_process_red_lines(self):
        for i in G["process_red_lines"]:
            self.assertEqual(self.verdict(M=monthly(95.0, 95, red=[i]))["verdict"], "不能上线", i)
            self.assertEqual(self.verdict(M=monthly(95.0, 95, missing=[i]))["verdict"], "暂不能上线：证据不足", i)

    def test_state_red_line_last_month_does_not_block_a_fixed_version(self):
        self.assertEqual(self.verdict(M=monthly(95.0, 95, red=["5-01", "5-02"]))["verdict"], "可以上线")

    def test_commit_must_be_on_release_branch(self): self.assertEqual(self.verdict(F=facts(on_release_branch=False))["verdict"], "不能上线")

    def test_evidence_from_another_commit_is_rejected(self):
        for bad in ("b" * 12, "", "aaa"):
            row(self.L, "L-01")["tested_commit"] = bad; self.assertIn("L-01", self.errors()[0])

    def test_drill_expiry(self):
        x = row(self.L, "L-14")
        x["date"] = (DAY - timedelta(days=90)).isoformat(); self.assertEqual(self.verdict()["verdict"], "可以上线")
        x["date"] = (DAY - timedelta(days=91)).isoformat(); self.assertEqual(self.verdict()["verdict"], "暂不能上线：证据不足")
        x["date"] = (DAY + timedelta(days=1)).isoformat(); self.assertIn("L-14", self.errors()[0])

    def test_only_load_test_can_be_accepted_and_only_for_a_limited_time(self):
        acc = {"who": "研发负责人", "reason": "没有压测环境", "until": (DAY + timedelta(days=60)).isoformat()}
        row(self.L, "L-13").update(result="没验", evidence="", accepted_by=dict(acc)); v = self.verdict()
        self.assertEqual(v["verdict"], "有条件上线"); self.assertIn("没有压测环境", gate.report(v, C))
        row(self.L, "L-13")["accepted_by"]["until"] = (DAY + timedelta(days=91)).isoformat(); self.assertIn("L-13", self.errors()[0])
        self.L = full(self.F); row(self.L, "L-01").update(result="没验", evidence="", accepted_by=dict(acc))
        self.assertEqual(self.verdict()["verdict"], "暂不能上线：证据不足")
        self.L = full(self.F); row(self.L, "L-13").update(result="不通过", accepted_by=dict(acc))   # 测了没过，不能靠接受放行
        self.assertEqual(self.verdict()["verdict"], "不能上线")

    def test_incomplete_sheet_gives_no_verdict(self):
        row(self.L, "L-03")["result"] = ""; self.assertIn("L-03", self.errors()[0])
        self.L = full(self.F); row(self.L, "L-03")["evidence"] = " "; self.assertIn("L-03", self.errors()[0])
        self.L = full(self.F); self.L["items"] = [x for x in self.L["items"] if x["id"] != "L-03"]; self.assertIn("L-03", self.errors()[0])
        self.L = full(self.F); row(self.L, "L-09")["parts"].pop(); self.assertIn("L-09", self.errors()[0])     # 删掉一条业务规则也不行

    def test_script_verdict_cannot_be_overridden(self):
        F = facts(); F["script"]["L-19"] = {"result": "不通过", "evidence": "1 个检查失败"}; self.assertEqual(self.verdict(F=F)["verdict"], "不能上线")

    def test_no_project_agreement_means_untested(self):
        F = facts(parts={**facts()["parts"], "L-09": [], "L-10": []}); self.L = full(F); row(self.L, "L-09")["result"] = "通过"
        self.assertEqual(self.verdict(F=F)["verdict"], "暂不能上线：证据不足")

    def test_signature(self):
        x = row(self.L, "L-22"); x["commit"] = "b" * 12; self.assertIn("L-22", self.errors()[0])
        x.update(commit=SHA, date=(DAY - timedelta(days=1)).isoformat()); self.assertIn("L-22", self.errors()[0])

    def test_wrong_month_is_rejected(self): self.M["snapshot"]["month"] = "2026-10"; self.assertTrue(self.errors())

class Scenarios(unittest.TestCase):
    def test_draw_is_reproducible_and_changes_with_the_commit(self):
        pub = lambda c: [x for x in gate.draw(SCEN, G, c, {}, (), BANK) if not x.get("private")]; a, b, c = pub(SHA), pub(SHA), pub("b" * 40)
        self.assertEqual(a, b); self.assertNotEqual([x["id"] for x in a], [x["id"] for x in c])
        self.assertEqual((sum(x["severe"] for x in a), sum(not x["severe"] for x in a)), (G["draw"]["severe"], G["draw"]["normal"]))

    def test_every_scenario_can_be_drawn(self):
        seen = {x["id"] for n in range(400) for x in gate.draw(SCEN, G, f"{n:040x}", {}) if not x.get("missing")}; self.assertEqual(seen, {x["id"] for x in SCEN["items"]})

    def test_only_declared_features_remove_scenarios(self):
        need = {x["id"] for x in SCEN["items"] if x["applies_if"] == "file_upload"}
        seen = {x["id"] for n in range(200) for x in gate.draw(SCEN, G, f"{n:040x}", {"file_upload": False})}; self.assertFalse(seen & need)

    def test_failed_severe_scenario_brings_back_its_whole_group(self):
        sheet = {"items": [{"id": "L-11", "parts": [{"id": "S-24", "result": "不通过"}, {"id": "S-35", "result": "不通过"}]}]}
        forced = gate.failed_groups(sheet, SCEN); self.assertEqual(forced, ["D"])                      # S-35 是一般场景，不整组重做
        got = {x["id"] for x in gate.draw(SCEN, G, SHA, {}, forced)}; self.assertTrue({x["id"] for x in SCEN["items"] if x["group"] == "D"} <= got)

    def test_minor_failure_needs_owner_and_due_date(self):
        F = facts(); L = full(F); p = next(p for p in row(L, "L-11")["parts"] if "owner" in p); p["result"] = "不通过"
        v, err = gate.decide(C, monthly(), F, L); self.assertIsNone(v); self.assertIn("L-11", err[0])
        p.update(owner="前端", due=(DAY + timedelta(days=30)).isoformat()); v, err = gate.decide(C, monthly(), F, L); self.assertFalse(err); self.assertEqual(v["verdict"], "可以上线")
        p["due"] = (DAY + timedelta(days=91)).isoformat(); v, err = gate.decide(C, monthly(), F, L); self.assertTrue(err)

    def test_unanswered_assumption_means_untested(self):
        for given in (ASSUME[1:], [{"id": "A-01"}] + ASSUME[1:], ASSUME + [{"id": "P1", "assume": "只有一个仓库", "if_broken": ""}]):
            F = facts(); F["parts"]["L-12"] = gate.assumptions(G, given); L = full(F); v, err = gate.decide(C, monthly(), F, L)
            self.assertFalse(err); self.assertEqual(v["verdict"], "暂不能上线：证据不足")
        self.assertFalse([x for x in gate.assumptions(G, [{"id": "A-01", "not_relied": "默认就按公网设计"}] + ASSUME[1:]) if x.get("missing")])

class Script(unittest.TestCase):
    def test_check_runs(self):
        run = lambda n, c, t="1", s="completed": {"name": n, "status": s, "conclusion": c, "started_at": t}
        self.assertEqual(gate.judge_runs([], SHA)["result"], "不通过")
        self.assertIsNone(gate.judge_runs([run("test", "success"), run("e2e", "skipped")], SHA)["result"])       # 成功也要人确认测了什么
        self.assertEqual(gate.judge_runs([run("test", "success"), run("e2e", "failure")], SHA)["result"], "不通过")
        self.assertEqual(gate.judge_runs([run("test", None, s="in_progress")], SHA)["result"], "不通过")
        self.assertIsNone(gate.judge_runs([run("test", "failure", "1"), run("test", "success", "2")], SHA)["result"])  # 以最后一次为准

    def test_late_prs(self):
        pr = lambda n, who: {"number": n, "author": {"login": "dev"}, "reviews": [{"state": "APPROVED", "login": who}] if who else []}
        self.assertEqual(gate.judge_late([pr(1, "peer")], 1)["result"], "通过")
        self.assertEqual(gate.judge_late([pr(1, "peer"), pr(2, "dev")], 2)["result"], "不通过")
        self.assertIsNone(gate.judge_late([pr(1, None)], 1, included=lambda x: False)["result"])
        self.assertIsNone(gate.judge_late([], 3)["result"])                                                     # 有提交没 PR：不能当作通过

class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); r = self.repo = os.path.join(self.tmp, "svc"); os.makedirs(r)
        git(r, "init", "-q", "-b", "main"); git(r, "config", "user.email", "t@example.com"); git(r, "config", "user.name", "t")
        old = (date.today().replace(day=1) - timedelta(days=40)).isoformat(); last = (date.today().replace(day=1) - timedelta(days=5)).isoformat()
        write(r, {"src/OrdersController.cs": CONTROLLER_V1}); git(r, "add", "-A"); git(r, "commit", "-q", "-m", "init", date=old + "T10:00:00+08:00")
        write(r, {"src/OrdersController.cs": CONTROLLER_V2}); git(r, "add", "-A"); git(r, "commit", "-q", "-m", "feat", date=last + "T10:00:00+08:00")
        write(r, {"cache/dump.rdb": "x", ".quality-review.json": json.dumps({"month": "2020-01", "features": {"money": False}, "business_rules": ["一物一码"], "core_journeys": [{"id": "J1", "name": "下单"}]})})
        git(r, "add", "-A"); git(r, "commit", "-q", "-m", "release"); git(r, "tag", "v1")
        write(r, {".quality-review.json": "{}"}); git(r, "add", "-A"); git(r, "commit", "-q", "-m", "after")       # 之后的改动不影响 v1 的大考
        self.out = os.path.join(self.tmp, "out")
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)
    def tool(self, n, *a):
        p = subprocess.run([sys.executable, os.path.join(TOOLS, n), *a], capture_output=True, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")
    def load(self, n): return json.load(open(os.path.join(self.out, n), encoding="utf-8"))
    def save(self, n, x): json.dump(x, open(os.path.join(self.out, n), "w", encoding="utf-8"), ensure_ascii=False)

    def test_launch_flow(self):
        rc, log = self.tool("qr.py", self.repo, "--launch", "v1", "--out", self.out, "--no-fetch"); self.assertEqual(rc, 0, log)
        F, L = self.load("gate.json"), self.load("launch.json")
        self.assertEqual(F["commit"], subprocess.run(["git", "-C", self.repo, "rev-parse", "v1"], capture_output=True, text=True).stdout.strip())
        self.assertNotEqual(F["month"], "2020-01")                                   # 大考不接受约定里写死的旧月份
        self.assertEqual(set(F["not_applicable"]), {"L-06"})                         # 只有声明为 false 的才不适用
        self.assertEqual(F["script"]["L-04"]["result"], "不通过")                    # 上线版本里跟踪了缓存快照
        self.assertIn("已经可以确定：这个版本不能上线", log)
        self.assertEqual(F["parts"]["L-09"][0]["text"], "一物一码"); self.assertEqual(F["parts"]["L-10"][0]["id"], "J1")
        rc, log = self.tool("score.py", self.out); self.assertEqual(rc, 1); self.assertFalse(os.path.exists(os.path.join(self.out, "launch-result.json")))
        M = self.load("manual.json"); [x.update(result="达标", evidence="测试填写") for x in M["items"]]; self.save("manual.json", M)
        for x in L["items"]:
            if "result" in x: x["result"] = "没验"
            for p in x.get("parts", []): p["result"] = "没验"
        self.save("launch.json", L)
        rc, log = self.tool("score.py", self.out); self.assertEqual(rc, 0, log); self.assertEqual(self.load("launch-result.json")["verdict"], "不能上线")
        # 同一个提交重跑不丢已填内容；换目录可以沿用同月的平时分结论
        rc, log = self.tool("qr.py", self.repo, "--launch", "v1", "--out", self.out, "--no-fetch"); self.assertEqual(rc, 0, log)
        self.assertTrue(all(x["result"] == "达标" for x in self.load("manual.json")["items"])); self.assertEqual(self.load("launch.json")["items"][0]["result"], "没验")
        first, self.out = self.out, os.path.join(self.tmp, "out2")
        rc, log = self.tool("qr.py", self.repo, "--launch", "main", "--reuse", first, "--out", self.out, "--no-fetch"); self.assertEqual(rc, 0, log)
        self.assertTrue(all(x["result"] == "达标" for x in self.load("manual.json")["items"])); self.assertEqual(self.load("launch.json")["items"][0]["result"], "")

    def test_month_cannot_be_chosen_for_a_launch(self):
        rc, _ = self.tool("qr.py", self.repo, "--launch", "v1", "--month", "2026-01", "--no-fetch"); self.assertNotEqual(rc, 0)

if __name__ == "__main__":
    unittest.main()

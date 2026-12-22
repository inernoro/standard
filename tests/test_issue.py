"""正式报告：只出 PDF、不能覆盖、改过能发现；没有有效放行报告的提交会被拦住。"""
import contextlib, io, json, os, stat, sys, tempfile, unittest
from datetime import date, timedelta
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "tools")); sys.path.insert(0, HERE)
import issue  # noqa: E402
from test_gate import BANK, C, DAY, SHA, facts, full, row  # noqa: E402

with open(os.path.join(HERE, "..", "standard", "explain.json"), encoding="utf-8") as _f: X = json.load(_f)
FAKE = lambda text: b"%PDF-1.4\n" + text.encode() + b"\n%%EOF"

class Issue(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.out = self.t.name; self.to = os.path.join(self.out, "issued"); self.put("findings.json", []); self.put("review.json", {"reviewers": [{"name": "甲", "role": "评审", "conflict": "没有"}], "objections": [], "void": {}})
        self.put("check-results.json", {"snapshot": {"month": "2026-11", "release_sha": SHA, "dev_sha": "b" * 40, "has_frontend": True, "script_version": C["version"], "languages": {}}, "results": {}})
        self.put("manual.json", {"items": [{"id": i["id"], "result": "达标", "evidence": "记录 1"} for i in C["items"]]})
    def tearDown(self):
        for d, _, fs in os.walk(self.out):
            for f in fs: os.chmod(os.path.join(d, f), stat.S_IWRITE | stat.S_IREAD)
        self.t.cleanup()
    def put(self, n, x):
        with open(os.path.join(self.out, n), "w", encoding="utf-8") as f: json.dump(x, f, ensure_ascii=False)
    def get(self, n):
        with open(os.path.join(self.out, n), encoding="utf-8") as f: return json.load(f)
    def exam(self, change=lambda L: None, F=None):
        F = F or facts(); L = full(F); change(L); self.put("gate.json", F); self.put("launch.json", L)
    def make(self, **kw): return issue.issue(self.out, "示例项目", self.to, make=kw.pop("make", FAKE), **kw)
    def refuse(self, word, **kw):
        with self.assertRaises(SystemExit) as e: self.make(**kw)
        self.assertIn(word, str(e.exception))

    def test_pass_is_allowed(self):
        self.exam(); p, b = self.make(); self.assertEqual((b["verdict"], b["commit"]), ("可以上线", SHA)); self.assertTrue(issue.allow(SHA[:12], self.to)[0]); self.assertTrue(p.endswith(".pdf"))

    def test_no_report_or_other_commit_is_blocked(self):
        self.assertFalse(issue.allow(SHA, self.to)[0]); self.exam(); self.make(); self.assertFalse(issue.allow("c" * 40, self.to)[0]); self.assertFalse(issue.allow("a", self.to)[0])

    def test_failed_and_untested_are_blocked(self):
        for r, v in (("不通过", "不能上线"), ("没验", "暂不能上线：证据不足")):
            self.exam(lambda L: row(L, "L-15").update(result=r)); _, b = self.make(); self.assertEqual(b["verdict"], v); self.assertFalse(issue.allow(SHA, self.to)[0])

    def test_old_standard_cannot_authorize_new_launch(self):
        self.exam()
        p, _ = self.make()
        book = self.get("issued/issued.json")
        book[0]["standard_version"] = "0.6.3"
        self.put("issued/issued.json", book)
        self.assertTrue(issue.verify(p)[0])
        self.assertFalse(issue.allow(SHA, self.to)[0])

    def test_change_to_coverage_requires_a_new_report(self):
        self.exam()
        self.make()
        self.exam(lambda L: row(L, "L-23")["coverage"][0].update(evidence="复查记录 2"))
        self.assertTrue(self.make()[1]["no"].endswith("-02"))
        self.exam(lambda L: row(L, "L-23")["daybreak"].pop())
        self.assertEqual(self.make()[1]["verdict"], "暂不能上线：证据不足")
        self.assertFalse(issue.allow(SHA, self.to)[0])

    def test_latest_report_wins(self):
        self.exam(); self.make(); self.exam(lambda L: row(L, "L-15").update(result="不通过")); _, b = self.make(); self.assertTrue(b["no"].endswith("-02")); self.assertFalse(issue.allow(SHA, self.to)[0]); self.assertEqual(len(self.get("issued/issued.json")), 2)

    def test_editing_results_does_not_help(self):
        self.exam(lambda L: row(L, "L-15").update(result="不通过")); self.put("launch-result.json", {"verdict": "可以上线"}); self.put("score.json", {"score": 100}); self.assertEqual(self.make()[1]["verdict"], "不能上线")

    def test_tampered_or_missing_pdf_is_blocked(self):
        self.exam(); p, _ = self.make(); self.assertTrue(issue.verify(p)[0]); os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
        with open(p, "ab") as f: f.write(b" ")
        self.assertFalse(issue.verify(p)[0]); self.assertFalse(issue.allow(SHA, self.to)[0]); os.remove(p); self.assertFalse(issue.allow(SHA, self.to)[0])

    def test_never_overwrites(self):
        self.exam(); p, _ = self.make(); self.assertFalse(os.stat(p).st_mode & stat.S_IWRITE); self.refuse("内容没有变化")
        os.remove(os.path.join(self.to, "issued.json")); self.refuse("不能覆盖")

    def test_exception_expires(self):
        until = (DAY + timedelta(days=30)).isoformat()
        self.exam(lambda L: row(L, "L-13").update(result="没验", evidence="", accepted_by={"who": "研发负责人", "reason": "没有压测环境", "until": until})); _, b = self.make()
        self.assertEqual((b["verdict"], b["until"]), ("有条件上线", until)); self.assertTrue(issue.allow(SHA, self.to, until)[0]); self.assertFalse(issue.allow(SHA, self.to, (DAY + timedelta(days=31)).isoformat())[0])

    def test_unfinished_review_is_refused_unless_already_failed(self):
        M = self.get("manual.json"); M["items"][0].update(result="", evidence=""); self.put("manual.json", M); self.exam(); self.refuse("缺少人工结论")
        self.exam(F=facts(on_release_branch=False)); _, b = self.make(); self.assertEqual(b["verdict"], "不能上线"); self.refuse("缺少人工结论", monthly=True)

    def test_old_standard_is_refused(self):
        CR = self.get("check-results.json"); CR["snapshot"]["script_version"] = "0.3"; self.put("check-results.json", CR); self.refuse("口径不同")

    def test_monthly_report_never_allows_release(self):
        _, b = self.make(monthly=True); self.assertEqual((b["kind"], b["verdict"]), ("月度", "100.0 分，优秀")); self.assertFalse(issue.allow(SHA, self.to)[0])

    def test_findings_are_checked_and_escaped(self):
        f = dict(title="<script>x</script>", certainty="已证实", saw="a", evidence="b", means="c", fix="d"); self.put("findings.json", [f]); p, _ = self.make()
        with open(p, encoding="utf-8") as h: t = h.read()
        self.assertNotIn("<script>", t); self.put("findings.json", [{**f, "fix": ""}]); self.refuse("怎么改"); self.put("findings.json", [{**f, "certainty": "大概"}]); self.refuse("合理怀疑"); self.put("findings.json", [f] * 6); self.refuse("最多")

    def page(self, **kw):
        p, _ = self.make(**kw); f = open(p, encoding="utf-8"); t = f.read(); f.close(); return t

    def test_report_is_complete(self):
        self.exam(lambda L: row(L, "L-15").update(result="不通过", evidence="退回后启动失败")); t = self.page(by="张某", audience="项目组")
        for s in ("报告编号", "张某", "项目组", "示例项目", SHA, "如果现在就发给客户", "先做这几件事", "没有覆盖的内容", "签收", issue.paper.E("退回后启动失败")): self.assertIn(s, t)
        for i in C["items"] + C["launch"]["items"]: self.assertIn(i["id"], t)
        x = X["items"]["L-15"]; [self.assertIn(x[k], t) for k in ("fact", "risk", "fix", "done")]; self.assertNotRegex(t, r"(src|href)='?\"?https?:")

    def test_unfinished_items_are_never_shown_as_passed(self):
        M = self.get("manual.json"); [i.update(result="", evidence="") for i in M["items"]]; self.put("manual.json", M); F = facts(on_release_branch=False); self.exam(F=F)
        L = self.get("launch.json"); [x.update(result="", evidence="") for x in L["items"] if "result" in x]; [p.update(result="") for x in L["items"] for p in x.get("parts", [])]; row(L, "L-22")["signer"] = ""; self.put("launch.json", L)
        R, e = issue.collect(self.out); self.assertEqual(e, []); self.assertEqual({v["result"] for v in R["status"].values()}, {"还没评"}); self.assertEqual({x["id"] for x in R["exam"] if x["result"] == "通过"}, {"L-20"})
        t = self.page(); self.assertIn("还有 100 条人工条目没评", t); self.assertNotIn("达标</span></td>", t)

    def test_evidence_is_rewritten_in_plain_words_only_for_print(self):
        f = issue.paper.plain
        self.assertEqual(f("main：审批数 0，必需检查 无，须经 PR 是"), "main：需要 0 人批准，没有必须通过的检查，改动要走 PR"); self.assertEqual(f("test：审批数 1，必需检查 构建、测试，须经 PR 否"), "test：需要 1 人批准，必须通过 构建、测试，可以不走 PR 直接推送")
        self.assertEqual(f("缺少 ['*.rdb', '*.aof']；{'Java': True, 'Python': False}"), "缺少 *.rdb、*.aof；Java 有、Python 没有"); self.assertEqual(f("普通一句话（共 3 个）。"), "普通一句话（共 3 个）。")

    def test_explanations_cover_every_key_item(self):
        want = {i["id"] for i in C["items"] if i["weight"] == 3} | {i["id"] for i in C["launch"]["items"]}; self.assertEqual(set(X["items"]), want); self.assertEqual(set(X["owners"]), {str(c["id"]) for c in C["categories"]})
        for i, x in X["items"].items(): self.assertEqual(sorted(k for k in x if x[k].strip()), ["done", "fact", "fix", "owner", "risk"], i)

    def test_review_record_is_required_and_printed(self):
        self.exam(); ok = self.get("review.json"); os.remove(os.path.join(self.out, "review.json")); self.refuse("review.json"); self.put("review.json", {**ok, "reviewers": [{"name": "甲", "conflict": "参与过开发"}]}); self.refuse("没有冲突的人复核")
        o = {"item": "L-15", "by": "项目组", "date": "2026-12-01", "reason": "我们演练过", "second": "乙", "second_conflict": "没有", "decision": "改判", "why": "补了记录", "decided": "2026-12-02"}
        self.put("review.json", {**ok, "objections": [{**o, "decision": ""}]}); self.refuse("还没有复核结果"); self.put("review.json", {**ok, "objections": [o]}); t = self.page()
        for s in ("甲", "我们演练过", "改判：补了记录", "10 个工作日"): self.assertIn(s, t)

    def test_cheating_voids_the_round(self):
        self.exam(); self.put("review.json", {**self.get("review.json"), "void": {"reason": "把答案写死在代码里", "evidence": "a.py:3"}}); p, b = self.make(); self.assertEqual(b["verdict"], "不能上线"); self.assertFalse(issue.allow(SHA, self.to)[0]); self.refuse("作废", monthly=True)

    def test_report_says_where_each_requirement_comes_from(self):
        self.exam(lambda L: row(L, "L-15").update(result="不通过", evidence="退回失败")); t = self.page(); self.assertIn("要求的依据", t); self.assertNotIn("网页版", t.split("评审范围和方法")[-2]); self.assertIn("第 8 章 发布工程", t); [self.assertNotIn(x["do"], t) for x in BANK["items"]]; self.assertIn("做法不公开", t)

    def test_command_line_exit_codes(self):
        self.exam(); self.make()
        with contextlib.redirect_stdout(io.StringIO()): self.assertEqual([issue.main(["--allow", s * 40, "--to", self.to]) for s in "ac"], [0, 1])

    @unittest.skipUnless(issue.browser(), "没有 Chrome 或 Edge")
    def test_real_pdf(self):
        self.exam(lambda L: row(L, "L-15").update(result="不通过")); p, _ = self.make(make=issue.to_pdf)
        with open(p, "rb") as f: b = f.read()
        self.assertTrue(b.startswith(b"%PDF-")); self.assertGreater(len(b), 20000)

if __name__ == "__main__": unittest.main()

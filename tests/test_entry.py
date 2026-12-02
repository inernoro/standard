"""一键入口与统一算分：同样的输入只出一个分数；脚本结论不能被人工改；缺结论不出分；“不适用”只按仓库事实。"""
import json, os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.join(HERE, "..", "tools")
sys.path.insert(0, TOOLS); sys.path.insert(0, HERE)
import score  # noqa: E402
from test_check import git, write, CONTROLLER_V1, CONTROLLER_V2, PRD_TEMPLATE  # noqa: E402

class Entry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(); r = cls.repo = os.path.join(cls.tmp, "svc")
        os.makedirs(r); git(r, "init", "-q", "-b", "main"); git(r, "config", "user.email", "t@example.com"); git(r, "config", "user.name", "t")
        write(r, {"src/OrdersController.cs": CONTROLLER_V1, ".github/pull_request_template.md": PRD_TEMPLATE}); git(r, "add", "-A"); git(r, "commit", "-q", "-m", "init", date="2026-10-05T10:00:00+08:00")
        write(r, {"src/OrdersController.cs": CONTROLLER_V2}); git(r, "add", "-A"); git(r, "commit", "-q", "-m", "feat", date="2026-11-12T10:00:00+08:00")
        cls.out = os.path.join(cls.tmp, "out")
        p = subprocess.run([sys.executable, os.path.join(TOOLS, "qr.py"), r, "--month", "2026-11", "--out", cls.out, "--no-fetch"], capture_output=True, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        cls.log = p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace"); cls.rc = p.returncode
        cls.C = json.load(open(os.path.join(TOOLS, "..", "standard", "criteria.json"), encoding="utf-8"))
        cls.CR = json.load(open(os.path.join(cls.out, "check-results.json"), encoding="utf-8"))
        cls.M = json.load(open(os.path.join(cls.out, "manual.json"), encoding="utf-8"))

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def fill(self, result="达标"):
        M = json.loads(json.dumps(self.M))
        for x in M["items"]: x["result"], x["evidence"] = result, "src/OrdersController.cs:1（测试填写）"
        return M

    def test_one_command_needs_only_the_repo_path(self):
        self.assertEqual(self.rc, 0, self.log)
        self.assertEqual(self.CR["snapshot"]["release_branch"], "main")
        self.assertTrue(self.M["items"])

    def test_every_item_is_covered_by_script_or_manual(self):
        ids = set(self.CR["results"]) | {x["id"] for x in self.M["items"]}
        self.assertEqual(ids, {it["id"] for it in self.C["items"]})

    def test_rulings_are_next_to_the_item(self):
        """评审填表时就能看到裁定：具体编号的列在那一条下面，管所有条目的放在开头。"""
        RU = self.C["rulings"]; self.assertEqual(len(self.M["rulings_for_all"]), sum(r.get("scope") == "全部条目" for r in RU)); self.assertTrue(any("反例" in x for x in self.M["rulings_for_all"]))
        got = {x["id"]: x["rulings"] for x in self.M["items"]}
        for i, v in got.items(): self.assertEqual(len(v), sum(i in r["items"] for r in RU), i)
        self.assertTrue(any("发布分支和开发分支一起看" in x for x in got["6-02"])); self.assertEqual(got["6-01"], [])

    def test_missing_manual_result_blocks_scoring(self):
        M = self.fill(); M["items"][0]["result"] = ""
        res, err = score.score(self.C, self.CR, M)
        self.assertIsNone(res); self.assertTrue(err)

    def test_script_verdict_cannot_be_overridden(self):
        fixed = next(i for i, r in self.CR["results"].items() if r["result"] == "未达标")
        M = self.fill(); M["items"].append({"id": fixed, "result": "达标", "evidence": "我觉得达标"})
        res, err = score.score(self.C, self.CR, M)
        self.assertIsNone(res); self.assertTrue(any(fixed in e for e in err))

    def test_not_applicable_only_from_repo_facts(self):
        res, err = score.score(self.C, self.CR, self.fill())
        self.assertFalse(err)
        na = {i for i, r in res["items"].items() if r["result"] == "不适用"}
        self.assertEqual(na, set(self.C["not_applicable"]["no_frontend"]) | set(self.C["not_applicable"]["single_trunk"]))

    def test_same_input_same_score(self):
        a, _ = score.score(self.C, self.CR, self.fill()); b, _ = score.score(self.C, self.CR, self.fill())
        self.assertEqual((a["score"], a["grade"]), (b["score"], b["grade"]))

    def test_score_uses_weights(self):
        W = {it["id"]: it["weight"] for it in self.C["items"]}; self.assertEqual(sum(W.values()), 200); self.assertEqual({W[i] for i in self.C["red_lines"]}, {3})
        key = next(x["id"] for x in self.M["items"] if W[x["id"]] == 3); base = next(x["id"] for x in self.M["items"] if W[x["id"]] == 1 and x["id"] not in self.C["not_applicable"]["no_frontend"]); got = []
        for miss in (key, base):
            M = self.fill(); next(x for x in M["items"] if x["id"] == miss)["result"] = "未达标"; res, _ = score.score(self.C, self.CR, M); got.append(res)
        self.assertEqual(got[0]["points"] + 2, got[1]["points"]); self.assertLess(got[0]["score"], got[1]["score"])
        self.assertEqual(got[0]["points_applicable"], sum(c["points_total"] for c in got[0]["categories"]))

    def test_red_line_caps_the_grade(self):
        res, _ = score.score(self.C, self.CR, self.fill())
        self.assertTrue(res["red_lines_failed"])          # 没有 GitHub：1-01、1-02 证据未提供，不能算红线达标
        self.assertIn(res["grade"], ("待改进", "不合格", "材料不足，不定级"))

if __name__ == "__main__":
    unittest.main()

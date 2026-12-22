"""上线版本缺少多轮审核或任何适用项，不能靠一条签字放行。"""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import copy
import os
import re
import unittest

from test_gate import C, SHA, facts, full, monthly, row, gate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Review(unittest.TestCase):
    def setUp(self):
        self.f = facts(repository="org/app", agreement="项目约定 A")
        self.sheet = full(self.f)
        self.review = row(self.sheet, "L-23")
        self.runs = self.review["daybreak"]
        self.coverage = self.review["coverage"]

    def verdict(self):
        v, e = gate.decide(C, monthly(), self.f, self.sheet)
        self.assertEqual(e, [])
        return v["verdict"]

    def test_coverage_matches_appendix(self):
        with open(os.path.join(ROOT, "appendix", "K-release-coverage.md"), encoding="utf-8") as f:
            ids = re.findall(r"^\| (K-\d+) \|", f.read(), re.M)
        self.assertEqual(ids, [f"K-{n:02d}" for n in range(1, 51)])
        self.assertEqual([c["id"] for c in self.coverage], ids)

    def test_round_integrity(self):
        self.assertEqual(self.verdict(), "可以上线")
        for k, v in (("run_id", self.runs[0]["run_id"]), ("status", "running"),
                     ("status", "failed"), ("status", "canceled"), ("commit", "b" * 40),
                     ("repository", "org/other"), ("scope", " "), ("evidence", ""),
                     ("reviewer", None), ("phase", "复核"), ("delta", "")):
            with self.subTest(field=k, value=v):
                old = self.runs[-1][k]
                self.runs[-1][k] = v
                self.assertEqual(self.verdict(), "暂不能上线：证据不足")
                self.runs[-1][k] = old
        self.runs.pop(1)
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")

    def test_more_rounds_need_new_review_at_latest_revision(self):
        self.runs[0]["commit"] = "c" * 40
        self.runs[1]["commit"] = "b" * 40
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")
        self.runs.insert(-1, dict(self.runs[1], run_id="extra", finished_at="2026-12-02T01:30:00+08:00", commit=SHA, evidence="复核-追加"))
        self.assertEqual(self.verdict(), "可以上线")

    def test_do_not_skip_retest_or_hide_open_blockers(self):
        for k in ("security_check", "business_check", "scope_evidence", "open_blockers"):
            old = self.review.pop(k)
            self.assertEqual(self.verdict(), "暂不能上线：证据不足")
            self.review[k] = old
        self.review["open_blockers"] = 1
        self.assertEqual(self.verdict(), "不能上线")

    def test_coverage_has_no_blanket_exemption(self):
        self.coverage[-1].update(result="不适用", objects=[], verified=[], evidence="无交易")
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")
        self.f["coverage_exclusions"] = {"K-50": "项目约定第 4 章无此业务"}
        self.assertEqual(self.verdict(), "可以上线")
        self.coverage[44].update(result="不适用", objects=[], verified=[])
        self.f["coverage_exclusions"]["K-45"] = "不想做"
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")

    def test_missing_or_failed_checks(self):
        self.coverage[1]["evidence"] = None
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")
        self.coverage[2]["result"] = "不通过"
        self.assertEqual(self.verdict(), "不能上线")
        self.coverage[2]["result"] = "通过"
        self.coverage[1]["evidence"] = "记录"
        self.coverage[-1] = copy.deepcopy(self.coverage[0])
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")
        self.coverage.pop()
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")

    def test_separate_checks_and_no_duplicate_reports(self):
        for field in ("security_result", "business_result"):
            self.review[field] = "不通过"
            self.assertEqual(self.verdict(), "不能上线")
            self.review[field] = "通过"
        self.runs[-1]["evidence"] = self.runs[-2]["evidence"] + " "
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")

    def test_scope_feature_wins_over_exclusion(self):
        self.f["features"] = {"money": True}
        self.f["coverage_exclusions"] = {"K-50": "无资金流"}
        self.coverage[-1].update(result="不适用", objects=[], verified=[])
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")

    def test_no_self_review_or_backwards_time(self):
        for key, value in [("finished_at", ""), ("finished_at", "2026-12-01T23:59:00+08:00"),
                           ("reviewer", self.review["implementer"])]:
            with self.subTest(field=key):
                old = self.runs[1][key]
                self.runs[1][key] = value
                self.assertEqual(self.verdict(), "暂不能上线：证据不足")
                self.runs[1][key] = old
        self.review["scope_result"] = "不通过"
        self.assertEqual(self.verdict(), "不能上线")

    def test_missing_or_duplicate_objects(self):
        c = self.coverage[28]
        c.update(objects=["db1", "db2", "db3"], verified=["db1", "db2"])
        v, _ = gate.decide(C, monthly(), self.f, self.sheet)
        self.assertIn("db3", v["wait"][0])
        c["verified"].append("db2")
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")
        c["verified"] = c["objects"][:]
        self.assertEqual(self.verdict(), "可以上线")
        c["reviewer"] = c["owner"]
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")

    def test_production_is_an_additional_step(self):
        item = self.coverage[-1]
        plan = item.pop("production_plan")
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")
        item["production_plan"] = plan
        self.assertEqual(self.verdict(), "可以上线")
        def check():
            return gate.release_review.judge(self.review, self.f, production=True)[0]
        self.assertEqual(check(), "没验")
        for c in self.coverage:
            if "production_plan" in c:
                c.update(production_result="通过", production_evidence="灰度核对单", production_verified=c["objects"])
        self.review["batch"] = "灰度一"
        self.assertIn("生产核验通过 28 项", gate.release_review.judge(self.review, self.f, production=True)[1])
        item["production_verified"] = []
        self.assertEqual(check(), "没验")
        item["production_verified"] = item["objects"]
        self.assertEqual(check(), "通过")
        item["production_result"] = "不通过"
        self.assertEqual(check(), "不通过")
        self.assertEqual(self.verdict(), "不能上线")

    def test_cli_checks_all_repositories_and_preserves_original(self):
        def call(*args):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                try:
                    return gate.release_review.main(list(map(str, args)))
                except SystemExit as exc:
                    return exc.code
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            def save(name, data):
                (base / name).write_text(json.dumps(data), encoding="utf-8")
            options = ("--commit", SHA, "--repository", "org/app")
            new = base / "new.json"
            self.assertEqual(call("--init", new, *options), 0)
            self.assertNotEqual(call("--init", new, *options), 0)
            self.assertNotEqual(call("--check", new, *options), 0)
            save("launch.json", self.sheet)
            self.assertEqual(call("--check", base / "launch.json", *options), 0)
            key = dict(repository="org/app", commit=SHA, record="launch.json", production_record="batch.json")
            manifest = dict(release_id="REL1", repositories=[key])
            save("list.json", manifest)
            cmd = ("--manifest", base / "list.json")
            self.assertEqual(call(*cmd), 0)
            self.assertNotEqual(call(*cmd, "--production"), 0)
            self.review["batch"] = "首批"
            for c in self.coverage:
                if "production_plan" in c:
                    c.update(production_result="通过", production_verified=c["objects"], production_evidence="生效记录")
            save("batch.json", self.sheet)
            self.assertEqual(call(*cmd, "--production"), 0)
            self.review["coverage"][0]["evidence"] = "替换了原结论"
            save("batch.json", self.sheet)
            self.assertNotEqual(call(*cmd, "--production"), 0)
            manifest["repositories"].append(dict(key, repository="org/api", record="absent.json"))
            save("list.json", manifest)
            self.assertNotEqual(call(*cmd), 0)
            save("absent.json", self.sheet)
            self.assertNotEqual(call(*cmd), 0)
            for r in self.runs:
                r.update(repository="org/api", run_id="api-" + r["run_id"], evidence="api-" + r["evidence"])
            save("absent.json", self.sheet)
            self.assertEqual(call(*cmd), 0)

    def test_no_alternate_pass_from_snapshot(self):
        self.f["not_applicable"]["L-23"] = "跳过"
        self.f["script"]["L-23"] = {"result": "通过", "evidence": "流水线填入"}
        self.runs.clear()
        self.assertEqual(self.verdict(), "暂不能上线：证据不足")


if __name__ == "__main__":
    unittest.main()

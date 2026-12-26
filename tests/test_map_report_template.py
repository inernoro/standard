"""MAP 设计规范评审报告模板与月底各类模板定期评测守卫测试。"""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TPL_DIR = os.path.join(ROOT, "templates", "map-review-report")
sys.path.insert(0, TPL_DIR)
import evaluate_templates  # noqa: E402
import render_map_report  # noqa: E402


class MapReportTemplateTest(unittest.TestCase):
    def test_arch_example_renders_and_passes_map_v6_guard(self):
        ex_path = os.path.join(TPL_DIR, "examples", "arch-review.example.json")
        with open(ex_path, encoding="utf-8") as f:
            payload = json.load(f)
        html_out = render_map_report.render_report(payload)
        self.assertEqual(render_map_report.check_design_html(html_out), [])
        self.assertIn('id="finding-I-01"', html_out)
        self.assertIn("一句话：", html_out)

    def test_design_guard_catches_violations(self):
        ex_path = os.path.join(TPL_DIR, "examples", "arch-review.example.json")
        with open(ex_path, encoding="utf-8") as f:
            payload = json.load(f)
        html_out = render_map_report.render_report(payload)
        bad = html_out.replace("sessionStorage", "localStorage").replace("</main>", '<div style="color:#ff00aa">右键</div></main>')
        errs = render_map_report.check_design_html(bad)
        joined = "\n".join(errs)
        self.assertIn("R-02", joined)
        self.assertIn("R-27", joined)
        self.assertIn("MAP-HOSTING", joined)

    def test_monthly_evaluator_generates_valid_report(self):
        tmp = tempfile.mkdtemp()
        try:
            rc = evaluate_templates.main(["--month", "2026-12", "--out-dir", tmp])
            self.assertEqual(rc, 0)
            html_file = os.path.join(tmp, "monthly-template-eval-2026-12.html")
            json_file = os.path.join(tmp, "monthly-template-eval-2026-12.json")
            self.assertTrue(os.path.exists(html_file))
            self.assertTrue(os.path.exists(json_file))
            with open(html_file, encoding="utf-8") as f:
                self.assertEqual(render_map_report.check_design_html(f.read()), [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

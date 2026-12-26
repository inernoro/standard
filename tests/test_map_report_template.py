"""MAP 统一风格审查报告模板、MECE 审查体系同步与月底模板巡检守卫测试。"""
import json
import os
import re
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
    def test_review_architecture_mece_exists_and_synced(self):
        arch_path = os.path.join(ROOT, "REVIEW-ARCHITECTURE.md")
        skill_arch = os.path.join(ROOT, "skills", "delivery-quality-review", "references", "review-architecture.md")
        playbook_path = os.path.join(TPL_DIR, "PLAYBOOK.md")
        skill_playbook = os.path.join(ROOT, "skills", "delivery-quality-review", "references", "playbook-deep-review.md")
        self.assertTrue(os.path.exists(arch_path))
        self.assertTrue(os.path.exists(skill_arch))
        self.assertTrue(os.path.exists(playbook_path))
        self.assertTrue(os.path.exists(skill_playbook))
        with open(arch_path, encoding="utf-8") as f:
            txt = f.read()
        for code in ("R1", "R2", "R3", "R4", "R5", "R6"):
            self.assertIn(code, txt)
        self.assertIn("两码事", txt)

    def test_arch_example_renders_and_passes_map_v6_guard(self):
        ex_path = os.path.join(TPL_DIR, "examples", "arch-review.example.json")
        with open(ex_path, encoding="utf-8") as f:
            payload = json.load(f)
        html_out = render_map_report.render_report(payload)
        self.assertEqual(render_map_report.check_design_html(html_out), [])
        self.assertIn('id="finding-I-01"', html_out)
        self.assertIn('id="review-scope-strip"', html_out)
        self.assertIn("一句话：", html_out)
        self.assertIn("align-items: stretch;", html_out)

    def test_nested_inline_tags_do_not_leak_escaped_html(self):
        s = render_map_report.rich_inline("<strong>启用 <code>DIRECTORY</code> 与 <code>pnpm</code> 守卫</strong>")
        self.assertEqual(s, "<strong>启用 <code>DIRECTORY</code> 与 <code>pnpm</code> 守卫</strong>")
        self.assertNotIn("&lt;code&gt;", s)

    def test_zero_count_filters_are_pruned_and_counts_computed(self):
        ex_path = os.path.join(TPL_DIR, "examples", "arch-review.example.json")
        with open(ex_path, encoding="utf-8") as f:
            payload = json.load(f)
        payload["sections"][1]["blocks"][0]["items"].append({
            "id": "I-02",
            "severity": "medium",
            "title": "第二项中危问题",
            "evidence": "<code>src/demo.py:1</code>",
            "scenario": "测试",
            "impact": "测试",
            "fix": "测试",
        })
        payload["sections"][1]["blocks"][0]["filters"] = [
            {"id": "all", "label": "全部"},
            {"id": "critical", "label": "致命"},
            {"id": "high", "label": "高危"},
            {"id": "medium", "label": "中危"},
        ]
        html_out = render_map_report.render_report(payload)
        self.assertNotIn('data-finding-filter="critical"', html_out)
        self.assertNotIn("(0)", html_out)
        self.assertIn("全部 (2)", html_out)
        self.assertIn("高危 (1)", html_out)
        self.assertIn("中危 (1)", html_out)

    def test_design_guard_catches_violations_including_sticky_regression(self):
        ex_path = os.path.join(TPL_DIR, "examples", "arch-review.example.json")
        with open(ex_path, encoding="utf-8") as f:
            payload = json.load(f)
        html_out = render_map_report.render_report(payload)
        bad = (
            html_out.replace("align-items: stretch;", "align-items: start;")
            .replace("</main>", '<div style="color:#ff00aa">右键 &lt;code&gt;leak&lt;/code&gt; &amp;gt;64</div></main>')
            .replace("</script>", "window.print(); localStorage.getItem('x');\n</script>")
        )
        errs = render_map_report.check_design_html(bad)
        joined = "\n".join(errs)
        self.assertIn("R-02", joined)
        self.assertIn("R-27", joined)
        self.assertIn("RENDER", joined)
        self.assertIn("二次转义 HTML 实体", joined)
        self.assertIn("LAYOUT-STICKY", joined)
        self.assertIn("MAP-SANDBOX", joined)
        self.assertIn("MAP-HOSTING", joined)

    def test_monthly_evaluator_uses_mechanical_gates_not_fake_standard_score(self):
        tmp = tempfile.mkdtemp()
        try:
            rc = evaluate_templates.main(["--month", "2026-12", "--out-dir", tmp])
            self.assertEqual(rc, 0)
            html_file = os.path.join(tmp, "monthly-template-eval-2026-12.html")
            json_file = os.path.join(tmp, "monthly-template-eval-2026-12.json")
            self.assertTrue(os.path.exists(html_file))
            self.assertTrue(os.path.exists(json_file))
            with open(json_file, encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data.get("review_code"), "META")
            sec3 = data["sections"][2]["blocks"][0]
            self.assertEqual(sec3.get("kind"), "callout", "仓库全部机械门禁应保持 100% 通过零待修项")
            with open(html_file, encoding="utf-8") as f:
                content = f.read()
                self.assertEqual(render_map_report.check_design_html(content), [])
                self.assertFalse(re.search(r"&lt;code&gt;", content))
                self.assertNotIn("综合均分", content)
                self.assertNotIn("/ 100（优秀）", content)
                self.assertIn("两码事", content)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

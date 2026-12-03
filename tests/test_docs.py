"""文档和数据保持一致：每一条都有做法，编号和链接都有效，版本号到处一样。"""
import glob, json, os, re, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sys.path.insert(0, os.path.join(ROOT, "tools"))
import check  # noqa: E402

def text(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read()
C, S = json.loads(text("standard", "criteria.json")), json.loads(text("standard", "scenarios.json")); G = C["launch"]
MD = sorted(glob.glob(os.path.join(ROOT, "*.md")) + glob.glob(os.path.join(ROOT, "handbook", "*.md")) + glob.glob(os.path.join(ROOT, "appendix", "*.md")) + glob.glob(os.path.join(ROOT, "skills", "**", "*.md"), recursive=True))
rel = lambda p: os.path.relpath(p, ROOT)

class Docs(unittest.TestCase):
    def test_every_item_has_guidance_in_its_chapter(self):
        for it in C["items"]:
            ch = text(*os.path.split(os.path.relpath(glob.glob(os.path.join(ROOT, "handbook", f"{it['category']:02d}-*.md"))[0], ROOT))); h = f"### {it['id']} {it['question']}\n"
            self.assertEqual(ch.count(h), 1, f"教材缺少或标题不一致：{it['id']}")
            body = ch.split(h)[1].split("\n#")[0]
            for k in ("**怎么做**", "**怎么证明**", "**容易错在**"): self.assertIn(k, body, it["id"])

    def test_every_launch_item_is_in_chapter_11(self):
        ch = text("handbook", "11-launch-exam.md")
        for it in G["items"]: self.assertIn(it["id"], ch)

    def test_required_assumptions_match_appendix_b(self):
        b = text("appendix", "B-assumptions.md"); self.assertEqual(re.findall(r"^### (A-\d\d) (.+)$", b, re.M), list(G["required_assumptions"].items()))

    def test_weights(self):
        n = {w: sum(i["weight"] == w for i in C["items"]) for w in (3, 2, 1)}; self.assertEqual(n, {3: 20, 2: 60, 1: 20})

    def test_ids_are_unique_and_references_exist(self):
        ids = [i["id"] for i in C["items"]] + [i["id"] for i in G["items"]] + [x["id"] for x in S["items"]] + list(G["required_assumptions"]) + re.findall(r"^### ([CDU]-\d\d) ", text("appendix", "C-fallbacks.md") + text("appendix", "D-incidents.md") + text("appendix", "J-experience.md"), re.M)
        self.assertEqual(len(ids), len(set(ids)))
        for p in MD:
            if os.path.basename(p) == "CHANGELOG.md": continue       # 变更记录会提到旧编号
            for ref in re.findall(r"(?<![\w-])([LSACDU]-\d\d)(?![\w-])", text(rel(p))): self.assertIn(ref, ids, f"{rel(p)} 引用了不存在的编号")

    def test_quickstart_is_one_sentence(self):
        # 人只贴一句话，其余步骤在 QUICKSTART.md；技能包里的副本不带首页专用的部分
        top = text("README.md").split("## 快速开始\n")[1].split("\n## ")[0]; block = re.findall(r"```\n(.*?)\n```", top, re.S)
        self.assertEqual(len(block), 1); self.assertNotIn("\n", block[0]); self.assertIn("QUICKSTART.md", block[0])
        copy = text("skills/delivery-quality-review/references/standard.md"); self.assertNotIn("## 快速开始", copy); self.assertNotIn("repo-only", copy); self.assertIn("## 核心价值观", copy)

    def test_contrast_numbers_in_appendix_j_are_computed(self):
        # 附录 J 写的对比度按 WCAG 2.2 的公式重算一遍，数字对得上，并且达到它自己写的要求
        def light(h): return sum(k * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for k, x in zip((0.2126, 0.7152, 0.0722), (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))))
        def ratio(a, b): hi, lo = sorted((light(a), light(b)), reverse=True); return (hi + 0.05) / (lo + 0.05)
        j = text("appendix", "J-experience.md"); rows = re.findall(r"^\| (.+?) \| `(#[0-9A-F]{6})` \| ([\d.]+) \| ([\d.]+) \|$", j, re.M); self.assertEqual(len(rows), 7)
        for name, color, white, grey in rows:
            for bg, want in (("#FFFFFF", white), ("#F5F6F8", grey)):
                self.assertEqual(f"{ratio(color, bg):.2f}", want, name); self.assertGreaterEqual(float(want), 3 if "边框" in name else 4.5, name)
        for color, want in (("#999999", "2.85"), ("#FF9900", "2.14")): self.assertIn(f"{color}`", j); self.assertIn(f"{want}:1", j); self.assertEqual(f"{ratio(color, '#FFFFFF'):.2f}", want)

    def test_links_work(self):
        for p in MD:
            for link in re.findall(r"\]\(([^)\s]+)\)", text(rel(p))):
                if link.startswith(("http", "#", "mailto")): continue
                self.assertTrue(os.path.exists(os.path.join(os.path.dirname(p), link.split("#")[0])), f"{rel(p)} 的链接打不开：{link}")

    def test_version_is_the_same_everywhere(self):
        v = C["version"]; self.assertEqual(check.VERSION, v)
        r = text("README.md"); self.assertTrue(r.startswith(f"# 研发质量审查标准 v{v}\n")); self.assertIn(f"当前版本 v{v}", r); self.assertIn(f"\n| v{v} |", r)
        self.assertEqual(re.search(r"^## v([\d.]+)", text("CHANGELOG.md"), re.M).group(1), v)

    def test_licenses(self):
        """首页写的许可证要和许可证文件对得上，技能包单独复制时也要带着。"""
        for d in ("", os.path.join("skills", "delivery-quality-review")):
            self.assertTrue(text(d, "LICENSE").startswith("Attribution 4.0 International")); self.assertTrue(text(d, "LICENSE-MIT").startswith("MIT License"))
        self.assertNotIn("[fullname]", text("LICENSE-MIT")); r = text("README.md")
        self.assertIn("[CC BY 4.0](LICENSE)", r); self.assertIn("[MIT](LICENSE-MIT)", r)

    def test_quoting_examples_use_current_version(self):
        r, v = text("README.md"), C["version"]
        for s in (f"按《研发质量审查标准》v{v} 评审", f"--branch v{v} --depth", f"改编自《研发质量审查标准》v{v}，"): self.assertIn(s, r)

    def test_values_on_home_page_match_full_text(self):
        full = re.findall(r"^\| \S+ \| (\d+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$", text("VALUES.md"), re.M); home = re.findall(r"^\| [^|]* \| (\d+) \| \*\*(.+?)\*\* \| ([^|]+) \| ([^|]+) \|$", text("README.md"), re.M)
        self.assertEqual((len(full), len(home)), (12, 12)); self.assertNotIn("@", text("VALUES.md"))
        for (n, title, ask, say), (m, key, ask2, short) in zip(full, home): self.assertEqual((n, ask, say), (m, ask2, short)); self.assertIn(key, title); self.assertIn(f"#### {n}．{title}\n", text("VALUES.md"))
        self.assertEqual([n for n, *_ in full], [str(x) for x in range(1, 13)]); self.assertEqual(re.findall(r"^### ([立查判改])：", text("VALUES.md"), re.M), list("立查判改"))

    def test_counts_in_text(self):
        r = text("README.md"); self.assertIn(f"{len(G['items'])} 个必考项", r); self.assertIn(f"{len(S['items'])} 个场景", r)
        self.assertIn(f"抽 {G['draw']['severe']} 个严重的、{G['draw']['normal']} 个一般的，再从**不公开的独立题库**抽 {G['draw']['private']} 个，一共 {sum(G['draw'].values())} 个", r)
        self.assertIn(f"随机抽 {sum(G['draw'].values())} 个", next(i for i in G["items"] if i["id"] == "L-11")["pass"])

    def test_rulings_are_usable(self):
        """裁定表：编号存在，情况不重复，每一条都说清楚怎么判、管哪些条目。"""
        ids = {i["id"] for i in C["items"] + G["items"]}; RU = C["rulings"]; self.assertEqual(len(RU), len({r["when"] for r in RU}))
        for r in RU:
            self.assertTrue(r["then"] and (r["items"] or r.get("scope")), r["when"]); self.assertLessEqual(set(r["items"]), ids, r["when"]); self.assertNotIn("|", r["when"] + r["then"])
            self.assertFalse(r["items"] and r.get("scope"), "有具体编号的，范围由脚本生成：" + r["when"])
        r = text("README.md").split("<!-- rulings:start -->")[1].split("<!-- rulings:end -->")[0]; self.assertEqual(r.count("\n| "), len(RU) + 1)

    def test_quoted_lines_do_not_run_together(self):
        """引用块里连续两行会被显示成一行（首页开头曾因此挤成一团）。"""
        for p in MD:
            if "templates" in p: continue
            L = text(rel(p)).split("\n")
            for a, b in zip(L, L[1:]): self.assertFalse(a.startswith("> ") and b.startswith("> "), f"{rel(p)}：{a[:40]}")
            for a, b in zip(L, L[1:]): self.assertFalse(b.startswith("   **") and a.strip(), f"{rel(p)}：{b[:40]}")

if __name__ == "__main__":
    unittest.main()

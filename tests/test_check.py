"""公共检查脚本的回归测试：python -m unittest discover -s tests
每个用例都对应一个真实出过的问题（inernoro/standard#1 等），旧脚本跑这些用例会失败。只用标准库和 git。"""
import json, os, subprocess, sys, tempfile, unittest, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import check  # noqa: E402

PRD_TEMPLATE = """## 摘要
<!-- 1-3 句：本 PR 解决什么问题、用什么方案。 -->

## 改动 diff
- `路径或模块`：变更说明

## 测试
- [ ] 单元 / 集成测试通过

## 风险与已知边界
- 无
"""

CONTROLLER_V1 = """using Microsoft.AspNetCore.Mvc;
namespace Shop.Api;
[ApiController]
[Route("api/orders")]
public class OrdersController : ControllerBase
{
    [HttpGet("{id}")]
    public IActionResult GetById(long id)
    {
        return Ok(id);
    }

    [HttpGet("list")]
    public IActionResult List(int page, int size)
    {
        return Ok(page);
    }

    [HttpGet("export")]
    public IActionResult Export()
    {
        return Ok();
    }
}
"""
CONTROLLER_V2 = CONTROLLER_V1.replace("return Ok(id);", "var x = id + 1;\n        return Ok(x);").replace("return Ok(page);", "var p = page;\n        return Ok(p);").replace("return Ok();", "var all = 1;\n        return Ok(all);")
SERVICE_V1 = """namespace Shop.Core;
public class PayService
{
    public async Task Settle(long orderId)
    {
        using var tx = await _db.Database.BeginTransactionAsync();
        await _client.PostAsync("/pay", null);
        await tx.CommitAsync();
    }
}
"""
SERVICE_V2 = SERVICE_V1.replace('await _client.PostAsync("/pay", null);', 'await _client.PostAsync("/pay/v2", null);')
PROGRAM_V1 = """var app = WebApplication.Create();
app.MapGet("/items/{id}", (long id) => id);
app.Run();
"""
PROGRAM_V2 = PROGRAM_V1.replace("(long id) => id", "(long id) => id * 2")
MIG_V1 = """public partial class Init : Migration { protected override void Up(MigrationBuilder b) { b.CreateTable("orders"); } }\n"""
MIG_V2 = MIG_V1.replace('"orders"', '"orders2"')


def git(repo, *a, date=None):
    env = dict(os.environ)
    if date: env.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
    subprocess.run(["git", "-C", repo, *a], check=True, capture_output=True, env=env)


def write(repo, files):
    for p, s in files.items():
        f = os.path.join(repo, p); os.makedirs(os.path.dirname(f), exist_ok=True)
        open(f, "w", encoding="utf-8", newline="\n").write(s)


class CSharpRepo(unittest.TestCase):
    """一个没有 GitHub、没有 CI 的 C# 仓库：脚本必须给出样本、不能因为缺数据判达标。"""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(); r = cls.repo = os.path.join(cls.tmp, "shop")
        os.makedirs(r); git(r, "init", "-q", "-b", "main"); git(r, "config", "user.email", "t@example.com"); git(r, "config", "user.name", "t")
        write(r, {"src/Api/OrdersController.cs": CONTROLLER_V1, "src/Core/PayService.cs": SERVICE_V1, "src/Api/Program.cs": PROGRAM_V1,
                  "src/Data/Migrations/20261001_Init.cs": MIG_V1, "src/Data/Migrations/20261001_Init.Designer.cs": "// generated\n",
                  "src/Data/Migrations/ShopModelSnapshot.cs": "// snapshot\n", ".github/pull_request_template.md": PRD_TEMPLATE,
                  "src/Api/Shop.Api.csproj": '<Project><ItemGroup><PackageReference Include="Serilog" Version="3.1.1" /></ItemGroup></Project>\n',
                  ".editorconfig": "root = true\n[*.cs]\ndotnet_diagnostic.CA2000.severity = warning\n", ".gitignore": "*.rdb\n*.aof\n*.hprof\n*.jfr\n*.log\nbin/\nobj/\n"})
        git(r, "add", "-A"); git(r, "commit", "-q", "-m", "init", date="2026-10-20T10:00:00+08:00")
        # the November change arrives through a merge commit (main's first-parent history only shows the merge)
        git(r, "checkout", "-q", "-b", "feat")
        write(r, {"src/Api/OrdersController.cs": CONTROLLER_V2, "src/Core/PayService.cs": SERVICE_V2, "src/Api/Program.cs": PROGRAM_V2, "src/Data/Migrations/20261001_Init.cs": MIG_V2})
        git(r, "add", "-A"); git(r, "commit", "-q", "-m", "feat: change orders", date="2026-11-09T10:00:00+08:00")
        git(r, "checkout", "-q", "main"); write(r, {"README.md": "shop\n"}); git(r, "add", "-A"); git(r, "commit", "-q", "-m", "docs", date="2026-11-09T12:00:00+08:00")
        git(r, "merge", "-q", "--no-ff", "-m", "Merge feat", "feat", date="2026-11-10T10:00:00+08:00")
        snap = os.path.join(cls.tmp, "snap.json")
        json.dump({"repo_path": r, "github": "", "release_branch": "main", "dev_branch": "test", "mode": "month", "month": "2026-11"}, open(snap, "w"))
        cls.R = check.main(snap, os.path.join(cls.tmp, "out")).R

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_pr_template_with_summary_diff_tests_passes(self):          # issue #1：“摘要、改动 diff、测试”被判缺少目的
        self.assertEqual(self.R["1-06"]["result"], "达标")

    def test_csharp_counts_in_file_size(self):                          # issue #1：8-05 忽略 .cs
        self.assertIn("C#", self.R["8-05"]["evidence"]); self.assertEqual(self.R["8-05"]["result"], "达标")

    def test_ef_core_migration_edit_is_caught(self):                    # issue #1：C# 迁移被忽略、0 个迁移判达标
        self.assertEqual(self.R["3-05"]["result"], "未达标"); self.assertIn("EF Core", self.R["3-05"]["evidence"])
        self.assertTrue(all("Designer" not in x and "ModelSnapshot" not in x for x in self.R["3-05"]["detail"]))

    def test_csharp_samples_have_file_and_line(self):                   # issue #1：5-04、7-07、7-12 只看 Java；且改动经由合并提交进入主线
        for i in ("7-07", "7-12", "5-04"):
            d = self.R[i].get("detail") or []
            self.assertTrue(d, i); self.assertTrue(all(x["file"] and x["line"] > 0 for x in d), i)
        self.assertIn("Settle", [x["name"] for x in self.R["7-07"]["detail"]])
        names12 = [x["name"] for x in self.R["7-12"]["detail"]]; self.assertIn("List", names12); self.assertIn("Export", names12)
        files04 = [x["file"] for x in self.R["5-04"]["detail"]]; self.assertIn("src/Api/Program.cs", files04)   # Minimal API

    def test_missing_github_is_not_a_pass(self):                        # 直接评审没有 GitHub 的仓库
        for i in ("1-01", "1-02", "1-04", "1-07", "1-08", "1-09", "9-06", "10-02"):
            self.assertEqual(self.R[i]["result"], "证据未提供", i)

    def test_no_ci_is_not_a_pass(self):                                 # 没有任何 CI 工作流时不能判达标
        for i in ("3-01", "5-10"): self.assertNotEqual(self.R[i]["result"], "达标", i)

    def test_missing_dev_branch_falls_back_to_single_trunk(self):       # 快照写了 test 分支但仓库没有
        self.assertEqual(self.R["3-04"]["result"], "不适用")

    def test_nuget_and_editorconfig(self):
        self.assertEqual(self.R["5-09"]["result"], "达标"); self.assertEqual(self.R["8-01"]["result"], "达标")

    def test_every_item_reported(self):
        want = {"1-01", "1-02", "1-04", "1-05", "1-06", "1-07", "1-08", "1-09", "3-01", "3-04", "3-05", "5-02", "5-04", "5-09", "5-10", "7-07", "7-12", "8-01", "8-05", "9-06", "10-02"}
        self.assertEqual(want - set(self.R), set())


class EmptySample(unittest.TestCase):
    """当月一个合并 PR 都没有：旧脚本把 0 ≥ 0 判成达标。"""
    def test_empty_pr_sample_never_passes(self):
        c = check.Ctx({"repo_path": ".", "github": "o/r", "release_branch": "main", "dev_branch": "test", "tickets": [{"type": "regex", "pattern": "#\\d+"}]})
        c.label = "评审月 2026-11"; c.DEV = "test"; c.devnote = ""
        check.pr_checks(c, [])
        for i in ("1-07", "1-08", "1-09", "3-04", "9-06", "10-02"):
            self.assertNotEqual(c.R[i]["result"], "达标", i); self.assertEqual(c.R[i].get("reason"), "无样本", i)


class Tickets(unittest.TestCase):
    def _c(self, tickets):
        c = check.Ctx({"repo_path": ".", "github": "o/r", "release_branch": "main", "dev_branch": "", "tickets": tickets}); c.label = "x"; c.DEV = ""; c.devnote = ""; return c
    def _pr(self, n, title, body=""):
        return {"number": n, "title": title, "body": body, "mergedAt": "2026-11-02T00:00:00Z", "headRefName": "f", "author": {"login": "a"}, "labels": [], "additions": 1, "deletions": 1, "files": [], "reviews": [], "_base": "main"}

    def test_any_declared_way_counts(self):                              # issue #1：只配一种工单正则会漏
        prs = [self._pr(1, "fix: a", "见 https://tracker.example.com/B-1"), self._pr(2, "fix: b"), self._pr(3, "工单 12 修复")]
        c = self._c([{"type": "regex", "pattern": "工单\\s*\\d+"}, {"type": "link", "pattern": "https://tracker.example.com/"}, {"type": "commit", "pattern": "fixes #\\d+"}])
        check.pr_checks(c, prs, commits_of=lambda x: ["fixes #9"] if x["number"] == 2 else [])
        self.assertEqual(c.R["1-07"]["result"], "达标")

    def test_no_declared_way_is_missing_evidence(self):
        c = self._c([]); check.pr_checks(c, [self._pr(1, "x")])
        self.assertEqual(c.R["1-07"]["result"], "证据未提供")


class Sampling(unittest.TestCase):
    def test_class_level_mapping_is_not_an_endpoint(self):              # 回归：类上的 @RequestMapping 被当成接口
        body = '@RestController\n@RequestMapping("/api/orders")\npublic class OrderController {\n    public OrderController(Svc s) {}\n    @GetMapping("/{id}")\n    public Order get(@PathVariable long id) { return null; }\n}\n'
        names = [s[2] for s in check.spans(body, check.ADAPTERS[0])]
        self.assertEqual(names, ["get"])

    def test_list_keyword_does_not_match_web_page_names(self):          # 回归：“UpdatePage”被当成列表接口
        import re
        self.assertIsNone(re.search(check.LISTY, "UpdatePage", re.I))
        self.assertIsNotNone(re.search(check.LISTY, "ListPages", re.I))
        self.assertIsNotNone(re.search(check.LISTY, '[HttpGet("orders/export")]', re.I))


class AntiCramming(unittest.TestCase):
    """考前突击：评审月最后几天才补上的配置，本期不计分，并列为临时整改迹象。"""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(); r = os.path.join(cls.tmp, "app")
        os.makedirs(r); git(r, "init", "-q", "-b", "main"); git(r, "config", "user.email", "t@example.com"); git(r, "config", "user.name", "t")
        write(r, {"src/Api/OrdersController.cs": CONTROLLER_V1}); git(r, "add", "-A"); git(r, "commit", "-q", "-m", "init", date="2026-10-05T10:00:00+08:00")
        write(r, {"src/Api/OrdersController.cs": CONTROLLER_V2}); git(r, "add", "-A"); git(r, "commit", "-q", "-m", "feat", date="2026-11-12T10:00:00+08:00")
        write(r, {".github/pull_request_template.md": PRD_TEMPLATE, ".editorconfig": "root = true\n"}); git(r, "add", "-A"); git(r, "commit", "-q", "-m", "chore: add rules", date="2026-11-29T10:00:00+08:00")
        snap = os.path.join(cls.tmp, "snap.json")
        json.dump({"repo_path": r, "github": "", "release_branch": "main", "mode": "month", "month": "2026-11"}, open(snap, "w"))
        cls.c = check.main(snap, os.path.join(cls.tmp, "out"))

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_config_added_at_month_end_does_not_count(self):
        for i in ("1-06", "8-01"):
            self.assertEqual(self.c.R[i]["result"], "未达标", i); self.assertTrue(self.c.R[i]["reason"].startswith("期内整改"), i)

    def test_late_changes_are_flagged(self):
        flagged = " ".join(self.c.S["late_changes"])
        self.assertIn("pull_request_template", flagged); self.assertIn(".editorconfig", flagged)

    def test_sampling_is_seeded_by_the_snapshot(self):
        items = [{"file": f"f{i}.cs", "line": i} for i in range(40)]
        a = check.seeded(self.c, items); b = check.seeded(self.c, items)
        self.assertEqual(a, b)                                           # same snapshot → same sample
        self.assertNotEqual([x["line"] for x in a], [0, 1, 2, 3, 4])     # not simply the first or latest ones
        other = type("C", (), {"SHA": "0" * 40})()
        self.assertNotEqual(a, check.seeded(other, items))               # another snapshot → another sample


class TemplateWords(unittest.TestCase):
    def test_variants(self):
        self.assertEqual(check.judge_pr_template(PRD_TEMPLATE), [True, True, True])
        self.assertEqual(check.judge_pr_template("## Changes\n## Test plan\n")[0], False)


if __name__ == "__main__":
    unittest.main()

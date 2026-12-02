# 第 1 章 改代码有人把关

对应考核：1-01～1-10。其中 1-01、1-02 是红线。

## 为什么

一个人写、一个人合、没有检查拦着，错误几分钟就能进入正式版本。审查里最常见的事故链是：改动只有作者看过 → 测试没跑 → 合进主线 → 发布时才炸。第二个人和必须通过的检查，是成本最低的两道关。

## 最小做法

**1. 发布分支和开发分支都开分支规则**（GitHub → Settings → Rules → Rulesets，两条分支都要选中）：

- Require a pull request before merging：开启，Required approvals 设为 **1**，勾选 Dismiss stale approvals 和 Require approval of the most recent push。
- Require status checks to pass：开启，至少选中“构建”和“测试”两个作业。
- Block force pushes、Restrict deletions：开启。
- Bypass list：只放发布机器人账号，不放人。

**2. 汇总检查不把“跳过”当成通过**。如果用一个汇总作业做必需检查，写成这样：

```yaml
gate:
  needs: [build, test]
  if: always()
  runs-on: ubuntu-latest
  steps:
    - run: |
        echo '${{ toJSON(needs) }}' | jq -e 'all(.[]; .result == "success")'
```

**3. CODEOWNERS 覆盖高风险目录，并在分支规则里开启 Require review from Code Owners**：

```
# .github/CODEOWNERS
/db/migration/        @your-org/dba
/src/**/auth/         @your-org/security
/src/**/payment/      @your-org/finance-dev
```

**4. PR 模板**（`.github/pull_request_template.md`），至少三段：

```markdown
## 目的
<!-- 这个 PR 解决什么问题；关联的工单或需求编号 -->

## 改动范围
<!-- 改了哪些模块；有没有数据库、接口、配置变更 -->

## 自测证据
<!-- 跑了哪些测试、截图或日志；没测的写明原因 -->
```

**5. 习惯**：PR 改动尽量不超过 400 行；PR 标题或正文写上工单编号；开发分支修好的问题，用发布前检查比对后再发版（第 3 章）。

## 常见坑

- 只保护了发布分支，开发分支没规则：考核要求两条分支都满足。
- 规则里勾了必需检查，但检查作业带条件，经常被跳过：跳过不能算通过。
- 审批数设了 1，作者自己批准也能过：要开启“最新一次推送需要别人批准”。
- 月底才开规则：评审期内才生效的，本期不计分。

## 自查

```
gh api repos/<owner>/<repo>/rules/branches/main
gh api repos/<owner>/<repo>/rules/branches/test
```

看 `required_approving_review_count` 是否 ≥1、有没有 `required_status_checks`。

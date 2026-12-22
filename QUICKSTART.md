# 给 AI 的评审步骤

先按任务选入口。只有月度评审继续执行下文。

- **上线验收**按[交付评审技能](skills/delivery-quality-review/SKILL.md)和[附录 L](appendix/L-daybreak.md)执行。逐仓核对至少三轮独立完成的 Daybreak 审核和[附录 K](appendix/K-release-coverage.md)的 50 项记录。大考填 `launch.json` 中的 L-23，其余发布按规定用 `tools/release_review.py` 单独建表核验。月度分数不能替代上线验收。
- **线上问题追溯或险情复盘**按[线上问题追溯技能](skills/production-incident-trace/SKILL.md)还原生产版本、审核和决策证据，交付脱敏草稿，不执行下文的发帖步骤。

你的任务：评审**当前项目**上一个自然月的研发质量，把结果发成这个项目的一条 GitHub Issue。中途不要让人填表、选方案或配环境，只有第 6 步列出的三种情况才停下来找人。

## 1. 准备

把标准下载到系统临时目录，不要放进当前项目：

```
git clone --depth 1 https://github.com/inernoro/standard <临时目录>/standard
```

需要 Python 3、git 和已登录的 `gh`。在 Windows 上运行脚本前，设置环境变量 `PYTHONUTF8=1`。

下载后先把 `<临时目录>/standard/QUICKSTART.md` 从头读一遍，网页上读到的可能不全。再读 `<临时目录>/standard/skills/delivery-quality-review/SKILL.md` 的“必须遵守”和第 2 步。两页不一致时，以这一页为准。

## 2. 跑脚本

```
python <临时目录>/standard/tools/qr.py <当前项目路径> --out <临时目录>/result
```

大仓库要 3 分钟以上，中间没有输出是正常的。放到后台运行，等它结束再往下做；工具允许前台超时设到 15 分钟以上的，也可以前台运行。提示缺少快照信息时，不用问人，脚本已经按规则处理。

## 3. 判人工条目

按 SKILL.md 第 2 步逐条填 `<临时目录>/result/manual.json`，另外：

- 被审版本是 `check-results.json` 里 `snapshot` 的 `release_sha` 和 `dev_sha`。用 `git show <提交号>:<文件>` 和 `git grep <内容> <提交号>`，不要看工作区里没提交的改动。
- 判完以前，不要看这个项目里已有的“质量评审”Issue，免得被别人的结论影响。
- 原句有两种读法、脚本判错、查不动的，随手记下来，第 5 步要用。

## 4. 算分

```
python <临时目录>/standard/tools/score.py <临时目录>/result
```

提示“不能出分”，就照提示补齐再跑。

## 5. 发结果

在 `<临时目录>/result/report-draft.md` 上改两处，其余不动：

1. 填“最要紧的问题”，最多 5 个。每个写四段：看到了什么、证据、会造成什么后果、怎么改。让不写代码的人也能看懂。
2. 在最后加一节“对标准的意见”：哪一条、遇到了什么、建议怎么改。没有就写“没有”。再写一行：用的什么 AI 和模型，这个会话有没有改过这个项目的代码。

漏洞写清楚在哪个文件、怎么修，不写攻击步骤。

确认当前项目不是公开仓库，再发：

```
gh repo view --json visibility,nameWithOwner
gh issue create --title "质量评审 <评审月> <分数> 分（标准 v<版本>）" --body-file <临时目录>/result/report-draft.md
```

同一个月已经有别人发的，照样新发一条，不要改别人的。多几个人各评一遍，才看得出标准哪里没写清楚。

发完只告诉人四件事：分数、最要紧的 3 个问题、Issue 地址、这是草稿，不是正式报告，也不决定能不能上线。

## 6. 只有这三种情况找人

| 情况 | 怎么办 |
|---|---|
| `gh` 没登录，或者没有这个项目的权限 | 请人运行 `gh auth login`，登录后接着做 |
| 当前项目是公开仓库，不在 GitHub 上，或者关掉了 Issues | 不发。告诉人结果文件在哪里，请对方私下发给项目负责人 |
| 发现不用登录就能拿到客户数据、能动钱，或者密钥已经泄露 | 照常发完，并在回复的第一行提醒人：今天就告诉项目负责人 |

## 始终遵守

- 对当前项目唯一的写入，就是第 5 步那一条 Issue。
- 不访问生产环境，不拿线上接口做试验。

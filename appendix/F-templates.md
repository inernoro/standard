# 附录 F 可以直接复制的模板

每个模板都只留了必须填的内容。复制到项目仓库后，把“〔〕”里的内容换掉。

## F-01 项目约定

放在仓库根目录，文件名 `.quality-review.json`。完整字段见标准仓库的 `tools/snapshot.example.json`。开工时写第一版，业务规则或部署方式变了就改，改动走正常评审。

```json
{
 "release_branch": "main",
 "dev_branch": "test",
 "features": {"accounts": true, "money": true, "limited_stock": false, "external_partners": true, "database": true, "web_ui": true, "file_upload": false, "messages": true},
 "business_rules": [{"id": "R1", "rule": "同一张券只能核销一次"}],
 "core_journeys": [{"id": "J1", "name": "用户登录、下单、支付、看到订单"}],
 "target_load": "下单每秒 50 次，95% 的请求在 500 毫秒内返回",
 "assumptions": [{"id": "A-01", "if_broken": "所有接口默认要求登录，后台只绑定内部地址"}],
 "tickets": [{"type": "regex", "pattern": "BUG-[0-9]+"}],
 "test_exempt": [{"module": "shop-entity", "why": "只有数据对象，没有逻辑"}],
 "user_guide": "https://help.example.com/"
}
```

- `test_exempt`：只放数据定义、不需要测试的模块。没写的，按没有测试判（2-01）。
- `user_guide`：操作说明不在仓库时，写放在哪里（6-08）。

## F-02 需求和验收标准

```markdown
# 〔需求名〕（编号 〔R-xx〕）
- 给谁用、解决什么问题：
- 不做什么：
- 业务规则（新增或改变的，同步改项目约定）：

## 验收标准（开发前写好）
| 编号 | 给定 | 当 | 那么 |
|---|---|---|---|
| AC-1 | 券已经核销过 | 再次核销 | 拒绝，提示核销时间，账目不变 |

## 出错时怎么办
- 最可能出的 3 种错：
- 用户会看到什么：
- 怎么关掉这个功能：
```

## F-03 技术决定记录

```markdown
# 〔编号〕〔决定了什么〕
日期：　决定人：　状态：生效／被 〔编号〕 取代

- **背景**：遇到什么问题，有什么限制
- **考虑过的办法**：至少两个，各写好处和代价
- **选了哪个、为什么**：
- **依赖哪些假设**：（同步到项目约定 assumptions）
- **什么情况下要重新考虑**：
```

## F-04 上线单

```markdown
# 上线单 〔版本〕
- 提交号：　　放行报告编号（LAUNCH-…）和文件指纹：
- 改了什么，用户能感觉到什么：
- 数据库改动：　　上一版能在新结构上运行吗：
- 开始时间：　　操作人：　　核对人：

## 步骤
1.

## 上线后看什么（至少 30 分钟）
| 指标 | 上线前 | 出现什么情况就退回 |
|---|---|---|

## 退回步骤（预计 〔〕 分钟）
1.
```

## F-05 补救卡

```markdown
# 〔什么情况〕
- 怎么发现（告警名、现象）：
- 影响谁：
- 负责人：　　备份负责人：

## 止损（照着做，不用思考）
1. 打开 〔地址〕，点 〔按钮〕，或执行 〔命令〕
2. 看到 〔结果〕 说明生效

## 恢复
1.

## 确认恢复了
-

## 告诉谁、怎么说
-

最近一次演练：〔日期〕，用时 〔〕，改进了：
```

## F-06 事故复盘

```markdown
# 〔日期〕〔一句话说清发生了什么〕
- 影响：多少用户、多久、损失
- 级别：

| 时间 | 发生了什么 |
|---|---|
| | 开始出问题 |
| | 我们发现了 |
| | 止损 |
| | 完全恢复 |

- 直接原因：
- 更深的原因（可以改的机制）：
- 哪条假设不成立（附录 B）：
- 哪一层防线本来应该拦住（附录 C）：
- 同类写法搜索命令和结果：

| 改进 | 负责人 | 完成日期 | 怎么验证 | 完成了吗 |
|---|---|---|---|---|
| 新增会失败的自动检查（必填） | | | | |
```

## F-07 风险登记

每两周看一次，负责人更新。

```markdown
| 编号 | 可能发生什么 | 可能性（高中低） | 影响（高中低） | 现在靠什么兜住 | 提前信号 | 负责人 | 下次看的日期 |
|---|---|---|---|---|---|---|---|
```

## F-08 质量月报

```markdown
# 〔YYYY-MM〕
- 分数：〔〕（上月 〔〕），标准版本：
- 这个月补上的条目：
- 还没做到的关键条目（权重 3）：

| 指标 | 上上月 | 上月 | 本月 | 目标 |
|---|---|---|---|---|
| 发布次数／失败次数 | | | | |
| 上线后才发现的缺陷 | | | | |
| 同一原因再次发生 | | | | |
| 从发现到恢复的平均时间 | | | | |

- 下个月只做三件事（负责人、日期）：
```

## F-09 统一风格审查报告模板（MAP 设计规范 HTML）

适用于审查体系中的 **R2 架构审查**、**R3 专项安全审查**、**R4 临时深度综合评判**（架构 + 安全 + 代码穿透评审），以及 R1/R5/R6 的线上阅读导读页。各类审查的 MECE 分工与口径边界见 `REVIEW-ARCHITECTURE.md`（https://github.com/inernoro/standard/blob/main/REVIEW-ARCHITECTURE.md）。完整渲染器、数据契约与设计规范守卫位于标准仓库的 `templates/map-review-report/`（https://github.com/inernoro/standard/tree/main/templates/map-review-report）。

```bash
python3 templates/map-review-report/render_map_report.py --input report-data.json --output dist/index.html
python3 templates/map-review-report/render_map_report.py --check-design dist/index.html
```

- 必填结构：顶部审查类型定位条（`review_code` + `review_type` + `score_boundary`，清晰区分“路线裁定/实证缺陷清单”与 `standard` 平时考分数）、第一屏导读三行（`一句话` / `谁该读` / `读完能做什么`）、固定吸顶章节导航、基线与调查范围、关键假设与未确认外部信息、方案层取舍对比、明确裁定、带源码行号证据的根因问题清单、最优先处理项与剩余风险。
- 托管要求：遵循 MAP 系统设计规范（`FW-MAP-ADMIN v6`），零外部 CDN、零 `localStorage`、零 `window.print()` 沙箱死按钮、双主题对比度不低于 `4.5:1`、无嵌套四边描边；发布至 MAP 网页托管时设为公开（`visibility=public`）且永久有效（`expiresInDays=0`）。

## F-10 月底模板规范与风格巡检报告（机制自审）

每月最后一天自动对标准仓库内全部模板（`F-01`～`F-10`、`tools/paper.py` 正式 PDF 版式、`skills/delivery-quality-review/` 技能模板与 `REVIEW-ARCHITECTURE.md` 审查体系文档）执行机械门禁核验（导读可读性、MAP 风格一致、证据防呆、单源同步与兼容）。本巡检属于**机制自审**，只输出机械门禁通过项与待整改问题清单，**不打也不混淆 `standard` 平时考分数**。

```bash
python3 templates/map-review-report/evaluate_templates.py --out-dir dist/monthly-template-review
```

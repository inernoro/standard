# MAP 统一风格审查报告模板与月底模板巡检套件

> **版本**：v3.0 | **日期**：2026-12-26 | **状态**：已落地

**一句话**：为审查体系中的 R2 架构审查、R3 专项安全审查、R4 临时深度综合评判（本次插入）及机制自审模板巡检，提供同一套原生融入 MAP 阅读器（固定吸顶章节导航、零沙箱死按钮、响应拓扑、防裸标签/双重实体泄露与口径定位条）的零依赖单页 HTML 报告底座。

**谁该读**：执行架构/安全/代码深度评审的评审人、维护《研发质量审查标准》审查体系与模板资产的负责人，以及配置月底定时模板巡检流水线的工程师。

**读完能做什么**：用一份 JSON 数据生成统一风格的 MAP 公开永久 HTML 报告，在首屏三秒标明审查类型（`R1`～`R6` / `META`）与口径边界，彻底区隔 `standard` 平时考分数与专项缺陷清单。

---

## 一、在审查体系中的架构位置（MECE）

完整 MECE 分类与定调见仓库根目录 [`REVIEW-ARCHITECTURE.md`](../../REVIEW-ARCHITECTURE.md)：

- **唯一出 `standard` 百分制分数**：**R5 研发方式月度考核（平时考）**，由 `tools/qr.py` + `tools/score.py` 算分、`tools/issue.py` 出不可改 PDF。
- **唯一出生产放行结论**：**R6 上线审查（上线大考与《上线验收规定》）**，由 `tools/issue.py` 出不可改 PDF 指纹报告。
- **统一风格 HTML 报告适用范围（本目录）**：**R2 架构审查**、**R3 专项安全审查**、**R4 临时深度综合评判**（架构 + 安全 + 代码全景体检）、R1/R5/R6 线上导读摘要，以及 **META 机制自审模板巡检**。这类报告一律以**路线裁定、实证缺陷清单或机械门禁状态**交付，不自造百分制分数冒充 `standard` 平时分。

## 二、目录结构与职责

| 文件 | 作用 |
|---|---|
| `render_map_report.py` | 零第三方依赖渲染器与 `FW-MAP-ADMIN v6` 机械设计守卫（兼容 Python 3.9 ~ 3.13） |
| `schema.json` | 报告输入数据的 JSON Schema 契约（含 `review_code` / `review_type` / `score_boundary` 一等定位字段） |
| `from_standard_result.py` | 一键将 `tools/score.py` 产出的 R5（`score.json`）与 R6（`launch-result.json`）转为同款 MAP 网页阅读版 |
| `publish_cds_framework.py` | 校验、打包并定时发布 `.design/review-framework/`《审查框架》（`FW-REVIEW-STANDARD`）至 CDS 设计模块 |
| `PLAYBOOK.md` | R4 临时深度综合评判及 R2/R3 专项审查标准执行手册（单源同步至技能包） |
| `examples/` | 覆盖 `R1` 代码审查、`R2` 架构审查、`R3` 安全审查、`R4` 临时深度评判与 `META` 巡检的全套开箱即用预设 |
| `evaluate_templates.py` | 每月月底机制自审：对全仓 7 类模板、CDS 框架包与审查体系文档跑机械门禁核验（不打假分数），生成 HTML 并可选原地更新 MAP 托管页 |

## 三、遵循的 MAP 系统设计规范硬闸门

`render_map_report.py --check-design` 在每次生成报告时自动执行以下机械校验，任一未过即返回非零退出码：

1. **R-01 / R-13 / R-15 + 吸顶导航守卫（`LAYOUT-STICKY`）**：不与 MAP 外壳抢顶栏与主题开关；首屏直接呈现审查定位条、唯一 `<h1>`、核心指标与导读三行；左侧 `236px` 同面章节目录全程 `position: sticky` 吸顶（静态禁止 `.workspace-two-col` 使用 `align-items: start` 截断轨道高度），手机端自动折为顶部目录条。
2. **R-02 / R-03（语义变量与双主题对比度）**：样式全部取自 `FW-MAP-ADMIN v6` 语义 Token，原生顺应系统与 MAP 外壳明暗主题（支持 `?theme=light|dark` 测试覆写），浅色与深色对比度均不低于 `4.5:1`。
3. **R-04 / R-05 / R-27 / R-29（控件与文案纪律）**：全文零 Emoji；UI 文案不出现键鼠专属词；圆角严格取 6 档语义变量（`6/9/12/16/20/24px`）。
4. **R-06 / R-11（无嵌套边框与零溢出排版）**：零四边描边嵌套；宽表桌面采用 `<colgroup>` 固定列宽比例杜绝横向溢出，手机自动切为键值对卡片；架构图使用响应式分层卡片，杜绝手机缩成蚂蚁字；筛选条自动统计真实数量并剔除 0 条空分类。
5. **MAP 沙箱托管与渲染零瑕疵**：禁止调用沙箱失效的 `window.print()` 与 `localStorage`，零外部 CDN；递归行内解析杜绝 `&lt;code&gt;` 与 `&amp;gt;` 二次转义泄露；所有段落与问题字段具稳定 `id`，兼容 MAP 双栏划词批注。

## 四、最短使用命令

渲染统一风格审查报告并执行设计规范自检：

```bash
python3 templates/map-review-report/render_map_report.py --input report-data.json --output dist/index.html
python3 templates/map-review-report/render_map_report.py --check-design dist/index.html
```

运行每月月底全仓模板机械门禁巡检（配置 `MAP_API_KEY` 时可加 `--publish-map` 自动更新公开永久托管页）：

```bash
python3 templates/map-review-report/evaluate_templates.py --out-dir dist/monthly-template-review
```

将 `tools/score.py` 产出的 R5 平时考 / R6 上线大考结果一键转为统一风格网页阅读版：

```bash
python3 templates/map-review-report/from_standard_result.py --result-dir <score输出目录> --project <项目名> --output dist/index.html
```

校验并定时发布《审查框架》（`FW-REVIEW-STANDARD`）到 CDS 设计模块：

```bash
python3 templates/map-review-report/publish_cds_framework.py --sync-skeleton --check
python3 templates/map-review-report/publish_cds_framework.py --publish-cds
```

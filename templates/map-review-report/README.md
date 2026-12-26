# MAP 系统设计规范评审报告与月底模板评测套件 · 模板

> **版本**：v1.0 | **日期**：2026-12-26 | **状态**：已落地

**一句话**：把架构/安全/代码深度评审与每月月底的各类模板评测，统一渲染为符合 FW-MAP-ADMIN v6（山野双端无嵌套边框、双主题语义色、十秒导读三行与双栏划词批注锚点）的零依赖单页 HTML 报告。
**谁该读**：对代码仓库做架构与安全评审的评审人、维护《研发质量审查标准》模板资产的负责人，以及配置月底定时评测流水线的工程师。
**读完能做什么**：用一份 JSON 数据生成可直接托管到 MAP（公开且无过期时间）的合规 HTML 评审报告，并在每月月底自动评测全仓各类模板健康度。

---

## 一、与《研发质量审查标准》的分工衔接

标准首页将交付物分为两类：**平时考与上线大考**出具不可篡改的 A4 PDF 检验单（由 `tools/paper.py` 与 `tools/issue.py` 生成）；**开工设计、架构方案与代码深度评审**以及**每月月底各类模板定期巡检**出具可交互、可逐段划词批注的 HTML 评审页（由本目录生成并托管至 MAP 网页托管）。

## 二、目录结构与职责

| 文件 | 作用 |
|---|---|
| `render_map_report.py` | 零第三方依赖渲染器与 `FW-MAP-ADMIN v6` 机械设计守卫（兼容 Python 3.9 ~ 3.13） |
| `schema.json` | 报告输入数据的 JSON Schema 契约（同时支持项目深度评审与月底模板评测） |
| `evaluate_templates.py` | 每月月底自动扫描评测全仓五大类共 12 份模板、生成 HTML 报告并可选同步至 MAP 网页托管 |

## 三、遵循的 MAP 系统设计规范硬闸门

`render_map_report.py --check-design` 在每次生成报告时自动执行以下机械校验，任一未过即返回非零退出码：

1. **R-01 / R-12 / R-13（双栏同面骨架）**：单行 `PageHeader` 直接落在 `--bg-base`（`#F1F0EC` / `#141418`）上，电脑端顶栏控件统一 `34px` 高；左侧 `220px` `side-nav` 与正文共用同一平面、间距 `24px`、无多余边框与底色；宽度 `< 1024px` 自动切换为上下纵向布局。
2. **R-02 / R-03（语义变量与双主题对比度）**：样式与内联 SVG 拓扑图严禁写死十六进制或 RGB 字面量，全部取自语义 Token；浅色与深色两套主题下全部文字与底色组合对比度均不低于 `4.5:1`。
3. **R-04 / R-05 / R-27 / R-29（控件与文案纪律）**：全文零 Emoji；整屏最多 1 个主按钮（`.map-btn-primary`）；UI 文案不出现键鼠专属提示词；圆角严格取 6 档语义变量（`6/9/12/16/20/24px`）。
4. **R-06 / R-11（无嵌套边框与窄屏零溢出）**：主区卡片与重点块零四边描边嵌套；`375px` 手机视口下数据表自动切换为带字段标签的纵向条目，整页与高容器零横向溢出，触控区不小于 `44px`。
5. **MAP 托管与阅读器兼容**：零外部 CDN 依赖、零 `localStorage`（仅在 `try/catch` 中读写会话级 `sessionStorage`）；第一屏固定展示**导读三行**（`一句话 / 谁该读 / 读完能做什么`），所有核心段落与问题字段均具稳定 `id` 与语义 `<p>` 标签，原生支持 MAP 双栏划词与段落批注。

## 四、最短使用命令

渲染架构、安全与代码评审报告并执行设计规范自检：

```bash
python3 templates/map-review-report/render_map_report.py --input report-data.json --output dist/index.html
python3 templates/map-review-report/render_map_report.py --check-design dist/index.html
```

运行每月月底全仓各类模板定期评测（配置 `MAP_API_KEY` 时可加 `--publish-map` 自动发布为公开永久托管页）：

```bash
python3 templates/map-review-report/evaluate_templates.py --out-dir dist/monthly-template-review
```

## 五、月底定时发布机制

- **仓库级定时流水线**：`.github/workflows/monthly-template-review.yml` 在每月月末窗口（北京时间 18:00）触发，通过日历守卫仅在**当月最后一天**正式执行 `evaluate_templates.py` 与设计规范校验，产出月度评测 HTML 制品；当仓库配置 `MAP_API_KEY`（及可选 `MAP_TEMPLATE_REVIEW_SITE_ID`）时自动推送至 MAP 网页托管并设为 `public` + `expiresInDays=0`（无限制时间）。
- **支持手动重跑**：在 GitHub Actions 页面触发 `workflow_dispatch` 可指定任意 `YYYY-MM` 月份即时生成或更新当期模板评测报告。

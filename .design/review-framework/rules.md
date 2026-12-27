# 《审查框架》（FW-REVIEW-STANDARD）设计规范与机械守卫规则

> 本框架归属 `inernoro/standard`，随每月月底定时任务与主干变更同步发布至 CDS 设计模块，供全部项目与 AI 智能体复用同一套审查报告样式。

## 一、MECE 口径与分数边界规则

### RF-01 审查定位必显（三秒定调）
每份报告顶部 `#review-scope-strip` 必须显式标明 `review_code`（`R1`～`R6` 或 `META`）、`review_type` 与 `score_boundary`，让读者三秒分清本报告是路线裁定、实证缺陷清单、机械门禁核验，还是 `standard` 平时考分数或上线放行报告。

### RF-02 分数与缺陷严格解耦
全体系只有 **R5（平时考，由 `tools/qr.py` + `tools/score.py` 算出）** 出具 `standard` 百分制分数；`R1`、`R2`、`R3`、`R4` 与 `META` 严禁自创百分制总分混淆标准考核口径。

### RF-03 网页阅读版与不可改 PDF 分工
`R1`～`R4` 与 `META` 交付可交互、可划词批注的单页 HTML；`R5` 与 `R6` 正式留档与发布拦截必须使用 `tools/issue.py` 出具的不可改 A4 PDF 指纹件，同时可用 `from_standard_result.py` 生成同款网页阅读版供团队在线阅览。

## 二、视觉与交互硬闸门（由 `render_map_report.py --check-design` 自动拦截）

### R-01 正式语义骨架
页面必须包含 `<main data-page="map-review-report">` 与 `[data-page-header]`，一页只保留唯一主标题 `<h1>`，不与 MAP 外壳叠两层顶栏。

### R-02 / R-03 语义色与双主题对比度
样式全部取自 `tokens.json` 语义变量块，严禁正文或组件写死十六进制色值；浅色（暖灰 `#F1F0EC` + 白卡 `#FEFEFD`）与深色（`#141418`）两套主题下，全部正文与语义状态色对比度均不低于 `4.5:1`。页面不放内嵌主题开关，原生顺应系统与 MAP 外壳外观（仅保留 `?theme=light|dark` 供自动测试）。

### R-04 / R-27 / R-29 文案与圆角纪律
全文零 Emoji；正文不出现依赖键鼠的操作提示（如拖拽、右键、悬停、Ctrl/Cmd）；圆角只允许使用 `var(--radius-*)` 六档同心变量（`6/9/12/16/20/24px`）。

### R-11 / R-13 / LAYOUT-STICKY 无嵌套边框与固定吸顶目录
暖灰底承托无描边白卡，内容区不再套四边边框盒；桌面端左侧 `236px` 章节目录所在网格 `.workspace-two-col` **必须保持 `align-items: stretch`**（禁止 `align-items: start` 截断轨道高度），目录自身 `position: sticky; top: 16px` 全程吸顶并实时高亮当前章节；`body` 不得设置 `overflow-x: hidden/clip` 干扰吸顶；`<1024px` 自动收进顶部折叠目录。

### MAP-SANDBOX / MAP-HOSTING 托管沙箱兼容
零外部 CDN 脚本与字体；严禁调用会被 MAP 沙箱 iframe 拦截的 `window.print()` 与 `localStorage`。

### RENDER / UX-FILTER 零瑕疵渲染
使用栈式递归解析行内白名单标签，静态阻断正文泄露 `&lt;code&gt;` 裸标签或 `&amp;gt;` 二次转义实体；筛选条自动计算真实计数并剔除 `0` 条空分类与无区分度胶囊。

### READABILITY 导读三行必选
首屏最顶部必须包含「一句话：」「谁该读：」「读完能做什么：」三行导读；正文行宽不超过 `760px`。

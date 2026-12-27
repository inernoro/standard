#!/usr/bin/env python3
"""按 MAP 系统设计规范（FW-MAP-ADMIN v6）与《文档说人话标准》渲染单文件零依赖 HTML 评审报告。

核心设计原则（面向 MAP 托管阅读器与独立访问双场景）：
1. 不与 MAP 外壳抢顶栏与主题开关（遵循 R-15 与 components.md：同一标题/动作只放一处，内容页不重复放主题开关）；
2. 遵循 FW-MAP-ADMIN v6 语义色与无嵌套四边边框（R-02、R-03、R-11、R-13、R-29、R-30），明暗主题随系统与外壳原生同步；
3. 零失效按钮：绝不在沙箱 iframe 中放置被拦截的 window.print() 按钮；
4. 唯一章节导航（左 236px 同面 side-nav + 窄屏折叠目录），零死链、零截断；
5. 响应式架构拓扑（桌面分域图 + 手机全宽清晰分层卡片）、数值列不折行、进度条防孤字折行；
6. 问题清单支持自动计数筛选（自动过滤 0 条分类）、致命问题默认展开其余按需展开、证据结构化分段、支持 MAP 原生双栏划词批注。

用法：
  python3 templates/map-review-report/render_map_report.py --input data.json --output report.html
  python3 templates/map-review-report/render_map_report.py --check-design report.html
"""
import argparse
import html
import json
import os
import re
import sys


def esc(val):
    return html.escape(str(val if val is not None else ""), quote=True)


ALLOWED_INLINE_TAGS = ("code", "strong", "em")


def rich_inline(text):
    """递归解析安全的行内白名单标记（<code>、<strong>、<em>、<br/>），正确支持 <strong>...<code>...</code>...</strong> 等嵌套写法，杜绝裸标签泄露。"""
    raw = str(text if text is not None else "")
    token_re = re.compile(r"<(/?)(code|strong|em)>|<br\s*/?>", re.I)
    out = []
    stack = []
    pos = 0
    for m in token_re.finditer(raw):
        if m.start() > pos:
            out.append(esc(raw[pos:m.start()]))
        full = m.group(0)
        if full.lower().startswith("<br"):
            out.append("<br/>")
        else:
            closing = bool(m.group(1))
            tname = m.group(2).lower()
            if not closing:
                # <code> 内部不再嵌套其他标签
                if "code" in stack:
                    out.append(esc(full))
                else:
                    stack.append(tname)
                    out.append("<{0}>".format(tname))
            else:
                if stack and stack[-1] == tname:
                    stack.pop()
                    out.append("</{0}>".format(tname))
                else:
                    out.append(esc(full))
        pos = m.end()
    if pos < len(raw):
        out.append(esc(raw[pos:]))
    while stack:
        out.append("</{0}>".format(stack.pop()))
    return "".join(out)


MAP_V6_CSS = """/* 颜色开始：FW-MAP-ADMIN v6 语义变量（源自 prd-admin/src/styles/tokens.css） */
:root, html[data-theme="light"] {
  --bg-base: #F1F0EC;
  --bg-paper: #FAF9F6;
  --panel-solid: #FEFEFD;
  --bg-secondary: rgba(15, 23, 42, 0.05);
  --bg-tertiary: rgba(15, 23, 42, 0.08);
  --nested-block-bg: rgba(26, 26, 31, 0.04);
  --bg-card: #FEFEFD;
  --text-primary: #20261F;
  --text-secondary: #323831;
  --text-muted: #4D554D;
  --border-faint: rgba(26, 26, 31, 0.08);
  --border-subtle: rgba(26, 26, 31, 0.12);
  --border-focus: rgba(63, 93, 69, 0.48);
  --button-primary-bg: #3F5D45;
  --button-primary-fg: #FFFFFF;
  --accent-primary: #3F5D45;
  --semantic-success-text: #166534;
  --semantic-warning-text: #854d0e;
  --semantic-danger-text: #b91c1c;
  --semantic-info-text: #1e40af;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg-base: #141418;
    --bg-paper: #17181B;
    --panel-solid: rgba(30, 30, 36, 0.92);
    --bg-secondary: rgba(255, 255, 255, 0.06);
    --bg-tertiary: rgba(255, 255, 255, 0.10);
    --nested-block-bg: rgba(255, 255, 255, 0.05);
    --bg-card: rgba(255, 255, 255, 0.08);
    --text-primary: #F7F7FB;
    --text-secondary: rgba(247, 247, 251, 0.88);
    --text-muted: rgba(247, 247, 251, 0.76);
    --border-faint: rgba(255, 255, 255, 0.08);
    --border-subtle: rgba(255, 255, 255, 0.12);
    --border-focus: rgba(217, 119, 87, 0.55);
    --button-primary-bg: #D97757;
    --button-primary-fg: #241915;
    --accent-primary: #D97757;
    --semantic-success-text: #86efac;
    --semantic-warning-text: #fcd34d;
    --semantic-danger-text: #fca5a5;
    --semantic-info-text: #93c5fd;
  }
}
html[data-theme="dark"] {
  --bg-base: #141418;
  --bg-paper: #17181B;
  --panel-solid: rgba(30, 30, 36, 0.92);
  --bg-secondary: rgba(255, 255, 255, 0.06);
  --bg-tertiary: rgba(255, 255, 255, 0.10);
  --nested-block-bg: rgba(255, 255, 255, 0.05);
  --bg-card: rgba(255, 255, 255, 0.08);
  --text-primary: #F7F7FB;
  --text-secondary: rgba(247, 247, 251, 0.88);
  --text-muted: rgba(247, 247, 251, 0.76);
  --border-faint: rgba(255, 255, 255, 0.08);
  --border-subtle: rgba(255, 255, 255, 0.12);
  --border-focus: rgba(217, 119, 87, 0.55);
  --button-primary-bg: #D97757;
  --button-primary-fg: #241915;
  --accent-primary: #D97757;
  --semantic-success-text: #86efac;
  --semantic-warning-text: #fcd34d;
  --semantic-danger-text: #fca5a5;
  --semantic-info-text: #93c5fd;
}
/* 颜色结束 */

:root {
  color-scheme: light dark;
  --radius-tag: 6px;
  --radius-item: 9px;
  --radius-control: 12px;
  --radius-card: 16px;
  --radius-panel: 20px;
  --radius-dialog: 24px;
  --fs-hero: 22px;
  --fs-title: 18px;
  --fs-metric: 17px;
  --fs-heading: 15px;
  --fs-body: 14px;
  --fs-control: 13px;
  --fs-caption: 12px;
  --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;
  --font-mono: 'JetBrains Mono', ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
}

*, *::before, *::after {
  box-sizing: border-box;
  min-width: 0;
}

html {
  scroll-behavior: smooth;
  scroll-padding-top: 16px;
  -webkit-text-size-adjust: 100%;
}

body {
  margin: 0;
  padding: 16px 20px 48px;
  background: var(--bg-base);
  color: var(--text-primary);
  font-family: var(--font-sans);
  font-size: var(--fs-body);
  line-height: 1.68;
  -webkit-font-smoothing: antialiased;
}

@media (max-width: 767px) {
  body {
    padding: 10px 10px 40px;
  }
}

code, pre, .mono {
  font-family: var(--font-mono);
}

code {
  background: var(--bg-secondary);
  color: var(--text-primary);
  padding: 1px 6px;
  border-radius: var(--radius-tag);
  font-size: var(--fs-control);
  overflow-wrap: break-word;
  word-break: normal;
}

pre {
  background: var(--nested-block-bg);
  color: var(--text-primary);
  padding: 12px 14px;
  border-radius: var(--radius-control);
  overflow-x: auto;
  font-size: var(--fs-control);
  line-height: 1.55;
  margin: 8px 0 0;
}

pre code {
  background: transparent;
  padding: 0;
  border-radius: 0;
  white-space: pre;
}

/* 主布局：R-13 左右两栏同一个面，左侧 236px side-nav（无底色、无竖线），与正文留 24px 空白 */
.app-shell {
  width: 100%;
  max-width: 1360px;
  margin: 0 auto;
}

.workspace-two-col {
  display: grid;
  grid-template-columns: 236px minmax(0, 1fr);
  gap: 24px;
  align-items: stretch;
}

.side-nav-rail {
  align-self: stretch;
}

.side-nav {
  position: sticky;
  top: 16px;
  max-height: calc(100vh - 32px);
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding-right: 4px;
}

.side-nav-heading {
  font-size: var(--fs-caption);
  font-weight: 600;
  color: var(--text-muted);
  padding: 4px 10px 8px;
}

/* R-23: 目录一行只有标题加右边简短状态，不截断关键标题 */
.side-nav-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 32px;
  padding: 5px 10px;
  border-radius: var(--radius-item);
  color: var(--text-secondary);
  text-decoration: none;
  font-size: var(--fs-control);
  font-weight: 500;
  line-height: 1.35;
}

.side-nav-item:hover {
  background: var(--bg-secondary);
  color: var(--text-primary);
}

.side-nav-item.is-active {
  background: var(--bg-tertiary);
  color: var(--text-primary);
  font-weight: 600;
}

.side-nav-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.side-nav-count {
  font-size: var(--fs-caption);
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  flex-shrink: 0;
}

.mobile-toc {
  display: none;
}

@media (max-width: 1023px) {
  .workspace-two-col {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .side-nav {
    display: none;
  }
  .mobile-toc {
    display: block;
    background: var(--bg-card);
    border-radius: var(--radius-control);
  }
  .mobile-toc summary {
    min-height: 44px;
    padding: 0 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: var(--fs-body);
    font-weight: 600;
    cursor: pointer;
    list-style: none;
  }
  .mobile-toc summary::-webkit-details-marker {
    display: none;
  }
  .mobile-toc-list {
    padding: 4px 8px 10px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .mobile-toc-list .side-nav-item {
    min-height: 44px;
  }
}

.report-main {
  display: flex;
  flex-direction: column;
  gap: 16px;
  overflow-x: clip;
}

/* 审查体系 MECE 定位条：三秒辨识审查类型（R1～R6 / 机制自审）与口径边界 */
.review-scope-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  margin-bottom: 10px;
}

.review-type-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: var(--radius-tag);
  background: var(--bg-tertiary);
  color: var(--text-primary);
  font-size: var(--fs-caption);
  font-weight: 600;
}

.review-code-tag {
  font-family: var(--font-mono);
  color: var(--semantic-info-text);
}

.review-boundary-note {
  font-size: var(--fs-caption);
  color: var(--text-muted);
}

/* R-11 & R-30: 白卡落在暖灰底上，零四边描边、零投影 */
.surface-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 24px;
}

@media (max-width: 767px) {
  .surface-card {
    padding: 16px 14px;
  }
}

/* 文档唯一主头（R-12 / R-15：一页只写一次主标题，不与 MAP 外壳叠两层） */
.report-lead-header {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px 16px;
  margin-bottom: 10px;
}

.lead-headline {
  margin: 0;
  font-size: var(--fs-hero);
  font-weight: 600;
  line-height: 1.32;
  color: var(--text-primary);
}

.lead-meta {
  margin: 0 0 14px;
  font-size: var(--fs-caption);
  color: var(--text-muted);
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
}

/* 汇总指标行：紧凑铺开在主标题下方，不额外套盒子 */
.metric-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px 20px;
  padding: 10px 0 14px;
  margin-bottom: 14px;
  border-top: 1px solid var(--border-faint);
  border-bottom: 1px solid var(--border-faint);
  font-size: var(--fs-control);
  color: var(--text-muted);
}

.metric-item {
  white-space: nowrap;
}

.metric-item strong {
  font-size: var(--fs-body);
  font-weight: 600;
  color: var(--text-primary);
  margin-left: 5px;
  font-variant-numeric: tabular-nums;
}

.metric-item[data-tone="danger"] strong { color: var(--semantic-danger-text); }
.metric-item[data-tone="warning"] strong { color: var(--semantic-warning-text); }
.metric-item[data-tone="success"] strong { color: var(--semantic-success-text); }
.metric-item[data-tone="info"] strong { color: var(--semantic-info-text); }

/* 文档说人话标准：首屏导读三行 */
.guide-trio {
  background: var(--nested-block-bg);
  border-radius: var(--radius-control);
  padding: 14px 16px;
  display: grid;
  gap: 8px;
}

.guide-trio p {
  margin: 0;
  max-width: 760px;
  font-size: var(--fs-body);
  color: var(--text-secondary);
}

.guide-trio strong {
  color: var(--text-primary);
  font-weight: 600;
}

.section-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 4px 12px;
  padding-bottom: 12px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--border-faint);
}

.section-head-left {
  display: flex;
  align-items: baseline;
  gap: 10px;
}

.section-index {
  font-family: var(--font-mono);
  font-size: var(--fs-control);
  font-weight: 600;
  color: var(--text-muted);
  flex-shrink: 0;
}

.section-head h2 {
  margin: 0;
  font-size: var(--fs-title);
  font-weight: 600;
  line-height: 1.35;
  color: var(--text-primary);
}

.section-tag {
  font-size: var(--fs-caption);
  color: var(--text-muted);
}

.section-card h3 {
  margin: 18px 0 8px;
  font-size: var(--fs-heading);
  font-weight: 600;
  color: var(--text-primary);
}

/* R-18: 正文行宽不超过 760px，表格与架构拓扑用满宽度 */
.prose-p {
  margin: 0 0 12px;
  max-width: 760px;
  color: var(--text-secondary);
}

.prose-p strong {
  color: var(--text-primary);
}

.prose-list {
  margin: 0 0 14px;
  padding-left: 20px;
  max-width: 760px;
  color: var(--text-secondary);
}

.prose-list li {
  margin-bottom: 8px;
}

.prose-list li strong {
  color: var(--text-primary);
}

/* 重点提示块：nested-block-bg + 单侧状态色条，无四边边框 */
.nested-callout {
  background: var(--nested-block-bg);
  border-radius: var(--radius-control);
  padding: 14px 16px;
  margin: 12px 0;
  border-left: 3px solid var(--border-subtle);
}

.nested-callout[data-tone="success"] { border-left-color: var(--semantic-success-text); }
.nested-callout[data-tone="warning"] { border-left-color: var(--semantic-warning-text); }
.nested-callout[data-tone="danger"] { border-left-color: var(--semantic-danger-text); }
.nested-callout[data-tone="info"] { border-left-color: var(--semantic-info-text); }

.callout-heading {
  margin: 0 0 8px;
  font-size: var(--fs-heading);
  font-weight: 600;
  color: var(--text-primary);
}

.nested-callout[data-tone="success"] .callout-heading { color: var(--semantic-success-text); }
.nested-callout[data-tone="warning"] .callout-heading { color: var(--semantic-warning-text); }
.nested-callout[data-tone="danger"] .callout-heading { color: var(--semantic-danger-text); }
.nested-callout[data-tone="info"] .callout-heading { color: var(--semantic-info-text); }

.nested-callout p:last-child,
.nested-callout ul:last-child,
.nested-callout ol:last-child {
  margin-bottom: 0;
}

/* 上下双行进度条：彻底杜绝左列过窄导致的单字孤行折行 */
.bar-group {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 14px 0;
  max-width: 760px;
}

.bar-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.bar-meta {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  font-size: var(--fs-control);
}

.bar-label {
  color: var(--text-primary);
  font-weight: 500;
}

.bar-value {
  color: var(--text-muted);
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
  flex-shrink: 0;
}

.bar-track {
  height: 7px;
  background: var(--bg-secondary);
  border-radius: var(--radius-tag);
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  border-radius: var(--radius-tag);
  background: var(--accent-primary);
}

.bar-fill[data-tone="danger"] { background: var(--semantic-danger-text); }
.bar-fill[data-tone="warning"] { background: var(--semantic-warning-text); }
.bar-fill[data-tone="success"] { background: var(--semantic-success-text); }
.bar-fill[data-tone="info"] { background: var(--semantic-info-text); }
.bar-fill[data-tone="muted"] { background: var(--text-muted); }

/* 响应式架构拓扑图（桌面 12 栏双域拓扑，手机自动全宽清晰分层，彻底消灭 3px 蚂蚁字） */
.topology-wrap {
  margin: 14px 0;
}

.topology-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr);
  gap: 12px;
}

@media (max-width: 899px) {
  .topology-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.topology-col {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.topo-zone {
  background: var(--nested-block-bg);
  border-radius: var(--radius-control);
  padding: 14px;
  border-left: 3px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.topo-zone[data-tone="danger"] { border-left-color: var(--semantic-danger-text); }
.topo-zone[data-tone="success"] { border-left-color: var(--semantic-success-text); }
.topo-zone[data-tone="warning"] { border-left-color: var(--semantic-warning-text); }
.topo-zone[data-tone="info"] { border-left-color: var(--semantic-info-text); }

.topo-zone-title {
  font-size: var(--fs-control);
  font-weight: 600;
  color: var(--text-primary);
}

.topo-zone[data-tone="danger"] .topo-zone-title { color: var(--semantic-danger-text); }
.topo-zone[data-tone="success"] .topo-zone-title { color: var(--semantic-success-text); }
.topo-zone[data-tone="warning"] .topo-zone-title { color: var(--semantic-warning-text); }
.topo-zone[data-tone="info"] .topo-zone-title { color: var(--semantic-info-text); }

.topo-layer-label {
  font-size: var(--fs-caption);
  color: var(--text-muted);
  font-weight: 600;
}

.topo-nodes {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
  gap: 8px;
}

.topo-node {
  background: var(--bg-card);
  border-radius: var(--radius-item);
  padding: 9px 11px;
}

.topo-node.is-shared {
  background: var(--bg-tertiary);
}

.topo-node-name {
  display: block;
  font-size: var(--fs-control);
  font-weight: 600;
  color: var(--text-primary);
  font-family: var(--font-mono);
  overflow-wrap: anywhere;
}

.topo-node-desc {
  display: block;
  margin-top: 2px;
  font-size: var(--fs-caption);
  color: var(--text-muted);
  line-height: 1.4;
}

.diagram-caption {
  margin-top: 8px;
  font-size: var(--fs-caption);
  color: var(--text-muted);
}

/* 数据表：桌面固定列宽比例防止横向溢出、数值列不折行、窄屏紧凑键值对卡片 */
.table-wrap {
  width: 100%;
  max-width: 100%;
  overflow-x: auto;
  margin: 10px 0;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--fs-body);
  margin: 0;
}

.data-table.has-col-widths {
  table-layout: fixed;
}

.data-table th,
.data-table td {
  text-align: left;
  vertical-align: top;
  padding: 9px 8px;
  border-bottom: 1px solid var(--border-faint);
  line-height: 1.55;
  overflow-wrap: break-word;
}

.data-table td code {
  overflow-wrap: anywhere;
}

.data-table thead th {
  font-size: var(--fs-control);
  font-weight: 600;
  color: var(--text-primary);
  background: var(--nested-block-bg);
  vertical-align: bottom;
  white-space: normal;
}

.data-table tbody tr:last-child td {
  border-bottom: 0;
}

.data-table td.is-nowrap,
.data-table th.is-nowrap {
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.data-table td.is-key-col,
.data-table th.is-key-col {
  width: 96px;
  min-width: 88px;
  white-space: nowrap;
}

.data-table td.is-recommended,
.data-table th.is-recommended {
  background: var(--nested-block-bg);
}

@media (max-width: 899px) {
  .table-wrap {
    overflow: visible;
  }
  .data-table.has-col-widths {
    table-layout: auto;
  }
  .data-table colgroup {
    display: none;
  }
  .data-table,
  .data-table tbody,
  .data-table tr,
  .data-table td {
    display: block;
    width: 100%;
  }
  .data-table thead {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
  }
  .data-table tr {
    background: var(--nested-block-bg);
    border-radius: var(--radius-control);
    padding: 10px 12px;
    margin-bottom: 10px;
    border-bottom: 0;
  }
  .data-table tr:last-child {
    margin-bottom: 0;
  }
  .data-table td {
    padding: 4px 0;
    border-bottom: 0;
    white-space: normal !important;
  }
  .data-table td.is-recommended {
    background: transparent;
  }
  .data-table td::before {
    content: attr(data-label) "：";
    font-size: var(--fs-caption);
    font-weight: 600;
    color: var(--text-muted);
  }
}

/* 控件：R-14 浅底无边框，聚焦出焦点环 */
.surface-choice-group {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  min-height: 34px;
  padding: 3px;
  border-radius: var(--radius-control);
  background: var(--bg-secondary);
}

.surface-segment {
  border: 0;
  background: transparent;
  color: var(--text-secondary);
  min-height: 28px;
  padding: 0 11px;
  border-radius: var(--radius-item);
  font-family: inherit;
  font-size: var(--fs-control);
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
}

.surface-segment:hover {
  color: var(--text-primary);
}

.surface-segment[aria-pressed="true"],
.surface-segment.is-active {
  background: var(--panel-solid);
  color: var(--text-primary);
  font-weight: 600;
}

.toolbar-fill {
  border: 0;
  outline: none;
  height: 34px;
  padding: 0 12px;
  border-radius: var(--radius-control);
  background: var(--bg-secondary);
  color: var(--text-primary);
  font-family: inherit;
  font-size: var(--fs-control);
  font-weight: 500;
}

button.toolbar-fill {
  cursor: pointer;
  white-space: nowrap;
}

button.toolbar-fill:hover {
  background: var(--bg-tertiary);
}

.toolbar-fill:focus-visible,
.surface-segment:focus-visible,
.side-nav-item:focus-visible,
.finding-trigger:focus-visible,
.mobile-toc summary:focus-visible {
  outline: 2px solid var(--border-focus);
  outline-offset: 2px;
}

/* 问题筛选工具栏：单行横滑胶囊 + 手机 44px 统一触区 */
.findings-toolbar {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 12px 0 14px;
}

.findings-filter-scroll {
  overflow-x: auto;
  max-width: 100%;
  -webkit-overflow-scrolling: touch;
}

.findings-search-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.findings-search {
  flex: 1 1 180px;
  min-width: 160px;
}

@media (max-width: 767px) {
  .findings-toolbar .surface-choice-group {
    min-height: 44px;
    padding: 4px;
  }
  .findings-toolbar .surface-segment {
    min-height: 36px;
    padding: 0 12px;
  }
  .findings-search,
  .findings-search-row button.toolbar-fill {
    height: 44px;
  }
}

/* 问题列表：无嵌套四边边框；致命默认展开，其余默认收起避免 28,000px 超长滚屏 */
.findings-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.finding-item {
  background: var(--nested-block-bg);
  border-radius: var(--radius-control);
  border-left: 3px solid var(--border-subtle);
  overflow: hidden;
}

.finding-item[data-severity="critical"] { border-left-color: var(--semantic-danger-text); }
.finding-item[data-severity="high"] { border-left-color: var(--semantic-warning-text); }
.finding-item[data-severity="medium"] { border-left-color: var(--semantic-info-text); }
.finding-item[data-severity="low"] { border-left-color: var(--semantic-success-text); }

.finding-trigger {
  width: 100%;
  border: 0;
  background: transparent;
  color: inherit;
  font-family: inherit;
  text-align: left;
  padding: 13px 16px;
  cursor: pointer;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  min-height: 60px;
}

.finding-trigger:hover {
  background: var(--bg-secondary);
}

.finding-head-main {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.badge-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.status-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: var(--radius-tag);
  background: var(--bg-secondary);
  color: var(--text-secondary);
  font-size: var(--fs-caption);
  font-weight: 600;
  white-space: nowrap;
}

.status-badge[data-tone="danger"] { color: var(--semantic-danger-text); }
.status-badge[data-tone="warning"] { color: var(--semantic-warning-text); }
.status-badge[data-tone="info"] { color: var(--semantic-info-text); }
.status-badge[data-tone="success"] { color: var(--semantic-success-text); }

.finding-heading {
  margin: 0;
  font-size: var(--fs-heading);
  font-weight: 600;
  line-height: 1.45;
  color: var(--text-primary);
}

.finding-state-text {
  font-size: var(--fs-caption);
  color: var(--text-muted);
  white-space: nowrap;
  padding-top: 2px;
  flex-shrink: 0;
}

.finding-detail {
  padding: 4px 16px 16px;
  display: grid;
  gap: 10px;
  border-top: 1px solid var(--border-faint);
}

.finding-item.is-collapsed .finding-detail {
  display: none;
}

.finding-field {
  display: grid;
  grid-template-columns: 100px minmax(0, 1fr);
  gap: 12px;
  padding-top: 8px;
}

@media (max-width: 767px) {
  .finding-field {
    grid-template-columns: minmax(0, 1fr);
    gap: 4px;
  }
}

.finding-field-label {
  font-size: var(--fs-control);
  font-weight: 600;
  color: var(--text-muted);
  white-space: nowrap;
}

.finding-field-body p {
  margin: 0;
  max-width: 760px;
  color: var(--text-secondary);
}

.finding-evidence-list {
  margin: 0;
  padding-left: 18px;
  max-width: 760px;
  color: var(--text-secondary);
}

.finding-evidence-list li {
  margin-bottom: 5px;
}

.finding-evidence-list li:last-child {
  margin-bottom: 0;
}

/* 优先行动网格 */
.priority-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 12px;
  margin-top: 12px;
}

.priority-block {
  background: var(--nested-block-bg);
  border-radius: var(--radius-control);
  padding: 16px;
}

.priority-step {
  display: inline-block;
  font-size: var(--fs-caption);
  font-weight: 600;
  color: var(--semantic-warning-text);
  margin-bottom: 6px;
}

.priority-block h3 {
  margin: 0 0 8px;
  font-size: var(--fs-heading);
  line-height: 1.4;
}

.priority-block p {
  margin: 0;
  color: var(--text-secondary);
  font-size: var(--fs-body);
}

.empty-state {
  display: none;
  padding: 20px 16px;
  text-align: center;
  background: var(--nested-block-bg);
  border-radius: var(--radius-control);
  color: var(--text-muted);
}

.report-footer {
  margin-top: 4px;
  padding: 12px 4px;
  font-size: var(--fs-caption);
  color: var(--text-muted);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
}

@media print {
  body { background: var(--panel-solid); padding: 0; }
  .side-nav, .mobile-toc, .findings-toolbar { display: none !important; }
  .workspace-two-col { grid-template-columns: 1fr; }
  .finding-item.is-collapsed .finding-detail { display: grid !important; }
}
"""


MAP_V6_JS = """(function () {
  var root = document.documentElement;
  /* 仅接受 URL 参数显式覆写（如自动化测试 ?theme=light|dark）；默认完全顺应系统与 MAP 外壳主题 */
  var params = new URLSearchParams(location.search || '');
  var forcedTheme = params.get('theme');
  if (forcedTheme === 'light' || forcedTheme === 'dark') {
    root.setAttribute('data-theme', forcedTheme);
  }

  /* 问题卡片折叠与展开 */
  var cards = Array.prototype.slice.call(document.querySelectorAll('.finding-item'));
  var btnExpandAll = document.getElementById('btnExpandAll');

  function syncCardState(card, collapsed) {
    card.classList.toggle('is-collapsed', collapsed);
    var trigger = card.querySelector('.finding-trigger');
    var stateText = card.querySelector('.finding-state-text');
    if (trigger) trigger.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
    if (stateText) stateText.textContent = collapsed ? '展开明细' : '收起明细';
  }

  function syncExpandAllLabel() {
    if (!btnExpandAll || !cards.length) return;
    var visibleCards = cards.filter(function (c) { return c.style.display !== 'none'; });
    var anyCollapsed = visibleCards.some(function (c) { return c.classList.contains('is-collapsed'); });
    btnExpandAll.textContent = anyCollapsed ? '全部展开' : '全部收起';
  }

  cards.forEach(function (card) {
    var trigger = card.querySelector('.finding-trigger');
    if (trigger) {
      trigger.addEventListener('click', function () {
        syncCardState(card, !card.classList.contains('is-collapsed'));
        syncExpandAllLabel();
      });
    }
  });

  if (btnExpandAll) {
    syncExpandAllLabel();
    btnExpandAll.addEventListener('click', function () {
      var visibleCards = cards.filter(function (c) { return c.style.display !== 'none'; });
      var shouldExpand = visibleCards.some(function (c) { return c.classList.contains('is-collapsed'); });
      visibleCards.forEach(function (card) { syncCardState(card, !shouldExpand); });
      syncExpandAllLabel();
    });
  }

  /* 问题严重度/标签筛选 + 关键字搜索 */
  var filterBtns = Array.prototype.slice.call(document.querySelectorAll('[data-finding-filter]'));
  var searchInput = document.getElementById('findingsSearch');
  var emptyState = document.getElementById('findingsEmpty');
  var activeTag = 'all';

  function applyFindingFilter() {
    var q = (searchInput ? searchInput.value : '').trim().toLowerCase();
    var shownCount = 0;
    cards.forEach(function (card) {
      var tags = (card.getAttribute('data-tags') || '').split(/\\s+/);
      var tagMatch = (activeTag === 'all') || (tags.indexOf(activeTag) >= 0);
      var textMatch = !q || ((card.textContent || '').toLowerCase().indexOf(q) >= 0);
      var ok = tagMatch && textMatch;
      card.style.display = ok ? '' : 'none';
      if (ok) shownCount += 1;
    });
    if (emptyState) {
      emptyState.style.display = (cards.length > 0 && shownCount === 0) ? 'block' : 'none';
    }
    syncExpandAllLabel();
  }

  filterBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      activeTag = btn.getAttribute('data-finding-filter') || 'all';
      filterBtns.forEach(function (b) {
        var on = b === btn;
        b.classList.toggle('is-active', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      applyFindingFilter();
    });
  });

  if (searchInput) {
    searchInput.addEventListener('input', applyFindingFilter);
  }

  /* 目录高亮与移动端选章自动收起（唯一导航，永无死链） */
  var sections = Array.prototype.slice.call(document.querySelectorAll('.report-section'));
  var navLinks = Array.prototype.slice.call(document.querySelectorAll('.side-nav-item'));
  var mobileToc = document.querySelector('.mobile-toc');
  var mobileCurrent = document.getElementById('mobileTocCurrent');

  navLinks.forEach(function (link) {
    link.addEventListener('click', function () {
      if (mobileToc && mobileToc.hasAttribute('open')) mobileToc.removeAttribute('open');
      var href = link.getAttribute('href');
      navLinks.forEach(function (a) { a.classList.toggle('is-active', a.getAttribute('href') === href); });
      var t = link.querySelector('.side-nav-title');
      if (t && mobileCurrent) mobileCurrent.textContent = t.textContent;
    });
  });

  if ('IntersectionObserver' in window && sections.length) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var id = '#' + entry.target.id;
        navLinks.forEach(function (a) {
          var active = a.getAttribute('href') === id;
          a.classList.toggle('is-active', active);
          if (active && mobileCurrent) {
            var t = a.querySelector('.side-nav-title');
            if (t) mobileCurrent.textContent = t.textContent;
          }
        });
      });
    }, { rootMargin: '-12% 0px -72% 0px', threshold: 0.01 });
    sections.forEach(function (s) { observer.observe(s); });
  }
})();
"""


SEVERITY_META = {
    "critical": ("致命", "danger"),
    "high": ("高危", "warning"),
    "medium": ("中危", "info"),
    "low": ("低危", "success"),
}


def _strip_existing_count(label):
    return re.sub(r"\s*\(\d+\)\s*$", "", str(label or "")).strip()


def render_block(block, sec_id, idx):
    kind = block.get("kind")
    pid = "{0}-b{1}".format(sec_id, idx)
    if kind == "prose":
        return '<p class="prose-p" id="{0}">{1}</p>'.format(esc(block.get("id") or pid), rich_inline(block.get("text", "")))
    if kind == "subheading":
        return '<h3>{0}</h3>'.format(rich_inline(block.get("text", "")))
    if kind == "list":
        tag = "ol" if block.get("ordered") else "ul"
        items = "".join("<li>{0}</li>".format(rich_inline(it)) for it in block.get("items", []))
        return '<{0} class="prose-list" id="{1}">{2}</{0}>'.format(tag, esc(block.get("id") or pid), items)
    if kind == "callout":
        tone = block.get("tone", "info")
        title = block.get("title", "")
        inner = []
        if title:
            inner.append('<div class="callout-heading">{0}</div>'.format(rich_inline(title)))
        for p_idx, p in enumerate(block.get("paragraphs", []), 1):
            inner.append('<p class="prose-p" id="{0}-p{1}">{2}</p>'.format(esc(block.get("id") or pid), p_idx, rich_inline(p)))
        if block.get("items"):
            ltag = "ol" if block.get("ordered") else "ul"
            lis = "".join("<li>{0}</li>".format(rich_inline(it)) for it in block["items"])
            inner.append('<{0} class="prose-list">{1}</{0}>'.format(ltag, lis))
        return '<div class="nested-callout" id="{0}" data-tone="{1}">{2}</div>'.format(
            esc(block.get("id") or pid), esc(tone), "".join(inner)
        )
    if kind == "bars":
        rows = []
        for r in block.get("rows", []):
            pct = max(0.0, min(100.0, float(r.get("percent", 0))))
            tone = r.get("tone", "primary")
            rows.append(
                '<div class="bar-item">'
                '<div class="bar-meta"><span class="bar-label">{0}</span><span class="bar-value mono">{1}</span></div>'
                '<div class="bar-track"><div class="bar-fill" data-tone="{2}" style="width:{3:.1f}%"></div></div>'
                '</div>'.format(rich_inline(r.get("label", "")), esc(r.get("value", "")), esc(tone), pct)
            )
        return '<div class="bar-group" id="{0}">{1}</div>'.format(esc(block.get("id") or pid), "".join(rows))
    if kind == "topology":
        cols = block.get("columns", [])
        cols_html = []
        for col in cols:
            zones_html = []
            for zone in col.get("zones", []):
                layers_html = []
                for layer in zone.get("layers", []):
                    nodes_html = "".join(
                        '<div class="topo-node{0}"><span class="topo-node-name">{1}</span><span class="topo-node-desc">{2}</span></div>'.format(
                            " is-shared" if n.get("shared") else "",
                            esc(n.get("name", "")),
                            esc(n.get("desc", "")),
                        )
                        for n in layer.get("nodes", [])
                    )
                    lbl = '<div class="topo-layer-label">{0}</div>'.format(esc(layer["label"])) if layer.get("label") else ""
                    layers_html.append(lbl + '<div class="topo-nodes">{0}</div>'.format(nodes_html))
                zones_html.append(
                    '<div class="topo-zone" data-tone="{0}">'
                    '<div class="topo-zone-title">{1}</div>'
                    '{2}'
                    '</div>'.format(esc(zone.get("tone", "info")), esc(zone.get("title", "")), "".join(layers_html))
                )
            cols_html.append('<div class="topology-col">{0}</div>'.format("".join(zones_html)))
        cap = block.get("caption", "")
        cap_html = '<div class="diagram-caption">{0}</div>'.format(esc(cap)) if cap else ""
        return '<div class="topology-wrap" id="{0}" aria-label="{1}"><div class="topology-grid">{2}</div>{3}</div>'.format(
            esc(block.get("id") or pid), esc(block.get("aria_label") or cap or "系统拓扑"), "".join(cols_html), cap_html
        )
    if kind == "table":
        cols = block.get("columns", [])
        col_widths = block.get("col_widths") or []
        rec_col = block.get("recommended_col")
        nowrap_cols = set(block.get("nowrap_cols", []))
        key_cols = set(block.get("key_cols", []))
        colgroup_html = ""
        table_cls = "data-table"
        if col_widths and len(col_widths) == len(cols):
            table_cls = "data-table has-col-widths"
            colgroup_html = "<colgroup>{0}</colgroup>".format(
                "".join('<col style="width:{0}" />'.format(esc(w)) for w in col_widths)
            )
        thead_cells = []
        for c_i, c in enumerate(cols):
            cls_list = []
            if c_i == rec_col:
                cls_list.append("is-recommended")
            if c_i in nowrap_cols:
                cls_list.append("is-nowrap")
            if c_i in key_cols:
                cls_list.append("is-key-col")
            cls_attr = ' class="{0}"'.format(" ".join(cls_list)) if cls_list else ""
            thead_cells.append("<th{0}>{1}</th>".format(cls_attr, esc(c)))
        tbody_rows = []
        for row in block.get("rows", []):
            tds = []
            for c_i, cell in enumerate(row):
                label = cols[c_i] if c_i < len(cols) else ""
                cls_list = []
                if c_i == rec_col:
                    cls_list.append("is-recommended")
                if c_i in nowrap_cols:
                    cls_list.append("is-nowrap")
                if c_i in key_cols:
                    cls_list.append("is-key-col")
                cls_attr = ' class="{0}"'.format(" ".join(cls_list)) if cls_list else ""
                tds.append('<td data-label="{0}"{1}>{2}</td>'.format(esc(label), cls_attr, rich_inline(cell)))
            tbody_rows.append("<tr>{0}</tr>".format("".join(tds)))
        return '<div class="table-wrap"><table class="{0}" id="{1}">{2}<thead><tr>{3}</tr></thead><tbody>{4}</tbody></table></div>'.format(
            table_cls, esc(block.get("id") or pid), colgroup_html, "".join(thead_cells), "".join(tbody_rows)
        )
    if kind == "priorities":
        cards = []
        for p_i, item in enumerate(block.get("items", []), 1):
            cards.append(
                '<div class="priority-block" id="{0}-p{1}">'
                '<span class="priority-step">{2}</span>'
                '<h3>{3}</h3>'
                '<p id="{0}-p{1}-body">{4}</p>'
                '</div>'.format(
                    esc(block.get("id") or pid),
                    p_i,
                    esc(item.get("step", "")),
                    rich_inline(item.get("title", "")),
                    rich_inline(item.get("body", "")),
                )
            )
        return '<div class="priority-grid">{0}</div>'.format("".join(cards))
    if kind == "findings":
        items = block.get("items", [])
        raw_filters = block.get("filters") or [{"id": "all", "label": "全部"}]
        # 自动计算每个筛选分类的真实条数，并过滤掉 0 条空分类，杜绝死筛选按钮
        computed_filters = []
        for f in raw_filters:
            fid_tag = f["id"]
            base_label = _strip_existing_count(f.get("label", fid_tag))
            if fid_tag == "all":
                cnt = len(items)
            else:
                cnt = sum(1 for it in items if fid_tag == it.get("severity") or fid_tag in (it.get("tags") or []))
            if fid_tag == "all" or cnt > 0:
                computed_filters.append({"id": fid_tag, "label": "{0} ({1})".format(base_label, cnt), "count": cnt})

        # 仅当至少存在一个能真正收窄结果的分类时才显示筛选胶囊（避免 全部(2) 与 中危(2) 重复无意义切换）
        show_pills = any(f["id"] != "all" and f["count"] < len(items) for f in computed_filters)
        pills_html = ""
        if show_pills:
            pills = "".join(
                '<button type="button" class="surface-segment{0}" data-finding-filter="{1}" aria-pressed="{2}">{3}</button>'.format(
                    " is-active" if f_i == 0 else "",
                    esc(f["id"]),
                    "true" if f_i == 0 else "false",
                    esc(f["label"]),
                )
                for f_i, f in enumerate(computed_filters)
            )
            pills_html = '<div class="findings-filter-scroll"><div class="surface-choice-group" role="group" aria-label="按问题类别筛选">{0}</div></div>'.format(pills)

        search_row = (
            '<div class="findings-search-row">'
            '<input type="search" id="findingsSearch" class="toolbar-fill findings-search" placeholder="{0}" aria-label="搜索问题关键字" />'
            '<button type="button" id="btnExpandAll" class="toolbar-fill">全部展开</button>'
            '</div>'
        ).format(esc(block.get("search_placeholder", "搜索编号、类名或关键词")))
        toolbar = '<div class="findings-toolbar">{0}{1}</div>'.format(pills_html, search_row) if items else ""

        # 默认展开策略：<= 4 项时全部展开；> 4 项时仅默认展开致命（critical）项，其余折叠保持页面易扫读
        expand_all_default = (len(items) <= 4)

        items_html = []
        for item in items:
            fid = item["id"]
            sev = item.get("severity", "medium")
            sev_label, sev_tone = SEVERITY_META.get(sev, ("提示", "info"))
            tags = " ".join([sev] + list(item.get("tags", [])))
            is_expanded = expand_all_default or (sev == "critical")
            code_html = ""
            if item.get("code_snippet"):
                code_html = "<pre><code>{0}</code></pre>".format(esc(item["code_snippet"]))

            ev_items = item.get("evidence_items")
            if ev_items:
                ev_html = '<ul class="finding-evidence-list" id="finding-{0}-evidence">{1}</ul>{2}'.format(
                    esc(fid),
                    "".join("<li>{0}</li>".format(rich_inline(e)) for e in ev_items),
                    code_html,
                )
            else:
                ev_html = '<p id="finding-{0}-evidence">{1}</p>{2}'.format(
                    esc(fid), rich_inline(item.get("evidence", "")), code_html
                )

            field_rows = [
                '<div class="finding-field">'
                '<div class="finding-field-label">代码/配置证据</div>'
                '<div class="finding-field-body">{0}</div>'
                '</div>'.format(ev_html)
            ]
            for fkey, flabel in (("scenario", "触发场景"), ("impact", "可能后果"), ("fix", "建议处理方向")):
                fval = item.get(fkey, "")
                if not fval:
                    continue
                field_rows.append(
                    '<div class="finding-field">'
                    '<div class="finding-field-label">{0}</div>'
                    '<div class="finding-field-body"><p id="finding-{1}-{2}">{3}</p></div>'
                    '</div>'.format(esc(flabel), esc(fid), esc(fkey), rich_inline(fval))
                )

            items_html.append(
                '<article class="finding-item{0}" id="finding-{1}" data-severity="{2}" data-tags="{3}">'
                '<button type="button" class="list-row finding-trigger" aria-expanded="{4}">'
                '<span class="finding-head-main">'
                '<span class="badge-row">'
                '<span class="status-badge mono">{1}</span>'
                '<span class="status-badge" data-tone="{5}">严重程度：{6}</span>'
                '<span class="status-badge">置信度：{7}</span>'
                '<span class="status-badge">{8}</span>'
                '</span>'
                '<span class="finding-heading">{9}</span>'
                '</span>'
                '<span class="finding-state-text">{10}</span>'
                '</button>'
                '<div class="finding-detail">{11}</div>'
                '</article>'.format(
                    "" if is_expanded else " is-collapsed",
                    esc(fid),
                    esc(sev),
                    esc(tags),
                    "true" if is_expanded else "false",
                    esc(sev_tone),
                    esc(sev_label),
                    esc(item.get("confidence", "高")),
                    esc(item.get("nature", "根因缺陷")),
                    rich_inline(item.get("title", "")),
                    "收起明细" if is_expanded else "展开明细",
                    "".join(field_rows),
                )
            )
        empty = '<div id="findingsEmpty" class="empty-state">当前搜索或筛选条件下无匹配问题，请清空关键词查看全部条目。</div>'
        return toolbar + '<div class="findings-list">{0}</div>'.format("".join(items_html)) + empty
    raise ValueError("未知的模板内容块类型: {0}".format(kind))


def render_report(data):
    guide = data.get("guide") or {}
    for k in ("one_liner", "audience", "takeaway"):
        if not str(guide.get(k, "")).strip():
            raise ValueError("违反 MAP《文档说人话标准》：缺少导读三行字段 guide.{0}".format(k))

    metrics_html = "".join(
        '<span class="metric-item" data-tone="{0}">{1}<strong>{2}</strong></span>'.format(
            esc(m.get("tone", "neutral")), esc(m.get("label", "")), esc(m.get("value", ""))
        )
        for m in data.get("summary_metrics", [])
    )

    nav_items = []
    section_cards = []
    sections = data.get("sections", [])
    for idx, sec in enumerate(sections, 1):
        sid = sec.get("id") or "sec-{0}".format(idx)
        num = "{0:02d}".format(idx)
        nav_right = sec.get("nav_badge", "")
        nav_items.append(
            '<a class="side-nav-item{0}" href="#{1}">'
            '<span class="side-nav-title">{2}. {3}</span>'
            '<span class="side-nav-count">{4}</span>'
            '</a>'.format(
                " is-active" if idx == 1 else "",
                esc(sid),
                idx,
                esc(sec.get("nav_title") or sec.get("title", "")),
                esc(nav_right),
            )
        )
        blocks_html = "".join(render_block(b, sid, b_i) for b_i, b in enumerate(sec.get("blocks", []), 1))
        tag_html = '<span class="section-tag">{0}</span>'.format(esc(sec["tag"])) if sec.get("tag") else ""
        section_cards.append(
            '<section class="surface-card section-card report-section" id="{0}">'
            '<div class="section-head">'
            '<div class="section-head-left"><span class="section-index">{1}</span><h2>{2}</h2></div>'
            '{3}'
            '</div>'
            '{4}'
            '</section>'.format(
                esc(sid),
                num,
                esc(sec.get("title", "")),
                tag_html,
                blocks_html,
            )
        )

    first_nav_title = "1. " + (sections[0].get("nav_title") or sections[0].get("title", "")) if sections else "目录"
    nav_html = "".join(nav_items)

    scope_parts = []
    rcode = str(data.get("review_code") or "").strip()
    rtype = str(data.get("review_type") or "").strip()
    sbound = str(data.get("score_boundary") or "").strip()
    if rcode or rtype:
        code_span = '<span class="review-code-tag">{0}</span>'.format(esc(rcode)) if rcode else ""
        type_text = esc(rtype) if rtype else ""
        sep = " · " if (code_span and type_text) else ""
        scope_parts.append('<span class="review-type-pill">{0}{1}{2}</span>'.format(code_span, sep, type_text))
    if sbound:
        scope_parts.append('<span class="review-boundary-note">口径：{0}</span>'.format(esc(sbound)))
    scope_strip_html = '<div class="review-scope-strip" id="review-scope-strip">{0}</div>'.format("".join(scope_parts)) if scope_parts else ""

    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{page_title}</title>
  <meta name="report-id" content="{report_id}" />
  <meta name="report-version" content="{version}" />
  <meta name="design-framework" content="FW-MAP-ADMIN-v6" />
  <style>
{css}
  </style>
</head>
<body>
  <div class="app-shell" data-app-sidebar-account="map-report-template">
    <div class="workspace-two-col">
      <aside class="side-nav-rail" aria-label="章节导航">
        <nav class="side-nav">
          <div class="side-nav-heading">章节目录</div>
          {nav_html}
        </nav>
      </aside>

      <main class="report-main" data-page="map-review-report">
        <details class="mobile-toc">
          <summary>
            <span>章节目录</span>
            <span id="mobileTocCurrent" class="side-nav-count">{first_nav_title}</span>
          </summary>
          <nav class="mobile-toc-list" aria-label="移动端章节目录">
            {nav_html}
          </nav>
        </details>

        <section class="surface-card" id="report-lead">
          {scope_strip_html}
          <header class="report-lead-header" data-page-header>
            <h1 class="lead-headline">{full_title}</h1>
          </header>
          <div class="lead-meta" id="lead-meta-line">
            <span>编号：<span class="mono">{report_id}</span></span>
            <span>版本：{version}</span>
            <span>日期：{date}</span>
            <span>状态：{status}</span>
            <span>基线：<span class="mono">{baseline}</span></span>
          </div>
          <div class="metric-strip" aria-label="核心评审指标">
            {metrics_html}
          </div>
          <div class="guide-trio" aria-label="导读三行">
            <p id="guide-one-liner"><strong>一句话：</strong>{one_liner}</p>
            <p id="guide-audience"><strong>谁该读：</strong>{audience}</p>
            <p id="guide-takeaway"><strong>读完能做什么：</strong>{takeaway}</p>
          </div>
        </section>

        {section_cards}

        <footer class="report-footer">
          <span>{footer_left}</span>
          <span class="mono">{footer_right}</span>
        </footer>
      </main>
    </div>
  </div>
  <script>
{js}
  </script>
</body>
</html>
""".format(
        page_title=esc(data.get("title", "评审报告")),
        report_id=esc(data.get("report_id", "MAP-REVIEW")),
        version=esc(data.get("version", "v1.0")),
        date=esc(data.get("date", "")),
        status=esc(data.get("status", "已发布")),
        baseline=esc(data.get("baseline", "")),
        full_title=esc(data.get("title", "评审报告")),
        scope_strip_html=scope_strip_html,
        metrics_html=metrics_html,
        nav_html=nav_html,
        first_nav_title=esc(first_nav_title),
        one_liner=rich_inline(guide["one_liner"]),
        audience=rich_inline(guide["audience"]),
        takeaway=rich_inline(guide["takeaway"]),
        section_cards="\n        ".join(section_cards),
        footer_left=esc(data.get("footer_left", "按 MAP 系统设计规范（FW-MAP-ADMIN v6）与《研发质量审查标准》模板生成")),
        footer_right=esc(data.get("footer_right", "Zero-CDN · MAP Web Hosting Compatible")),
        css=MAP_V6_CSS,
        js=MAP_V6_JS,
    )


def _srgb_lum(rgb):
    vals = []
    for v in rgb:
        c = v / 255.0
        vals.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def _blend(fg_rgba, bg_rgb):
    a = fg_rgba[3]
    return [fg_rgba[i] * a + bg_rgb[i] * (1.0 - a) for i in range(3)]


def _contrast(fg_rgb, bg_rgb):
    l1, l2 = _srgb_lum(fg_rgb), _srgb_lum(bg_rgb)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def check_design_html(html_text):
    """机械守卫：逐项检查 FW-MAP-ADMIN v6、托管沙箱兼容与渲染完整度。返回问题列表。"""
    errors = []
    if "<main" not in html_text or "data-page-header" not in html_text:
        errors.append("R-01: 缺少 <main> 或 [data-page-header] 正式骨架标记")

    style_blocks = re.findall(r"<style\b[^>]*>(.*?)</style>", html_text, flags=re.S | re.I)
    inline_styles = re.findall(r'\bstyle="([^"]*)"', html_text, flags=re.I)
    css_surface = "\n".join(style_blocks + inline_styles)
    stripped_tokens = re.sub(r"/\* 颜色开始.*?\*/.*?/\* 颜色结束 \*/", "", css_surface, flags=re.S)
    hardcoded_hex = re.findall(r"(?<![&\w-])#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", stripped_tokens)
    hardcoded_rgb = re.findall(r"\brgba?\s*\(\s*\d", stripped_tokens)
    if hardcoded_hex or hardcoded_rgb:
        errors.append("R-02: 语义变量块之外存在写死的颜色字面量: {0}".format((hardcoded_hex + hardcoded_rgb)[:6]))

    light_bgs = {
        "bg-base": [241, 240, 236],
        "bg-card": [254, 254, 253],
        "bg-tertiary-on-base": _blend([15, 23, 42, 0.08], [241, 240, 236]),
        "nested-on-card": _blend([26, 26, 31, 0.04], [254, 254, 253]),
    }
    light_fgs = {
        "text-primary": [32, 38, 31],
        "text-secondary": [50, 56, 49],
        "text-muted": [77, 85, 77],
        "success": [22, 101, 52],
        "warning": [133, 77, 14],
        "danger": [185, 28, 28],
        "info": [30, 64, 175],
    }
    for bg_name, bg in light_bgs.items():
        for fg_name, fg in light_fgs.items():
            ratio = _contrast(fg, bg)
            if ratio < 4.5:
                errors.append("R-03 (浅色): {0} 在 {1} 上对比度仅 {2:.2f} (<4.5)".format(fg_name, bg_name, ratio))

    dark_base = [20, 20, 24]
    dark_card = _blend([255, 255, 255, 0.08], dark_base)
    dark_nested = _blend([255, 255, 255, 0.05], dark_card)
    dark_fgs = {
        "text-primary": [247, 247, 251],
        "text-secondary": _blend([247, 247, 251, 0.88], dark_nested),
        "text-muted": _blend([247, 247, 251, 0.76], dark_nested),
        "success": [134, 239, 172],
        "warning": [252, 211, 77],
        "danger": [252, 165, 165],
        "info": [147, 197, 253],
    }
    for bg_name, bg in (("dark-base", dark_base), ("dark-card", dark_card), ("dark-nested", dark_nested)):
        for fg_name, fg in dark_fgs.items():
            ratio = _contrast(fg, bg)
            if ratio < 4.5:
                errors.append("R-03 (深色): {0} 在 {1} 上对比度仅 {2:.2f} (<4.5)".format(fg_name, bg_name, ratio))

    emoji_re = re.compile("[\U0001F300-\U0001FAFF\U00002700-\U000027BF\U00002600-\U000026FF]")
    if emoji_re.search(html_text):
        errors.append("R-04: 页面源码包含 emoji 字符")

    body_part = html_text.split("</style>")[-1].split("<script>")[0]
    if len(re.findall(r'class="[^"]*\bmap-btn-primary\b', body_part)) > 1:
        errors.append("R-05: 页面中出现超过 1 个主按钮 (.map-btn-primary)")

    # 正文防二次转义裸标签或双重实体泄露（排除 <pre> 代码块）
    body_no_pre = re.sub(r"<pre>.*?</pre>", "", body_part, flags=re.S)
    leaked_tags = re.findall(r"&lt;/?(?:code|strong|em)&gt;", body_no_pre, re.I)
    if leaked_tags:
        errors.append("RENDER: 正文存在二次转义泄露的原始 HTML 标签（共 {0} 处）".format(len(leaked_tags)))
    double_entities = re.findall(r"&amp;(?:gt|lt|amp|quot|#\d+);", body_no_pre, re.I)
    if double_entities:
        errors.append("RENDER: 正文存在二次转义 HTML 实体（请在 JSON 中直接写原始符号）: {0}".format(double_entities[:5]))

    # 防沙箱 iframe 失效 API（如 window.print() 与 localStorage）
    script_part = html_text.split("<script>")[-1].split("</script>")[0] if "<script>" in html_text else ""
    if "window.print(" in script_part:
        errors.append("MAP-SANDBOX: 禁止在托管页绑定 window.print()（MAP 沙箱 iframe 未授 allow-modals，点击会静默报错）")
    if "localStorage" in html_text:
        errors.append("MAP-HOSTING: 禁止使用 localStorage（iframe 沙箱下会抛异常或失效）")
    if re.search(r'<(?:script|link)\b[^>]+(?:src|href)="https?://', html_text, re.I):
        errors.append("MAP-HOSTING: 禁止依赖外部 CDN 脚本或样式表")

    # 防空筛选按钮 (0)
    zero_filters = re.findall(r'data-finding-filter="[^"]+"[^>]*>[^<]*\(0\)', body_part)
    if zero_filters:
        errors.append("UX-FILTER: 存在 0 条目的无效筛选按钮: {0}".format(zero_filters[:3]))

    # R-27: 不出现键鼠专属操作提示（排除 <pre> 代码块）
    prose_only = re.sub(r"<[^>]+>", " ", body_no_pre)
    mouse_hits = re.findall(r"拖拽|拖到|拖进|右键|悬停|双击|Ctrl|Cmd|⌘|Shift", prose_only)
    if mouse_hits:
        errors.append("R-27: 文案包含依赖鼠标或外接键盘的词汇: {0}".format(sorted(set(mouse_hits))))

    # R-29: 圆角只走 6 档语义变量；LAYOUT-STICKY: 左侧目录列禁止 align-items: start 截断 sticky 轨道
    style_part = html_text.split("<style>")[1].split("</style>")[0] if "<style>" in html_text else ""
    grid_block = re.search(r"\.workspace-two-col\s*\{([^}]*)\}", style_part, flags=re.S)
    if grid_block and re.search(r"align-items\s*:\s*start", grid_block.group(1)):
        errors.append("LAYOUT-STICKY: .workspace-two-col 禁止设置 align-items: start（会截断 <aside> 高度导致章节导航随页面滑走）")
    raw_radii = [
        v.strip()
        for v in re.findall(r"border-radius\s*:\s*([^;}\n]+)", style_part)
        if not (v.strip() == "0" or v.strip().startswith("var(--radius-"))
    ]
    if raw_radii:
        errors.append("R-29: 存在未走 var(--radius-*) 的像素圆角: {0}".format(raw_radii[:5]))

    for label in ("一句话：", "谁该读：", "读完能做什么："):
        if label not in body_part:
            errors.append("READABILITY: 缺少导读三行标签 {0}".format(label))

    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", help="报告 JSON 数据路径")
    ap.add_argument("--output", help="输出 HTML 文件路径")
    ap.add_argument("--check-design", help="对指定 HTML 文件执行 FW-MAP-ADMIN v6 规范静态校验")
    args = ap.parse_args(argv)

    if args.check_design:
        with open(args.check_design, encoding="utf-8") as f:
            content = f.read()
        errs = check_design_html(content)
        if errs:
            for e in errs:
                print("FAIL:", e, file=sys.stderr)
            return 1
        print("PASS: FW-MAP-ADMIN v6 设计规范、双主题对比度、防裸标签泄露、无沙箱死按钮与导读三行检查全部通过")
        return 0

    if not args.input or not args.output:
        ap.error("渲染模式需同时提供 --input <data.json> 与 --output <report.html>")

    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)
    rendered = render_report(data)
    errs = check_design_html(rendered)
    if errs:
        for e in errs:
            print("DESIGN CHECK FAIL:", e, file=sys.stderr)
        return 1
    out_dir = os.path.dirname(os.path.abspath(args.output))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(args.output, "w", encoding="utf-8", newline="\n") as f:
        f.write(rendered)
    print("OK: 已渲染并校验通过 -> {0} ({1} bytes)".format(args.output, len(rendered.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())

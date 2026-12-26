#!/usr/bin/env python3
"""按 MAP 系统设计规范（FW-MAP-ADMIN v6）与《文档说人话标准》渲染单文件零依赖 HTML 评审报告。

支持两类标准评审产物：
1. 架构、安全与代码深度评审报告（11 节穿透式评审 + 根因问题筛选检索 + 双栏批注锚点）
2. 月底各类模板定期评测报告（多模板四维打分 + 漂移台账 + 下月修订动作）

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


def rich_inline(text):
    """允许安全的行内标记：<code>...</code>、<strong>...</strong>、<em>...</em>、<br/>，其余全部转义。"""
    raw = str(text if text is not None else "")
    tokens = []
    pattern = re.compile(r"(<code>.*?</code>|<strong>.*?</strong>|<em>.*?</em>|<br\s*/?>)", re.S)
    pos = 0
    for m in pattern.finditer(raw):
        if m.start() > pos:
            tokens.append(esc(raw[pos:m.start()]))
        tag = m.group(0)
        if tag.startswith("<br"):
            tokens.append("<br/>")
        else:
            m_tag = re.match(r"^<(code|strong|em)>(.*)</\1>$", tag, re.S)
            if m_tag:
                tname, inner = m_tag.group(1), m_tag.group(2)
                tokens.append("<{0}>{1}</{0}>".format(tname, esc(inner)))
            else:
                tokens.append(esc(tag))
        pos = m.end()
    if pos < len(raw):
        tokens.append(esc(raw[pos:]))
    return "".join(tokens)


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
}

html {
  scroll-behavior: smooth;
  -webkit-text-size-adjust: 100%;
}

body {
  margin: 0;
  padding: 16px;
  background: var(--bg-base);
  color: var(--text-primary);
  font-family: var(--font-sans);
  font-size: var(--fs-body);
  line-height: 1.65;
  -webkit-font-smoothing: antialiased;
}

@media (max-width: 767px) {
  body {
    padding: 10px 8px 32px;
  }
}

code, pre, .mono {
  font-family: var(--font-mono);
}

code {
  background: var(--bg-secondary);
  color: var(--text-primary);
  padding: 2px 6px;
  border-radius: var(--radius-tag);
  font-size: var(--fs-control);
  overflow-wrap: anywhere;
}

pre {
  background: var(--nested-block-bg);
  color: var(--text-primary);
  padding: 12px 16px;
  border-radius: var(--radius-control);
  overflow-x: auto;
  font-size: var(--fs-control);
  line-height: 1.55;
  margin: 8px 0;
}

pre code {
  background: transparent;
  padding: 0;
  border-radius: 0;
}

/* R-12: 单行 PageHeader，直接坐在页面上，无外框横条，电脑端控件同为 34px 高 */
.app-shell {
  width: 100%;
}

.page-header {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 34px;
  margin-bottom: 12px;
}

.page-title {
  margin: 0;
  font-size: var(--fs-title);
  font-weight: 600;
  line-height: 1.3;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
}

.page-meta-inline {
  font-size: var(--fs-caption);
  color: var(--text-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.surface-choice-group {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  height: 34px;
  padding: 3px;
  border-radius: var(--radius-control);
  background: var(--bg-secondary);
  flex-shrink: 0;
}

.surface-segment {
  border: 0;
  background: transparent;
  color: var(--text-secondary);
  height: 28px;
  padding: 0 12px;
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

.toolbar-actions {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

/* R-14: 查找框与次要按钮只用一块浅底，聚焦才出边 */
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

.map-btn {
  border: 0;
  height: 34px;
  padding: 0 14px;
  border-radius: var(--radius-control);
  font-family: inherit;
  font-size: var(--fs-control);
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

/* R-05: 一屏最多一个主按钮 */
.map-btn-primary {
  background: var(--button-primary-bg);
  color: var(--button-primary-fg);
}

.toolbar-fill:focus-visible,
.surface-segment:focus-visible,
.map-btn:focus-visible,
.side-nav-item:focus-visible,
.finding-trigger:focus-visible,
.mobile-toc summary:focus-visible {
  outline: 2px solid var(--border-focus);
  outline-offset: 2px;
}

@media (max-width: 1023px) {
  .page-header {
    flex-wrap: wrap;
    gap: 8px;
  }
  .page-meta-inline {
    display: none;
  }
  .header-view-switcher {
    order: 3;
    width: 100%;
    overflow-x: auto;
    justify-content: flex-start;
  }
}

/* 汇总指标条：标题行下的一排小字，不额外套卡片（遵循控制台调性原则 1） */
.metric-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 20px;
  padding: 4px 0 16px;
  font-size: var(--fs-control);
  color: var(--text-secondary);
}

.metric-item strong {
  font-size: var(--fs-body);
  font-weight: 600;
  color: var(--text-primary);
  margin-left: 4px;
}

.metric-item[data-tone="danger"] strong { color: var(--semantic-danger-text); }
.metric-item[data-tone="warning"] strong { color: var(--semantic-warning-text); }
.metric-item[data-tone="success"] strong { color: var(--semantic-success-text); }
.metric-item[data-tone="info"] strong { color: var(--semantic-info-text); }

/* R-13: 左右两栏同一个面，左侧 220px side-nav，无自身底色和竖线，间隔 24px */
.workspace-two-col {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.side-nav {
  position: sticky;
  top: 16px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.side-nav-heading {
  font-size: var(--fs-caption);
  font-weight: 600;
  color: var(--text-muted);
  padding: 4px 10px 8px;
}

/* R-23: 目录一行只有标题加右边一样信息 */
.side-nav-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 32px;
  padding: 4px 10px;
  border-radius: var(--radius-item);
  color: var(--text-secondary);
  text-decoration: none;
  font-size: var(--fs-control);
  font-weight: 500;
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
    border-radius: var(--radius-card);
    margin-bottom: 4px;
  }
  .mobile-toc summary {
    min-height: 44px;
    padding: 0 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: var(--fs-body);
    font-weight: 600;
    cursor: pointer;
    list-style: none;
  }
  .mobile-toc summary::-webkit-details-marker {
    display: none;
  }
  .mobile-toc-list {
    padding: 4px 10px 12px;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .mobile-toc-list .side-nav-item {
    min-height: 44px;
  }
}

.report-main {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

/* R-11 & R-30: 白卡落在暖灰底上，不描边、不投影、不嵌套边框 */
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

.lead-headline {
  margin: 0 0 8px;
  font-size: var(--fs-hero);
  font-weight: 600;
  line-height: 1.35;
  color: var(--text-primary);
}

.lead-meta {
  margin: 0 0 16px;
  font-size: var(--fs-caption);
  color: var(--text-muted);
}

/* 文档说人话标准：导读三行（第一屏十秒入口） */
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
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 12px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--border-faint);
}

.section-head-left {
  display: flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
}

.section-index {
  font-family: var(--font-mono);
  font-size: var(--fs-control);
  font-weight: 600;
  color: var(--text-muted);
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
  white-space: nowrap;
}

.section-card h3 {
  margin: 18px 0 8px;
  font-size: var(--fs-heading);
  font-weight: 600;
  color: var(--text-primary);
}

/* R-18: 正文行宽不超过 760px，表格和画布用满宽度 */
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

/* 正文重点块：nested-block-bg + 12px 圆角 + 单侧语义状态线（无四边描边） */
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

/* 分布条形图 */
.bar-group {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 12px 0;
}

.bar-row {
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr) 150px;
  gap: 12px;
  align-items: center;
  font-size: var(--fs-control);
}

@media (max-width: 767px) {
  .bar-row {
    grid-template-columns: minmax(0, 1fr);
    gap: 4px;
  }
}

.bar-track {
  height: 8px;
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

/* 拓扑图容器与语义 SVG 类（R-02 零硬编码颜色） */
.diagram-surface {
  background: var(--nested-block-bg);
  border-radius: var(--radius-control);
  padding: 16px;
  margin: 14px 0;
}

.diagram-surface svg {
  display: block;
  width: 100%;
  height: auto;
}

.svg-zone-danger { fill: var(--nested-block-bg); stroke: var(--semantic-danger-text); stroke-width: 1.5; stroke-dasharray: 6 4; }
.svg-zone-success { fill: var(--nested-block-bg); stroke: var(--semantic-success-text); stroke-width: 1.5; }
.svg-zone-warning { fill: var(--nested-block-bg); stroke: var(--semantic-warning-text); stroke-width: 1.5; }
.svg-node { fill: var(--bg-card); stroke: var(--border-subtle); stroke-width: 1; }
.svg-node-emph { fill: var(--bg-tertiary); stroke: var(--border-subtle); stroke-width: 1; }
.svg-title-danger { fill: var(--semantic-danger-text); font-size: 13px; font-weight: 600; }
.svg-title-success { fill: var(--semantic-success-text); font-size: 13px; font-weight: 600; }
.svg-title-warning { fill: var(--semantic-warning-text); font-size: 13px; font-weight: 600; }
.svg-label { fill: var(--text-primary); font-size: 12.5px; font-weight: 600; }
.svg-sub { fill: var(--text-muted); font-size: 11px; }

.diagram-caption {
  margin-top: 8px;
  font-size: var(--fs-caption);
  color: var(--text-muted);
}

/* 表格：直接铺开，不套外框卡片，窄屏自动转为纵向键值组避免整页或高块横向溢出 */
.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--fs-body);
  margin: 10px 0;
}

.data-table th,
.data-table td {
  text-align: left;
  vertical-align: top;
  padding: 10px 12px;
  border-bottom: 1px solid var(--border-faint);
}

.data-table thead th {
  font-size: var(--fs-control);
  font-weight: 600;
  color: var(--text-primary);
  background: var(--nested-block-bg);
}

.data-table tbody tr:last-child td {
  border-bottom: 0;
}

.data-table td.is-recommended,
.data-table th.is-recommended {
  background: var(--nested-block-bg);
}

@media (max-width: 767px) {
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
    padding: 10px 0;
    border-bottom: 1px solid var(--border-subtle);
  }
  .data-table tr:last-child {
    border-bottom: 0;
  }
  .data-table td {
    padding: 6px 8px;
    border-bottom: 0;
  }
  .data-table td::before {
    content: attr(data-label);
    display: block;
    font-size: var(--fs-caption);
    font-weight: 600;
    color: var(--text-muted);
    margin-bottom: 2px;
  }
}

/* 问题筛选工具栏（R-14 浅底控件 + SegmentPills） */
.findings-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin: 14px 0;
}

.findings-filter-scroll {
  overflow-x: auto;
  max-width: 100%;
}

.findings-search {
  min-width: 220px;
  flex: 1 1 200px;
}

@media (max-width: 767px) {
  .findings-search,
  .findings-toolbar button.toolbar-fill {
    min-height: 44px;
  }
  .findings-toolbar .surface-choice-group {
    height: auto;
    flex-wrap: wrap;
  }
  .findings-toolbar .surface-segment {
    min-height: 36px;
  }
}

/* 问题条目：无四边描边，采用浅底块 + 左侧严重度状态条 */
.findings-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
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
  padding: 14px 16px;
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
  min-width: 0;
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
  grid-template-columns: 108px minmax(0, 1fr);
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
}

.finding-field-body p {
  margin: 0;
  max-width: 760px;
  color: var(--text-secondary);
}

/* 优先行动网格（无嵌套边框） */
.priority-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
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
}

.priority-block p {
  margin: 0;
  color: var(--text-secondary);
  font-size: var(--fs-body);
}

.empty-state {
  display: none;
  padding: 24px 16px;
  text-align: center;
  background: var(--nested-block-bg);
  border-radius: var(--radius-control);
  color: var(--text-muted);
}

.report-footer {
  margin-top: 8px;
  padding: 16px 4px;
  font-size: var(--fs-caption);
  color: var(--text-muted);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
}

@media print {
  body { background: var(--panel-solid); padding: 0; }
  .side-nav, .mobile-toc, .toolbar-actions, .header-view-switcher, .findings-toolbar { display: none !important; }
  .workspace-two-col { grid-template-columns: 1fr; }
  .finding-item.is-collapsed .finding-detail { display: grid !important; }
}
"""


MAP_V6_JS = """(function () {
  var root = document.documentElement;
  var PREF_KEY = 'mapReportTheme:' + (location.pathname || 'default');
  function readSession(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } }
  function writeSession(k, v) { try { sessionStorage.setItem(k, v); } catch (e) {} }

  var params = new URLSearchParams(location.search || '');
  var forcedTheme = params.get('theme');
  if (forcedTheme === 'light' || forcedTheme === 'dark') {
    root.setAttribute('data-theme', forcedTheme);
  } else {
    var saved = readSession(PREF_KEY);
    if (saved === 'light' || saved === 'dark') root.setAttribute('data-theme', saved);
  }

  function currentTheme() {
    var attr = root.getAttribute('data-theme');
    if (attr === 'light' || attr === 'dark') return attr;
    return (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
  }

  var btnTheme = document.getElementById('btnTheme');
  function syncThemeLabel() {
    if (!btnTheme) return;
    btnTheme.textContent = currentTheme() === 'dark' ? '浅色主题' : '深色主题';
  }
  syncThemeLabel();
  if (btnTheme) {
    btnTheme.addEventListener('click', function () {
      var next = currentTheme() === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      writeSession(PREF_KEY, next);
      syncThemeLabel();
    });
  }

  var btnPrint = document.getElementById('btnPrint');
  if (btnPrint) {
    btnPrint.addEventListener('click', function () {
      window.print();
    });
  }

  /* 顶栏分段视图切换 */
  var viewButtons = Array.prototype.slice.call(document.querySelectorAll('[data-view-filter]'));
  var sections = Array.prototype.slice.call(document.querySelectorAll('.report-section'));
  viewButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var target = btn.getAttribute('data-view-filter') || 'all';
      viewButtons.forEach(function (b) {
        var on = b === btn;
        b.classList.toggle('is-active', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      sections.forEach(function (sec) {
        var group = sec.getAttribute('data-view-group') || 'all';
        sec.style.display = (target === 'all' || group === target) ? '' : 'none';
      });
    });
  });

  /* 问题卡片折叠与展开 */
  var cards = Array.prototype.slice.call(document.querySelectorAll('.finding-item'));
  cards.forEach(function (card) {
    var trigger = card.querySelector('.finding-trigger');
    var stateText = card.querySelector('.finding-state-text');
    if (trigger) {
      trigger.addEventListener('click', function () {
        var collapsed = card.classList.toggle('is-collapsed');
        trigger.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
        if (stateText) stateText.textContent = collapsed ? '展开明细' : '收起明细';
      });
    }
  });

  var btnExpandAll = document.getElementById('btnExpandAll');
  var allCollapsed = false;
  if (btnExpandAll) {
    btnExpandAll.addEventListener('click', function () {
      allCollapsed = !allCollapsed;
      cards.forEach(function (card) {
        card.classList.toggle('is-collapsed', allCollapsed);
        var trigger = card.querySelector('.finding-trigger');
        var stateText = card.querySelector('.finding-state-text');
        if (trigger) trigger.setAttribute('aria-expanded', allCollapsed ? 'false' : 'true');
        if (stateText) stateText.textContent = allCollapsed ? '展开明细' : '收起明细';
      });
      btnExpandAll.textContent = allCollapsed ? '全部展开' : '全部收起';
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

  /* 目录高亮与移动端选章自动收起 */
  var navLinks = Array.prototype.slice.call(document.querySelectorAll('.side-nav-item'));
  var mobileToc = document.querySelector('.mobile-toc');
  var mobileCurrent = document.getElementById('mobileTocCurrent');
  navLinks.forEach(function (link) {
    link.addEventListener('click', function () {
      if (mobileToc && mobileToc.hasAttribute('open')) mobileToc.removeAttribute('open');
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
    }, { rootMargin: '-15% 0px -70% 0px', threshold: 0.01 });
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
                '<div class="bar-row">'
                '<span>{0}</span>'
                '<div class="bar-track"><div class="bar-fill" data-tone="{1}" style="width:{2:.1f}%"></div></div>'
                '<span class="mono">{3}</span>'
                '</div>'.format(rich_inline(r.get("label", "")), esc(tone), pct, esc(r.get("value", "")))
            )
        return '<div class="bar-group" id="{0}">{1}</div>'.format(esc(block.get("id") or pid), "".join(rows))
    if kind == "svg_diagram":
        cap = block.get("caption", "")
        cap_html = '<div class="diagram-caption">{0}</div>'.format(esc(cap)) if cap else ""
        return '<div class="diagram-surface" id="{0}" role="img" aria-label="{1}">{2}{3}</div>'.format(
            esc(block.get("id") or pid), esc(block.get("aria_label") or cap or "架构拓扑图"), block.get("svg", ""), cap_html
        )
    if kind == "table":
        cols = block.get("columns", [])
        rec_col = block.get("recommended_col")
        thead = "".join(
            '<th{0}>{1}</th>'.format(' class="is-recommended"' if c_i == rec_col else "", esc(c))
            for c_i, c in enumerate(cols)
        )
        tbody_rows = []
        for row in block.get("rows", []):
            tds = []
            for c_i, cell in enumerate(row):
                label = cols[c_i] if c_i < len(cols) else ""
                cls = ' class="is-recommended"' if c_i == rec_col else ""
                tds.append('<td data-label="{0}"{1}>{2}</td>'.format(esc(label), cls, rich_inline(cell)))
            tbody_rows.append("<tr>{0}</tr>".format("".join(tds)))
        return '<table class="data-table" id="{0}"><thead><tr>{1}</tr></thead><tbody>{2}</tbody></table>'.format(
            esc(block.get("id") or pid), thead, "".join(tbody_rows)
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
        filters = block.get("filters", [{"id": "all", "label": "全部"}])
        pills = "".join(
            '<button type="button" class="surface-segment{0}" data-finding-filter="{1}" aria-pressed="{2}">{3}</button>'.format(
                " is-active" if f_i == 0 else "",
                esc(f["id"]),
                "true" if f_i == 0 else "false",
                esc(f["label"]),
            )
            for f_i, f in enumerate(filters)
        )
        toolbar = (
            '<div class="findings-toolbar">'
            '<div class="findings-filter-scroll"><div class="surface-choice-group" role="group" aria-label="按问题类别筛选">{0}</div></div>'
            '<input type="search" id="findingsSearch" class="toolbar-fill findings-search" placeholder="{1}" aria-label="搜索问题关键字" />'
            '<button type="button" id="btnExpandAll" class="toolbar-fill">全部收起</button>'
            '</div>'
        ).format(pills, esc(block.get("search_placeholder", "搜索编号、类名、配置或风险词...")))

        items_html = []
        for item in block.get("items", []):
            fid = item["id"]
            sev = item.get("severity", "medium")
            sev_label, sev_tone = SEVERITY_META.get(sev, ("提示", "info"))
            tags = " ".join([sev] + list(item.get("tags", [])))
            code_html = ""
            if item.get("code_snippet"):
                code_html = "<pre><code>{0}</code></pre>".format(esc(item["code_snippet"]))
            fields = [
                ("evidence", "代码/配置证据", item.get("evidence", ""), code_html),
                ("scenario", "触发场景", item.get("scenario", ""), ""),
                ("impact", "可能后果", item.get("impact", ""), ""),
                ("fix", "建议处理方向", item.get("fix", ""), ""),
            ]
            field_rows = []
            for fkey, flabel, fval, extra in fields:
                if not fval and not extra:
                    continue
                field_rows.append(
                    '<div class="finding-field">'
                    '<div class="finding-field-label">{0}</div>'
                    '<div class="finding-field-body"><p id="finding-{1}-{2}">{3}</p>{4}</div>'
                    '</div>'.format(esc(flabel), esc(fid), esc(fkey), rich_inline(fval), extra)
                )
            items_html.append(
                '<article class="finding-item" id="finding-{0}" data-severity="{1}" data-tags="{2}">'
                '<button type="button" class="list-row finding-trigger" aria-expanded="true">'
                '<span class="finding-head-main">'
                '<span class="badge-row">'
                '<span class="status-badge mono">{0}</span>'
                '<span class="status-badge" data-tone="{3}">严重程度：{4}</span>'
                '<span class="status-badge">置信度：{5}</span>'
                '<span class="status-badge">{6}</span>'
                '</span>'
                '<span class="finding-heading">{7}</span>'
                '</span>'
                '<span class="finding-state-text">收起明细</span>'
                '</button>'
                '<div class="finding-detail">{8}</div>'
                '</article>'.format(
                    esc(fid),
                    esc(sev),
                    esc(tags),
                    esc(sev_tone),
                    esc(sev_label),
                    esc(item.get("confidence", "高")),
                    esc(item.get("nature", "根因缺陷")),
                    rich_inline(item.get("title", "")),
                    "".join(field_rows),
                )
            )
        empty = '<div id="findingsEmpty" class="empty-state">当前筛选条件下无匹配问题，请清空搜索词或切换分类查看全部条目。</div>'
        return toolbar + '<div class="findings-list">{0}</div>'.format("".join(items_html)) + empty
    raise ValueError("未知的模板内容块类型: {0}".format(kind))


def render_report(data):
    guide = data.get("guide") or {}
    for k in ("one_liner", "audience", "takeaway"):
        if not str(guide.get(k, "")).strip():
            raise ValueError("违反 MAP《文档说人话标准》：缺少导读三行字段 guide.{0}".format(k))

    view_tabs = data.get("view_tabs") or [
        {"id": "all", "label": "全部章节"},
        {"id": "context", "label": "目标与现状"},
        {"id": "route", "label": "方案与路线"},
        {"id": "findings", "label": "问题与行动"},
    ]
    header_pills = "".join(
        '<button type="button" class="surface-segment{0}" data-view-filter="{1}" aria-pressed="{2}">{3}</button>'.format(
            " is-active" if i == 0 else "",
            esc(tab["id"]),
            "true" if i == 0 else "false",
            esc(tab["label"]),
        )
        for i, tab in enumerate(view_tabs)
    )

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
            '<section class="surface-card section-card report-section" id="{0}" data-view-group="{1}">'
            '<div class="section-head">'
            '<div class="section-head-left"><span class="section-index">{2}</span><h2>{3}</h2></div>'
            '{4}'
            '</div>'
            '{5}'
            '</section>'.format(
                esc(sid),
                esc(sec.get("view_group", "all")),
                num,
                esc(sec.get("title", "")),
                tag_html,
                blocks_html,
            )
        )

    first_nav_title = "1. " + (sections[0].get("nav_title") or sections[0].get("title", "")) if sections else "目录"
    nav_html = "".join(nav_items)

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
    <header class="page-header" data-page-header>
      <span class="page-title" title="{full_title}">{short_title}</span>
      <span class="page-meta-inline mono">{report_id} · {baseline}</span>
      <div class="surface-choice-group header-view-switcher" role="group" aria-label="报告章节视图">
        {header_pills}
      </div>
      <div class="toolbar-actions">
        <button type="button" class="toolbar-fill" id="btnTheme">深色主题</button>
        <button type="button" class="map-btn map-btn-primary" id="btnPrint">{primary_action}</button>
      </div>
    </header>

    <div class="metric-strip" aria-label="核心评审指标">
      {metrics_html}
    </div>

    <div class="workspace-two-col">
      <aside aria-label="章节导航">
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
          <h1 class="lead-headline">{full_title}</h1>
          <p class="lead-meta" id="lead-meta-line">版本：{version} ｜ 日期：{date} ｜ 状态：{status} ｜ 基线：<span class="mono">{baseline}</span></p>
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
        short_title=esc(data.get("short_title") or data.get("title", "评审报告")),
        full_title=esc(data.get("title", "评审报告")),
        primary_action=esc(data.get("primary_action", "打印 / 导出 PDF")),
        header_pills=header_pills,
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
    """机械守卫：逐项检查 FW-MAP-ADMIN v6 与 MAP 托管兼容约束。返回问题列表（空列表代表全部通过）。"""
    errors = []
    if "<main" not in html_text or "data-page-header" not in html_text:
        errors.append("R-01: 缺少 <main> 或 [data-page-header] 正式骨架标记")

    stripped_tokens = re.sub(r"/\* 颜色开始.*?\*/.*?/\* 颜色结束 \*/", "", html_text, flags=re.S)
    hardcoded_hex = re.findall(r"(?<![&\w-])#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", stripped_tokens)
    # 排除锚点 href="#sec-1" 之类（带字母 g-z 的不会匹配 hex，纯 hex 锚点跳过 href="#..."）
    no_href = re.sub(r'href="#[0-9a-fA-F]+"', "", stripped_tokens)
    hardcoded_hex = re.findall(r"(?<![&\w-])#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", no_href)
    hardcoded_rgb = re.findall(r"\brgba?\s*\(\s*\d", no_href)
    if hardcoded_hex or hardcoded_rgb:
        errors.append("R-02: 语义变量块之外存在写死的颜色字面量: {0}".format((hardcoded_hex + hardcoded_rgb)[:6]))

    # R-03: 明暗双主题对比度下限 >= 4.5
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

    if _contrast([255, 255, 255], [63, 93, 69]) < 4.5:
        errors.append("R-03 (浅色): 主按钮文字对比度不足 4.5")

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

    if _contrast([36, 25, 21], [217, 119, 87]) < 4.5:
        errors.append("R-03 (深色): 主按钮文字对比度不足 4.5")

    # R-04: 零 emoji
    emoji_re = re.compile(
        "[\U0001F300-\U0001FAFF\U00002700-\U000027BF\U00002600-\U000026FF]"
    )
    if emoji_re.search(html_text):
        errors.append("R-04: 页面源码包含 emoji 字符")

    # R-05: 最多一个主按钮实例
    body_part = html_text.split("</style>")[-1].split("<script>")[0]
    if len(re.findall(r'class="[^"]*\bmap-btn-primary\b', body_part)) > 1:
        errors.append("R-05: 页面中出现超过 1 个主按钮 (.map-btn-primary)")

    # R-27: 不出现键鼠专属操作提示（排除 <pre><code> 代码证据块）
    prose_only = re.sub(r"<pre>.*?</pre>", "", body_part, flags=re.S)
    prose_only = re.sub(r"<[^>]+>", " ", prose_only)
    mouse_hits = re.findall(r"拖拽|拖到|拖进|右键|悬停|双击|Ctrl|Cmd|⌘|Shift", prose_only)
    if mouse_hits:
        errors.append("R-27: 文案包含依赖鼠标或外接键盘的词汇: {0}".format(sorted(set(mouse_hits))))

    # R-29: 圆角只走 6 档语义变量
    style_part = html_text.split("<style>")[1].split("</style>")[0] if "<style>" in html_text else ""
    raw_radii = [
        v.strip()
        for v in re.findall(r"border-radius\s*:\s*([^;}\n]+)", style_part)
        if not (v.strip() == "0" or v.strip().startswith("var(--radius-"))
    ]
    if raw_radii:
        errors.append("R-29: 存在未走 var(--radius-*) 的像素圆角: {0}".format(raw_radii[:5]))

    # MAP 托管规范：禁 localStorage，禁外部 CDN 脚本/样式，必填导读三行
    if "localStorage" in html_text:
        errors.append("MAP-HOSTING: 禁止使用 localStorage（iframe 沙箱下会抛异常或失效）")
    if re.search(r'<(?:script|link)\b[^>]+(?:src|href)="https?://', html_text, re.I):
        errors.append("MAP-HOSTING: 禁止依赖外部 CDN 脚本或样式表")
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
        print("PASS: FW-MAP-ADMIN v6 设计规范、双主题对比度、导读三行与 MAP 托管兼容性检查全部通过")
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

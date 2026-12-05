# SEO 审计 envelope 报告(audit-data.json 人读摘要)

- 生成时间: 2026-12-04T21:24:05+00:00
- 样本: 5 URL(source_urls 见 audit-data.json;coverage: 基于样本,不可外推到未爬取页面)
- 主分(health_score): 100.0(Excellent)
- AI Search Health(site_audit 样本均值): 79.0/100
- impact 口径: --priority 输入(未覆盖的规则按 severity×受影响面估算)

## Top findings(前 3)
1. [WARN] og 标签缺失 —— 5 URL
2. [WARN] description 缺失/越限 —— 4 URL
3. [WARN] 内容词数异常 —— 3 URL

## Quick wins(高 impact 且易修,至多 3)
1. [WARN] og 标签缺失 —— impact 2.0(估算): 补 og:title/og:description/og:image(image 用绝对 URL)
2. [WARN] title 缺失/越限 —— impact 1.6(priority 输入): title<50 chars:扩到 50-60 chars(保留主关键词,自然语句)(en 市场阈值,本套件口径;Google 对 title/description 无字数要求,按设备宽度截断)
3. [INFO] llms.txt 缺失 —— impact 1.0(估算): 补 /llms.txt(AI 发现层)

## 行动计划

### 立即(本周)(0 项)
- (无)

### 短期(月内)(2 项)
- [WARN] og 标签缺失: 补 og:title/og:description/og:image(image 用绝对 URL)(impact 2.0)
- [WARN] title 缺失/越限: title<50 chars:扩到 50-60 chars(保留主关键词,自然语句)(en 市场阈值,本套件口径;Google 对 title/description 无字数要求,按设备宽度截断)(impact 1.6)

### 持续(7 项)
- [WARN] description 缺失/越限: description<77 chars:扩到 77-155 chars(补齐利益点+CTA)(en 市场阈值,本套件口径;Google 对 title/description 无字数要求,按设备宽度截断)(impact 0.8)
- [WARN] 内容词数异常: thin content<100 词:增补实质内容(模板页除外)【本套件口径,参照 SEO 工具常见阈值;非 Google 规定】(impact 0.4)
- [WARN] 无 JSON-LD: 补 JSON-LD(按页型选 Organization/Article/Breadcrumb 等)(impact 0.4)
- [INFO] llms.txt 缺失: 补 /llms.txt(AI 发现层)(impact 1.0)
- [INFO] X 卡片缺失/不完整: 补 twitter:card/title/description/image(X 会回落用 og:*,补齐更稳)(impact 1.0)
- [INFO] 语义 HTML 比值低: 模板改用语义标签(header/main/article/section)(impact 0.4)
- [INFO] 标题层级跳级: 消除标题跳级(h1→h2→h3 逐级)(impact 0.2)

## 类别明细(人读表格见 findings/<category>.md)
- discoverability: 1 项发现
- rankability: 8 项发现

# SEO / GEO strategy for MotoX Wiki

> Generated 2026-12-05 from onboarding profile v17 and playbook 212f827e00b1. Draft until you approve it in onboarding ring 6.

## 1. Product

- Product lines: Service Manuals; first: Model specifications
- Customers: DIY motorcycle owners & enthusiasts
- What SEO should drive: Brand exposure / organic traffic
- Main competitor: All the spec databases listed; primary market: English only

## 2. Where it stands

- Stage: **Growth** (confirmed)
- Maturity: Technical L3 (partial evidence); Content L2; Authority L1; AI visibility L1; Measurement L2 (partial evidence)
- Weakest area: Authority, AI visibility

## 3. Three strategies

1. **Content map and production line**:Expand the keyword map and topic clusters per product line, Comparison and alternative pages, Content line: brief, write, score, publish, Internal links: orphans and pillars, Programmatic pages pilot (gated)
2. **Links and partnerships**:Links and partnerships: who links to All the spec databases listed but not us
3. **Measurement and attribution**:Attribute organic traffic to 'Brand exposure / organic traffic', Start the weekly ops sheet

## 4. 90-day roadmap

| # | When | Action | Pages | Metric | How to measure |
|---|---|---|---|---|---|
| 1 | Weeks 1-3 | **Expand the keyword map and topic clusters per product line**:Pull GSC terms for Model specifications with impressions but few clicks at positions 8-20, group by intent into clusters, one pillar plus 3-6 supporting pages each | 支柱页、支撑页 | Model specifications 的非品牌点击 | GSC 按页面组过滤,8 周 |
| 6 | Weeks 1-2 | **Attribute organic traffic to 'Brand exposure / organic traffic'**:Attribute 'Brand exposure / organic traffic' by first landing page and channel to page classes; weekly ops ranks by the classes that bring conversions | 测量 | 每个页面类的自然转化 | ga4_api.py;ops.py 的 conversions 数据包 |
| 9 | Weeks 1-13 | **Start the weekly ops sheet**:Run the weekly ops sheet for MotoX Wiki: hard alerts, this week's roadmap item, the single pick; four weeks in a row, watching Model specifications | 测量 | 运营单期数和已读 | project.py ops weekly |
| 3 | Weeks 2-3 | **AI citation monitoring for questions DIY motorcycle owners & enthusiasts ask**:Turn 10-30 questions DIY motorcycle owners & enthusiasts ask AI before buying Model specifications into a citation panel; weekly, see whether MotoX Wiki or All the spec databases listed is cited | 被引用的页 | 引用面板命中率;AI 引荐流量 | citation_panel.py;ai_referral_log.py |
| 2 | Weeks 3-10 | **Links and partnerships: who links to All the spec databases listed but not us**:Use link_intel to find sites and partner pages linking to All the spec databases listed but not MotoX Wiki, rank by relevance to DIY motorcycle owners & enthusiasts, draft outreach (the user sends) | 站外:合作页、资源页 | 引用域数量 | backlink_import.py 月度对比 |
| 4 | Weeks 3-6 | **Comparison and alternative pages**:Build 'MotoX Wiki vs All the spec databases listed' and 'All the spec databases listed alternative' pages for Model specifications; only verifiable facts; say which DIY motorcycle owners & enthusiasts situation each fits | 对比页、替代页 | 对比页的非品牌点击和「Brand exposure / organic traffic」 | GSC + GA4 按页,8 周 |
| 5 | Weeks 4-13 | **Content line: brief, write, score, publish**:Queue Model specifications content by cluster; each piece starts with a brief (intent, which DIY motorcycle owners & enthusiasts questions it answers, which product page it links to) and passes content_score before publishing | 博客 / 指南 | 每月发布篇数;新文 8 周点击 | content_queue.py;GSC |
| 7 | Weeks 4-5 | **Internal links: orphans and pillars**:Run the link graph, connect Model specifications orphans to pillars, link high-weight pages to the product pages that lead to 'Brand exposure / organic traffic' | 支柱页、孤儿页 | 孤儿页数;产品页入链数 | link_graph.py 两次对比 |
| 8 | Weeks 5-10 | **Programmatic pages pilot (gated)**:Where Service Manuals have pattern terms ('X for Y', 'X with Z'), pilot 50-100 pages from real data, scale only after the quality gate passes | 程序化页面 | 试点页收录率和点击 | pseo_batch_gate.py;pseo_cohort.py |
| 10 | Weeks 6-11 | **Next market, starting with Model specifications**:In markets beyond English only that show demand, localize the Model specifications core pages first (not machine translation); expand once hreflang clusters are clean | 多语言核心页 | 新市场非品牌点击 | GSC 按国家;hreflang_cluster.py |

## 5. Metrics for this stage

- 非品牌点击:GSC 非品牌点击,按产品线分
- 自然转化:GA4 organic 的转化(开局第 1 环定的那个)
- AI 引用:AI 引荐流量和引用面板命中率

## 6. What we are not doing, and why

- 已经做完:先修 {product} 的体检 CRITICAL(health.critical=0)

## 7. Unconfirmed assumptions

- Unknown to the user (unconfirmed): team_budget

## 8. Follow-up

- Weekly ops sheet: hard alerts > this week's roadmap item > the single pick (`project.py ops weekly`)
- Review the profile monthly and competitors and strategy quarterly; when the product changes, revisit that ring

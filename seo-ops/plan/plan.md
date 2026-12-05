# SEO / GEO 方案(https://motoxref.com,增长期)

> 生成于 2026-12-05,档案第 17 版;状态 draft。plan.json 的 items 和下面的编号列表是同一份。

## 还没确认的假设(猜测)

- team_budget:用户不知道(未确认)

## 按优先级的建议

1. **按产品线扩关键词版图和主题簇**:从 GSC 拉 Model specifications 有展示没点击、排名 8–20 的词,按意图归成主题簇,每簇定一张支柱页和 3–6 张支撑页
   第 1–3 周;看 Model specifications 的非品牌点击,怎么量:GSC 按页面组过滤,8 周。Expand the keyword map and topic clusters per product line
2. **外链与合作:谁链了 All the spec databases listed 没链我们**:用 link_intel 找链了 All the spec databases listed 却没链 MotoX Wiki 的站和合作页,按 DIY motorcycle owners & enthusiasts 的相关度排,起草外联(用户自己发)
   第 3–10 周;看 引用域数量,怎么量:backlink_import.py 月度对比。Links and partnerships: who links to All the spec databases listed but not us
3. **AI 引用监控:DIY motorcycle owners & enthusiasts 会问的问题**:把 DIY motorcycle owners & enthusiasts 买 Model specifications 之前会问 AI 的 10–30 个问题做成引用面板,每周看 MotoX Wiki 和 All the spec databases listed 谁被引用
   第 2–3 周;看 引用面板命中率;AI 引荐流量,怎么量:citation_panel.py;ai_referral_log.py。AI citation monitoring for questions DIY motorcycle owners & enthusiasts ask
4. **对比页和替代页**:给 Model specifications 做「MotoX Wiki vs All the spec databases listed」和「All the spec databases listed 替代」页,事实只写能核对的,写清适合 DIY motorcycle owners & enthusiasts 的哪种情况
   第 3–6 周;看 对比页的非品牌点击和「Brand exposure / organic traffic」,怎么量:GSC + GA4 按页,8 周。Comparison and alternative pages
5. **内容生产线:brief → 写 → 评分 → 发**:按主题簇排 Model specifications 的内容队列,每篇先出 brief(意图、要回答 DIY motorcycle owners & enthusiasts 的哪些问题、链到哪张产品页),过 content_score 再发
   第 4–13 周;看 每月发布篇数;新文 8 周点击,怎么量:content_queue.py;GSC。Content line: brief, write, score, publish
6. **自然流量到「Brand exposure / organic traffic」的归因**:把「Brand exposure / organic traffic」按首次落地页和渠道归到页面类,每周运营单按带来转化的页类排优先级
   第 1–2 周;看 每个页面类的自然转化,怎么量:ga4_api.py;ops.py 的 conversions 数据包。Attribute organic traffic to 'Brand exposure / organic traffic'
7. **内链:孤儿页和支柱页**:跑链接图,把 Model specifications 的孤儿页接进支柱页,把权重高的页链到「Brand exposure / organic traffic」相关的产品页
   第 4–5 周;看 孤儿页数;产品页入链数,怎么量:link_graph.py 两次对比。Internal links: orphans and pillars
8. **程序化页面试点(过闸门)**:Service Manuals 里有「X 对 Y」「X 用在 Z」这类模式词的,用真实数据做 50–100 页试点,过质量闸门再放量
   第 5–10 周;看 试点页收录率和点击,怎么量:pseo_batch_gate.py;pseo_cohort.py。Programmatic pages pilot (gated)
9. **开每周运营单**:每周跑一次 MotoX Wiki 的运营单:硬告警、本周路线项、只做这一件;连续 4 期,每期看 Model specifications 的数
   第 1–13 周;看 运营单期数和已读,怎么量:project.py ops weekly。Start the weekly ops sheet
10. **下一个市场:Model specifications 先做**:English only 之外有量的市场里,先把 Model specifications 的核心页做本地化(不是机翻),hreflang 成簇再扩
   第 6–11 周;看 新市场非品牌点击,怎么量:GSC 按国家;hreflang_cluster.py。Next market, starting with Model specifications

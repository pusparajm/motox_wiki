# 90 天路线(https://motoxref.com,增长期)

按开始周排;# 是优先级(1 最先)。

| # | 周 | 做什么 | 动哪类页面 | 预期动哪个数 | 怎么量 | 用到的产品事实 |
|---|---|---|---|---|---|---|
| 1 | 第 1–3 周 | **按产品线扩关键词版图和主题簇**:从 GSC 拉 Model specifications 有展示没点击、排名 8–20 的词,按意图归成主题簇,每簇定一张支柱页和 3–6 张支撑页 | 支柱页、支撑页 | Model specifications 的非品牌点击 | GSC 按页面组过滤,8 周 | main_line=Model specifications |
| 6 | 第 1–2 周 | **自然流量到「Brand exposure / organic traffic」的归因**:把「Brand exposure / organic traffic」按首次落地页和渠道归到页面类,每周运营单按带来转化的页类排优先级 | 测量 | 每个页面类的自然转化 | ga4_api.py;ops.py 的 conversions 数据包 | conversion=Brand exposure / organic traffic |
| 9 | 第 1–13 周 | **开每周运营单**:每周跑一次 MotoX Wiki 的运营单:硬告警、本周路线项、只做这一件;连续 4 期,每期看 Model specifications 的数 | 测量 | 运营单期数和已读 | project.py ops weekly | product=MotoX Wiki、main_line=Model specifications |
| 3 | 第 2–3 周 | **AI 引用监控:DIY motorcycle owners & enthusiasts 会问的问题**:把 DIY motorcycle owners & enthusiasts 买 Model specifications 之前会问 AI 的 10–30 个问题做成引用面板,每周看 MotoX Wiki 和 All the spec databases listed 谁被引用 | 被引用的页 | 引用面板命中率;AI 引荐流量 | citation_panel.py;ai_referral_log.py | customers=DIY motorcycle owners & enthusiasts、main_line=Model specifications、product=MotoX Wiki、competitor=All the spec databases listed |
| 2 | 第 3–10 周 | **外链与合作:谁链了 All the spec databases listed 没链我们**:用 link_intel 找链了 All the spec databases listed 却没链 MotoX Wiki 的站和合作页,按 DIY motorcycle owners & enthusiasts 的相关度排,起草外联(用户自己发) | 站外:合作页、资源页 | 引用域数量 | backlink_import.py 月度对比 | competitor=All the spec databases listed、product=MotoX Wiki、customers=DIY motorcycle owners & enthusiasts |
| 4 | 第 3–6 周 | **对比页和替代页**:给 Model specifications 做「MotoX Wiki vs All the spec databases listed」和「All the spec databases listed 替代」页,事实只写能核对的,写清适合 DIY motorcycle owners & enthusiasts 的哪种情况 | 对比页、替代页 | 对比页的非品牌点击和「Brand exposure / organic traffic」 | GSC + GA4 按页,8 周 | main_line=Model specifications、product=MotoX Wiki、competitor=All the spec databases listed、customers=DIY motorcycle owners & enthusiasts、conversion=Brand exposure / organic traffic |
| 5 | 第 4–13 周 | **内容生产线:brief → 写 → 评分 → 发**:按主题簇排 Model specifications 的内容队列,每篇先出 brief(意图、要回答 DIY motorcycle owners & enthusiasts 的哪些问题、链到哪张产品页),过 content_score 再发 | 博客 / 指南 | 每月发布篇数;新文 8 周点击 | content_queue.py;GSC | main_line=Model specifications、customers=DIY motorcycle owners & enthusiasts |
| 7 | 第 4–5 周 | **内链:孤儿页和支柱页**:跑链接图,把 Model specifications 的孤儿页接进支柱页,把权重高的页链到「Brand exposure / organic traffic」相关的产品页 | 支柱页、孤儿页 | 孤儿页数;产品页入链数 | link_graph.py 两次对比 | main_line=Model specifications、conversion=Brand exposure / organic traffic |
| 8 | 第 5–10 周 | **程序化页面试点(过闸门)**:Service Manuals 里有「X 对 Y」「X 用在 Z」这类模式词的,用真实数据做 50–100 页试点,过质量闸门再放量 | 程序化页面 | 试点页收录率和点击 | pseo_batch_gate.py;pseo_cohort.py | lines=Service Manuals |
| 10 | 第 6–11 周 | **下一个市场:Model specifications 先做**:English only 之外有量的市场里,先把 Model specifications 的核心页做本地化(不是机翻),hreflang 成簇再扩 | 多语言核心页 | 新市场非品牌点击 | GSC 按国家;hreflang_cluster.py | main_line=Model specifications、market=English only |

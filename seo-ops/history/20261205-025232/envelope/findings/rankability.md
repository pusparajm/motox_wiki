# findings: rankability

8 项发现;文末 envelope-category-v1 注释行为机器回读数据(--resume 依赖,勿删)

| rule_id | severity | affected | title |
|---|---|---|---|
| og | WARN | 5/5 | og 标签缺失 |
| description | WARN | 4/5 | description 缺失/越限 |
| content | WARN | 3/5 | 内容词数异常 |
| schema | WARN | 1/5 | 无 JSON-LD |
| title | WARN | 1/5 | title 缺失/越限 |
| twitter | INFO | 5/5 | X 卡片缺失/不完整 |
| semantic-html | INFO | 2/5 | 语义 HTML 比值低 |
| headings | INFO | 1/5 | 标题层级跳级 |

## 明细

### og [WARN] 5/5 URL
- description: 命中 5/5 URL(100%);最常见表现: og:image 缺失
- recommendation: 补 og:title/og:description/og:image(image 用绝对 URL)
- affected_urls(5):
  - https://motoxref.com/
  - https://motoxref.com/pages.html
  - https://motoxref.com/pages/contributing.html
  - https://motoxref.com/pages/fastener-torque.html
  - https://motoxref.com/pages/oil-grades.html

### description [WARN] 4/5 URL
- description: 命中 4/5 URL(80%);最常见表现: 159 chars 超上限 155
- recommendation: description<77 chars:扩到 77-155 chars(补齐利益点+CTA)(en 市场阈值,本套件口径;Google 对 title/description 无字数要求,按设备宽度截断)
- affected_urls(4):
  - https://motoxref.com/
  - https://motoxref.com/pages.html
  - https://motoxref.com/pages/contributing.html
  - https://motoxref.com/pages/oil-grades.html

### content [WARN] 3/5 URL
- description: 命中 3/5 URL(60%);最常见表现: 词数 91 <200(soft-thin)
- recommendation: thin content<100 词:增补实质内容(模板页除外)【本套件口径,参照 SEO 工具常见阈值;非 Google 规定】
- affected_urls(3):
  - https://motoxref.com/
  - https://motoxref.com/pages/contributing.html
  - https://motoxref.com/pages/oil-grades.html

### schema [WARN] 1/5 URL
- description: 命中 1/5 URL(20%);最常见表现: 无 JSON-LD
- recommendation: 补 JSON-LD(按页型选 Organization/Article/Breadcrumb 等)
- affected_urls(1):
  - https://motoxref.com/pages.html

### title [WARN] 1/5 URL
- description: 命中 1/5 URL(20%);最常见表现: 61 chars 超上限 60()
- recommendation: title<50 chars:扩到 50-60 chars(保留主关键词,自然语句)(en 市场阈值,本套件口径;Google 对 title/description 无字数要求,按设备宽度截断)
- affected_urls(1):
  - https://motoxref.com/

### twitter [INFO] 5/5 URL
- description: 命中 5/5 URL(100%);最常见表现: twitter 卡片不完整,缺 twitter:image(Ahrefs X (Twitter) card incomplete)
- recommendation: 补 twitter:card/title/description/image(X 会回落用 og:*,补齐更稳)
- affected_urls(5):
  - https://motoxref.com/
  - https://motoxref.com/pages.html
  - https://motoxref.com/pages/contributing.html
  - https://motoxref.com/pages/fastener-torque.html
  - https://motoxref.com/pages/oil-grades.html

### semantic-html [INFO] 2/5 URL
- description: 命中 2/5 URL(40%);最常见表现: 语义 HTML 比值 7.1% <10%(阈值自定,官方未公开)
- recommendation: 模板改用语义标签(header/main/article/section)
- affected_urls(2):
  - https://motoxref.com/
  - https://motoxref.com/pages/fastener-torque.html

### headings [INFO] 1/5 URL
- description: 命中 1/5 URL(20%);最常见表现: H2 仅 1 个(<2)——AI 分块依赖标题层级(H1==1 且 H2>=2)
- recommendation: 消除标题跳级(h1→h2→h3 逐级)
- affected_urls(1):
  - https://motoxref.com/

<!-- envelope-category-v1 {"name":"rankability","findings":[{"rule_id":"og","title":"og 标签缺失","severity":"WARN","description":"命中 5/5 URL(100%);最常见表现: og:image 缺失","recommendation":"补 og:title/og:description/og:image(image 用绝对 URL)","affected_urls":["https://motoxref.com/","https://motoxref.com/pages.html","https://motoxref.com/pages/contributing.html","https://motoxref.com/pages/fastener-torque.html","https://motoxref.com/pages/oil-grades.html"],"affected":5},{"rule_id":"description","title":"description 缺失/越限","severity":"WARN","description":"命中 4/5 URL(80%);最常见表现: 159 chars 超上限 155","recommendation":"description<77 chars:扩到 77-155 chars(补齐利益点+CTA)(en 市场阈值,本套件口径;Google 对 title/description 无字数要求,按设备宽度截断)","affected_urls":["https://motoxref.com/","https://motoxref.com/pages.html","https://motoxref.com/pages/contributing.html","https://motoxref.com/pages/oil-grades.html"],"affected":4},{"rule_id":"content","title":"内容词数异常","severity":"WARN","description":"命中 3/5 URL(60%);最常见表现: 词数 91 <200(soft-thin)","recommendation":"thin content<100 词:增补实质内容(模板页除外)【本套件口径,参照 SEO 工具常见阈值;非 Google 规定】","affected_urls":["https://motoxref.com/","https://motoxref.com/pages/contributing.html","https://motoxref.com/pages/oil-grades.html"],"affected":3},{"rule_id":"schema","title":"无 JSON-LD","severity":"WARN","description":"命中 1/5 URL(20%);最常见表现: 无 JSON-LD","recommendation":"补 JSON-LD(按页型选 Organization/Article/Breadcrumb 等)","affected_urls":["https://motoxref.com/pages.html"],"affected":1},{"rule_id":"title","title":"title 缺失/越限","severity":"WARN","description":"命中 1/5 URL(20%);最常见表现: 61 chars 超上限 60()","recommendation":"title<50 chars:扩到 50-60 chars(保留主关键词,自然语句)(en 市场阈值,本套件口径;Google 对 title/description 无字数要求,按设备宽度截断)","affected_urls":["https://motoxref.com/"],"affected":1},{"rule_id":"twitter","title":"X 卡片缺失/不完整","severity":"INFO","description":"命中 5/5 URL(100%);最常见表现: twitter 卡片不完整,缺 twitter:image(Ahrefs X (Twitter) card incomplete)","recommendation":"补 twitter:card/title/description/image(X 会回落用 og:*,补齐更稳)","affected_urls":["https://motoxref.com/","https://motoxref.com/pages.html","https://motoxref.com/pages/contributing.html","https://motoxref.com/pages/fastener-torque.html","https://motoxref.com/pages/oil-grades.html"],"affected":5},{"rule_id":"semantic-html","title":"语义 HTML 比值低","severity":"INFO","description":"命中 2/5 URL(40%);最常见表现: 语义 HTML 比值 7.1% <10%(阈值自定,官方未公开)","recommendation":"模板改用语义标签(header/main/article/section)","affected_urls":["https://motoxref.com/","https://motoxref.com/pages/fastener-torque.html"],"affected":2},{"rule_id":"headings","title":"标题层级跳级","severity":"INFO","description":"命中 1/5 URL(20%);最常见表现: H2 仅 1 个(<2)——AI 分块依赖标题层级(H1==1 且 H2>=2)","recommendation":"消除标题跳级(h1→h2→h3 逐级)","affected_urls":["https://motoxref.com/"],"affected":1}]} -->

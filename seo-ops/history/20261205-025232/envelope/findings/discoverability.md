# findings: discoverability

1 项发现;文末 envelope-category-v1 注释行为机器回读数据(--resume 依赖,勿删)

| rule_id | severity | affected | title |
|---|---|---|---|
| llms.txt | INFO | 5/5 | llms.txt 缺失 |

## 明细

### llms.txt [INFO] 5/5 URL
- description: 命中 5/5 URL(100%);最常见表现: /llms.txt 不可达(HTTP 404)
- recommendation: 补 /llms.txt(AI 发现层)
- affected_urls(5):
  - https://motoxref.com/
  - https://motoxref.com/pages.html
  - https://motoxref.com/pages/contributing.html
  - https://motoxref.com/pages/fastener-torque.html
  - https://motoxref.com/pages/oil-grades.html

<!-- envelope-category-v1 {"name":"discoverability","findings":[{"rule_id":"llms.txt","title":"llms.txt 缺失","severity":"INFO","description":"命中 5/5 URL(100%);最常见表现: /llms.txt 不可达(HTTP 404)","recommendation":"补 /llms.txt(AI 发现层)","affected_urls":["https://motoxref.com/","https://motoxref.com/pages.html","https://motoxref.com/pages/contributing.html","https://motoxref.com/pages/fastener-torque.html","https://motoxref.com/pages/oil-grades.html"],"affected":5}]} -->

# Playwright 全自动爬虫设计文档

**日期**: 2025-03-22
**目标**: 使用 Python 和 Playwright 构建全站爬虫

---

## 1. 架构设计

### 1.1 Agent Team 结构

```
┌─────────────────────────────────────────────────────────────┐
│  Team: spider-team (爬虫开发团队)                              │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────┐         ┌─────────────┐         ┌────────┐ │
│  │   Lead      │────────▶│  Developer  │         │ Tester │ │
│  │  (teamlead) │         │ (developer) │◀────────│        │ │
│  └─────────────┘         └─────────────┘         └────────┘ │
│        │                                                ▲     │
│        └────────────────────────────────────────────────┘     │
│                     任务分配与结果汇报                         │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 项目结构

```
spider/
├── src/
│   ├── crawler.py          # 主爬虫类（Playwright）
│   ├── page_handler.py     # 页面处理器
│   ├── network_monitor.py  # 网络请求监控
│   ├── sitemap_parser.py   # Sitemap 解析
│   └── storage.py          # 数据存储
├── output/                  # 输出目录
│   ├── logs/               # 请求/响应日志
│   ├── pages/              # HTML 页面
│   ├── data/               # 结构化数据
│   └── sitemap.json        # 站点地图
├── tests/
│   └── test_crawler.py
├── requirements.txt
└── main.py                  # 入口文件
```

### 1.3 技术栈

- **Python 3.10+**
- **Playwright**：浏览器自动化
- **aiohttp**：异步 HTTP（用于 sitemap 获取）
- **BeautifulSoup4**：HTML 解析
- **orjson**：高性能 JSON

---

## 2. 核心组件设计

### 2.1 Crawler（主爬虫）

```python
class Crawler:
    """
    主爬虫类，负责：
    - 初始化 Playwright
    - 管理爬取队列
    - 协调各个组件
    """
    async def crawl(url: str, max_depth: int)
    async def shutdown()
```

### 2.2 NetworkMonitor（网络监控）

```python
class NetworkMonitor:
    """
    监控所有网络请求
    - 记录 request/response
    - 捕获 headers、body、timing
    """
    def on_request(request)
    def on_response(response)
    def save_logs()
```

### 2.3 SitemapParser（站点地图解析）

```python
class SitemapParser:
    """
    解析 sitemap.xml
    - 支持 XML sitemap
    - 支持 sitemap index
    - 递归解析嵌套 sitemap
    """
    async def parse(url: str) -> List[str]
```

### 2.4 Storage（数据存储）

```python
class Storage:
    """
    统一存储接口
    - save_page()：保存 HTML
    - save_logs()：保存请求日志
    - save_sitemap()：保存站点地图
    """
    def save_page(url: str, html: str)
    def save_logs(logs: List[Log])
    def save_sitemap(sitemap: dict)
```

### 2.5 PageHandler（页面处理）

```python
class PageHandler:
    """
    页面内容处理
    - 提取链接
    - 提取资源（图片、CSS、JS）
    - 去重处理
    """
    def extract_links(page) -> Set[str]
    def extract_resources(page) -> List[Resource]
```

---

## 3. 数据流与协作流程

### 3.1 数据流

```
目标网站 → Crawler → NetworkMonitor → Storage
                 ↓
            PageHandler → 链接队列
                 ↑
            SitemapParser
```

### 3.2 Agent Team 协作流程

1. **Lead Agent**：创建任务列表，分配任务
2. **Developer Agent**：实现各组件代码
3. **Tester Agent**：编写测试，验证功能

### 3.3 任务分配

| Agent | 任务 |
|-------|------|
| Lead | 创建项目结构、分配任务、代码审查 |
| Developer | 实现 crawler.py, network_monitor.py, storage.py 等 |
| Tester | 编写测试用例、验证爬虫功能 |

---

## 4. 错误处理

| 场景 | 处理方式 |
|------|----------|
| 网络超时 | 重试 3 次，间隔递增 |
| 反爬虫 | 随机 User-Agent，随机延迟 1-3 秒 |
| 异常页面 | 记录错误日志，继续爬取其他页面 |
| 磁盘满 | 发送告警，暂停爬取 |

---

## 5. 输出格式

### 5.1 请求/响应日志 (logs/)

```json
{
  "url": "https://example.com",
  "timestamp": "2025-03-22T10:00:00Z",
  "requests": [
    {
      "method": "GET",
      "url": "https://example.com/style.css",
      "headers": {...},
      "response": {
        "status": 200,
        "headers": {...},
        "body_size": 12345
      }
    }
  ]
}
```

### 5.2 站点地图 (sitemap.json)

```json
{
  "base_url": "https://example.com",
  "pages": [
    {
      "url": "https://example.com/page1",
      "title": "Page 1",
      "links": ["https://example.com/page2"],
      "resources": ["https://example.com/image1.jpg"]
    }
  ]
}
```

---

## 6. 成功标准

- [ ] 成功爬取全站所有页面
- [ ] 记录所有网络请求和响应
- [ ] 生成完整的站点地图
- [ ] 通过单元测试
- [ ] 支持反爬虫应对机制

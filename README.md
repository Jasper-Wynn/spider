# AI Spider

基于 Playwright 的异步网络爬虫，支持动态页面、网络监控、数据导出。

## 功能特性

- **动态页面爬取** - 使用 Playwright 处理 JavaScript 渲染的页面
- **网络监控** - 记录所有请求/响应，包括 headers、body、timing
- **智能提取** - 自动提取链接、图片、CSS、JS 等资源
- **Sitemap 解析** - 支持 XML sitemap 和嵌套 sitemap index
- **数据导出** - 支持导出到 Excel 格式
- **异步处理** - 高性能并发爬取

## 安装

```bash
# 安装依赖
pip install -r requirements.txt

# 安装 Playwright 浏览器
playwright install chromium
```

## 项目结构

```
spider/
├── src/
│   ├── network_monitor.py   # 网络监控
│   ├── storage.py           # 数据存储
│   ├── page_handler.py      # 页面处理
│   └── sitemap_parser.py    # Sitemap 解析
├── tests/
│   └── test_crawler.py      # 测试用例
├── output/                  # 输出目录
│   ├── pages/              # HTML 页面
│   ├── logs/               # 网络日志
│   └── data/               # 站点地图
└── requirements.txt
```

## 使用方法

### 运行测试

```bash
pytest tests/test_crawler.py -v
```

### 基本用法示例

```python
import asyncio
from playwright.async_api import async_playwright
from src.network_monitor import NetworkMonitor
from src.storage import Storage
from src.page_handler import PageHandler

async def crawl(url: str):
    storage = Storage("output")
    monitor = NetworkMonitor()
    handler = PageHandler(url)

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()

        # 设置网络监控
        page.on("request", lambda r: monitor.on_request(r))
        page.on("response", lambda r: monitor.on_response(r))

        # 访问页面
        await page.goto(url)

        # 获取内容
        html = await page.content()

        # 保存页面
        storage.save_page(url, html)

        # 提取链接
        links = handler.extract_links(html, url)
        print(f"Found {len(links)} links")

        # 保存日志
        logs = monitor.get_logs()
        storage.save_logs(url, logs)

        await browser.close()

# 运行
asyncio.run(crawl("https://example.com"))
```

### 解析 Sitemap

```python
import asyncio
from src.sitemap_parser import SitemapParser

async def parse_sitemap(sitemap_url: str):
    parser = SitemapParser()
    urls = await parser.parse(sitemap_url)
    print(f"Found {len(urls)} URLs")
    return urls

# 运行
asyncio.run(parse_sitemap("https://example.com/sitemap.xml"))
```

## 输出格式

### 页面存储
- 文件名: `{hash}.html`
- 位置: `output/pages/`

### 网络日志
- 文件名: `{hash}_log.json`
- 格式: JSON
- 位置: `output/logs/`

### 站点地图
- 文件名: `sitemap.json`
- 格式: JSON
- 位置: `output/data/`

## 依赖项

- **playwright** 1.56.0 - 浏览器自动化
- **aiohttp** 3.11.11 - 异步 HTTP
- **beautifulsoup4** 4.12.3 - HTML 解析
- **orjson** 3.10.15 - JSON 序列化
- **openpyxl** 3.1.5 - Excel 导出

## License

MIT

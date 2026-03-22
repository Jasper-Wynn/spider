"""
主爬虫模块 - Playwright 全自动爬虫
"""
import asyncio
import logging
from typing import Set, List, Dict, Any, Optional
from urllib.parse import urlparse
from playwright.async_api import async_playwright, Browser, Page, BrowserContext
import random

from .network_monitor import NetworkMonitor
from .page_handler import PageHandler
from .sitemap_parser import SitemapParser
from .storage import Storage, LogEntry
from .excel_exporter import ExcelExporter

logger = logging.getLogger(__name__)


class Crawler:
    """
    主爬虫类，负责：
    - 初始化 Playwright
    - 管理爬取队列
    - 协调各个组件
    """

    # User-Agent 列表（反爬虫）
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    ]

    def __init__(
        self,
        base_url: str,
        output_dir: str = "output",
        max_depth: int = 3,
        max_pages: int = 1000,
        headless: bool = True,
        delay_range: tuple = (1, 3)
    ):
        """
        初始化爬虫

        Args:
            base_url: 起始 URL
            output_dir: 输出目录
            max_depth: 最大爬取深度
            max_pages: 最大页面数量
            headless: 是否无头模式
            delay_range: 请求延迟范围（秒）
        """
        self.base_url = base_url
        self.output_dir = output_dir
        self.max_depth = max_depth
        self.max_pages = max_pages
        self.headless = headless
        self.delay_range = delay_range

        # 组件初始化
        self.storage = Storage(output_dir)
        self.network_monitor = NetworkMonitor()
        self.sitemap_parser = SitemapParser()
        self.page_handler = PageHandler(base_url)
        self.excel_exporter = ExcelExporter(output_dir)

        # 爬取状态
        self._queue: asyncio.Queue = asyncio.Queue()
        self._visited: Set[str] = set()
        self._in_progress: Set[str] = set()
        self._page_count = 0
        self._should_stop = False

        # Playwright
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None

        # 日志配置
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

    async def start(self) -> None:
        """启动爬虫"""
        logger.info(f"Starting crawler for {self.base_url}")

        self._playwright = await async_playwright().start()

        # 启动浏览器
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=["--no-sandbox", "--disable-setuid-sandbox"]
        )

        # 创建上下文（使用随机 User-Agent）
        user_agent = random.choice(self.USER_AGENTS)
        self._context = await self._browser.new_context(
            user_agent=user_agent,
            viewport={"width": 1920, "height": 1080},
            java_script_enabled=True
        )

        logger.info("Browser started successfully")

    async def crawl(self, url: Optional[str] = None, use_sitemap: bool = True) -> Dict[str, Any]:
        """
        开始爬取

        Args:
            url: 起始 URL（默认使用 base_url）
            use_sitemap: 是否使用 sitemap

        Returns:
            爬取统计信息
        """
        start_url = url or self.base_url

        await self.start()

        # 尝试从 sitemap 获取 URL
        if use_sitemap:
            sitemap_urls = await self._discover_from_sitemap()
            for sitemap_url in sitemap_urls:
                if self._should_stop:
                    break
                try:
                    urls = await self.sitemap_parser.parse(sitemap_url, self.base_url)
                    for u in urls[:self.max_pages]:  # 限制数量
                        if u not in self._visited:
                            await self._queue.put((u, 0))  # (url, depth)
                except Exception as e:
                    logger.warning(f"Failed to parse sitemap {sitemap_url}: {e}")

        # 添加起始 URL
        if start_url not in self._visited:
            await self._queue.put((start_url, 0))

        # 创建爬取任务
        tasks = []
        for i in range(3):  # 并发爬取
            task = asyncio.create_task(self._crawl_worker(f"worker-{i}"))
            tasks.append(task)

        # 等待所有任务完成
        await self._queue.join()
        self._should_stop = True

        # 取消任务
        for task in tasks:
            task.cancel()

        # 等待取消完成
        await asyncio.gather(*tasks, return_exceptions=True)

        await self.shutdown()

        return self._get_stats()

    async def _discover_from_sitemap(self) -> List[str]:
        """发现 sitemap URL"""
        sitemaps = await self.sitemap_parser.discover_sitemaps(self.base_url)
        if sitemaps:
            logger.info(f"Found sitemaps: {sitemaps}")
        else:
            logger.info("No sitemaps found, will crawl from base URL")
        return sitemaps

    async def _crawl_worker(self, worker_name: str) -> None:
        """爬取工作协程"""
        while not self._should_stop and self._page_count < self.max_pages:
            try:
                # 获取任务
                url, depth = await asyncio.wait_for(self._queue.get(), timeout=5.0)

                # 检查是否已访问
                if url in self._visited or url in self._in_progress:
                    self._queue.task_done()
                    continue

                # 检查深度
                if depth > self.max_depth:
                    self._queue.task_done()
                    continue

                self._in_progress.add(url)

                logger.info(f"[{worker_name}] Crawling: {url} (depth: {depth})")

                # 爬取页面
                await self._crawl_page(url, depth)

                self._visited.add(url)
                self._in_progress.remove(url)
                self._page_count += 1
                self._queue.task_done()

                # 随机延迟（反爬虫）
                delay = random.uniform(*self.delay_range)
                await asyncio.sleep(delay)

            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"[{worker_name}] Error: {e}")
                self._queue.task_done()

    async def _crawl_page(self, url: str, depth: int) -> None:
        """
        爬取单个页面

        Args:
            url: 页面 URL
            depth: 当前深度
        """
        page = None
        try:
            page = await self._context.new_page()

            # 设置网络监控
            page.on("request", lambda r: self.network_monitor.on_request(r))
            page.on("response", lambda r: self.network_monitor.on_response(r))

            # 导航到页面
            response = await page.goto(url, wait_until="networkidle", timeout=30000)

            if not response:
                logger.warning(f"No response for {url}")
                return

            if response.status >= 400:
                logger.warning(f"Error status {response.status} for {url}")
                return

            # 获取页面内容
            html = await page.content()

            # 保存页面
            self.storage.save_page(url, html)

            # 提取元信息
            meta = self.page_handler.extract_meta(html, url)

            # 提取链接
            links = self.page_handler.extract_links(html, url)
            for link in links:
                if link not in self._visited and link not in self._in_progress:
                    await self._queue.put((link, depth + 1))

            # 提取资源
            resources = self.page_handler.extract_resources(html, url)

            # 保存日志
            logs = self.network_monitor.get_logs()
            log_entries = [
                LogEntry(
                    method=log["method"],
                    url=log["url"],
                    headers=log["headers"],
                    status=log.get("response", {}).get("status"),
                    response_headers=log.get("response", {}).get("headers"),
                    body_size=log.get("response", {}).get("body_size"),
                    timestamp=log["timestamp"],
                    timing=log.get("response", {}).get("timing")
                )
                for log in logs
            ]
            self.storage.save_logs(url, log_entries)

            # 追加到站点地图
            page_data = {
                "url": url,
                "title": meta.get("title", ""),
                "description": meta.get("description", ""),
                "links": list(links),
                "resources": [r["url"] for r in resources],
                "depth": depth
            }
            self.storage.append_to_sitemap(self.base_url, [page_data])

            # 重置监控
            self.network_monitor.reset()

        except Exception as e:
            logger.error(f"Error crawling {url}: {e}")
        finally:
            if page:
                await page.close()

    def _get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        sitemap = self.storage.load_sitemap()
        return {
            "base_url": self.base_url,
            "pages_crawled": self._page_count,
            "pages_queued": self._queue.qsize(),
            "pages_in_sitemap": len(sitemap.get("pages", [])) if sitemap else 0,
            "network_stats": self.network_monitor.get_stats()
        }

    async def shutdown(self) -> None:
        """关闭爬虫"""
        logger.info("Shutting down crawler...")

        if self._context:
            await self._context.close()

        if self._browser:
            await self._browser.close()

        if self._playwright:
            await self._playwright.stop()

        logger.info("Crawler shutdown complete")

    def stop(self) -> None:
        """停止爬取"""
        self._should_stop = True

    def export_to_excel(self, filename: str = None) -> str:
        """
        导出爬取结果到 Excel

        Args:
            filename: 输出文件名（可选）

        Returns:
            导出文件路径
        """
        return self.excel_exporter.export_from_storage(
            self.storage,
            self.network_monitor,
            filename
        )

"""
Sitemap 解析模块 - 解析 XML sitemap
"""
import aiohttp
from typing import List, Set
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
import logging

logger = logging.getLogger(__name__)


class SitemapParser:
    """
    解析 sitemap.xml
    - 支持 XML sitemap
    - 支持 sitemap index
    - 递归解析嵌套 sitemap
    """

    def __init__(self, timeout: int = 30, max_sitemaps: int = 100):
        """
        初始化 Sitemap 解析器

        Args:
            timeout: 请求超时时间（秒）
            max_sitemaps: 最大解析 sitemap 数量
        """
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.max_sitemaps = max_sitemaps
        self._visited_sitemaps: Set[str] = set()

    async def parse(self, sitemap_url: str, base_url: str = "") -> List[str]:
        """
        解析 sitemap

        Args:
            sitemap_url: sitemap URL
            base_url: 基础 URL，用于解析相对路径

        Returns:
            URL 列表
        """
        urls: List[str] = []
        await self._parse_recursive(sitemap_url, urls, base_url)
        return urls

    async def _parse_recursive(self, sitemap_url: str, urls: List[str], base_url: str) -> None:
        """
        递归解析 sitemap

        Args:
            sitemap_url: 当前 sitemap URL
            urls: 收集的 URL 列表
            base_url: 基础 URL
        """
        # 防止循环和超出限制
        if sitemap_url in self._visited_sitemaps:
            logger.warning(f"Sitemap already visited: {sitemap_url}")
            return

        if len(self._visited_sitemaps) >= self.max_sitemaps:
            logger.warning(f"Reached max sitemaps limit: {self.max_sitemaps}")
            return

        self._visited_sitemaps.add(sitemap_url)

        try:
            async with aiohttp.ClientSession(timeout=self.timeout) as session:
                async with session.get(sitemap_url) as response:
                    if response.status != 200:
                        logger.error(f"Failed to fetch sitemap: {sitemap_url} - Status: {response.status}")
                        return

                    content = await response.text()
                    soup = BeautifulSoup(content, "xml")

                    # 检查是否是 sitemap index
                    sitemap_tags = soup.find_all("sitemap")
                    if sitemap_tags:
                        # Sitemap index - 递归解析子 sitemap
                        for tag in sitemap_tags:
                            loc = tag.find("loc")
                            if loc and loc.text:
                                sub_sitemap_url = self._normalize_url(loc.text, base_url)
                                await self._parse_recursive(sub_sitemap_url, urls, base_url)
                    else:
                        # 普通 sitemap - 提取 URL
                        url_tags = soup.find_all("url")
                        for tag in url_tags:
                            loc = tag.find("loc")
                            if loc and loc.text:
                                url = self._normalize_url(loc.text, base_url)
                                urls.append(url)

                        # 也提取图片等其他资源
                        image_tags = soup.find_all("image:image")
                        for tag in image_tags:
                            loc = tag.find("image:loc")
                            if loc and loc.text:
                                url = self._normalize_url(loc.text, base_url)
                                urls.append(url)

                    logger.info(f"Parsed sitemap: {sitemap_url} - Found {len(urls)} URLs total")

        except aiohttp.ClientError as e:
            logger.error(f"Network error fetching sitemap {sitemap_url}: {e}")
        except Exception as e:
            logger.error(f"Error parsing sitemap {sitemap_url}: {e}")

    def _normalize_url(self, url: str, base_url: str) -> str:
        """
        规范化 URL

        Args:
            url: 原始 URL
            base_url: 基础 URL

        Returns:
            规范化后的 URL
        """
        # 移除 fragment
        parsed = urlparse(url)
        clean_url = parsed._replace(fragment="").geturl()

        # 如果是相对 URL，使用 base_url
        if base_url and not parsed.scheme:
            clean_url = urljoin(base_url, clean_url)

        return clean_url

    def reset(self) -> None:
        """重置解析器状态"""
        self._visited_sitemaps.clear()

    async def discover_sitemaps(self, base_url: str) -> List[str]:
        """
        尝试发现 sitemap URL

        Args:
            base_url: 基础 URL

        Returns:
            发现的 sitemap URL 列表
        """
        sitemaps = []

        # 常见的 sitemap 位置
        common_paths = [
            "/sitemap.xml",
            "/sitemap_index.xml",
            "/sitemaps.xml",
            "/wp-sitemap.xml",
        ]

        parsed_base = urlparse(base_url)
        domain = f"{parsed_base.scheme}://{parsed_base.netloc}"

        async with aiohttp.ClientSession(timeout=self.timeout) as session:
            for path in common_paths:
                sitemap_url = domain + path
                try:
                    async with session.head(sitemap_url) as response:
                        if response.status == 200:
                            # 检查 content type
                            content_type = response.headers.get("content-type", "")
                            if "xml" in content_type.lower() or response.status == 200:
                                sitemaps.append(sitemap_url)
                except Exception:
                    continue

        return sitemaps

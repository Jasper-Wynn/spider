"""
页面处理模块 - 提取链接和资源
"""
from typing import Set, List, Dict, Any, Optional
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
import logging
import re

logger = logging.getLogger(__name__)


@dataclass
class Resource:
    """资源信息"""
    url: str
    type: str  # image, script, stylesheet, etc.
    size: Optional[int] = None


class PageHandler:
    """
    页面内容处理
    - 提取链接
    - 提取资源（图片、CSS、JS）
    - 去重处理
    """

    def __init__(self, base_url: str, allowed_domains: Optional[Set[str]] = None):
        """
        初始化页面处理器

        Args:
            base_url: 基础 URL，用于解析相对路径
            allowed_domains: 允许的域名集合（用于限制爬取范围）
        """
        self.base_url = base_url
        self.allowed_domains = allowed_domains or {self._extract_domain(base_url)}
        self._seen_urls: Set[str] = set()

    def _extract_domain(self, url: str) -> str:
        """提取域名"""
        parsed = urlparse(url)
        return parsed.netloc

    def _normalize_url(self, url: str) -> str:
        """
        规范化 URL

        Args:
            url: 原始 URL

        Returns:
            规范化后的 URL
        """
        # 解析相对路径
        parsed = urlparse(url)
        if not parsed.scheme:
            url = urljoin(self.base_url, url)

        # 移除 fragment
        parsed = urlparse(url)
        clean_url = parsed._replace(fragment="").geturl()

        # 移除尾部斜杠（除了根路径）
        if clean_url.endswith("/") and clean_url != self.base_url.rstrip("/") + "/":
            clean_url = clean_url.rstrip("/")

        # 转换为小写（路径和域名）
        parsed = urlparse(clean_url)
        normalized = parsed._replace(
            netloc=parsed.netloc.lower(),
            path=parsed.path.lower() if parsed.path else ""
        ).geturl()

        return normalized

    def _is_valid_url(self, url: str) -> bool:
        """
        检查 URL 是否有效

        Args:
            url: 待检查的 URL

        Returns:
            是否有效
        """
        try:
            parsed = urlparse(url)

            # 必须有 scheme 和 netloc
            if not parsed.scheme or not parsed.netloc:
                return False

            # 只允许 http/https
            if parsed.scheme not in ("http", "https"):
                return False

            # 检查域名限制
            if parsed.netloc not in self.allowed_domains:
                return False

            # 排除常见文件类型
            excluded_extensions = {
                ".pdf", ".zip", ".tar", ".gz", ".rar",
                ".exe", ".dmg", ".iso",
                ".mp4", ".avi", ".mov", ".wmv",
                ".mp3", ".wav", ".flac",
                ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"
            }
            path_lower = parsed.path.lower()
            if any(path_lower.endswith(ext) for ext in excluded_extensions):
                return False

            return True

        except Exception:
            return False

    def _is_same_domain(self, url: str) -> bool:
        """检查 URL 是否属于同一域名"""
        try:
            domain = self._extract_domain(url)
            return domain in self.allowed_domains
        except Exception:
            return False

    def extract_links(self, html: str, current_url: str) -> Set[str]:
        """
        提取页面中的所有链接

        Args:
            html: HTML 内容
            current_url: 当前页面 URL

        Returns:
            去重后的 URL 集合
        """
        links: Set[str] = set()

        try:
            soup = BeautifulSoup(html, "html.parser")

            # 提取所有 <a> 标签
            for tag in soup.find_all("a", href=True):
                href = tag["href"]
                url = self._normalize_url(href)

                if self._is_valid_url(url) and url not in self._seen_urls:
                    links.add(url)
                    self._seen_urls.add(url)

        except Exception as e:
            logger.error(f"Error extracting links from {current_url}: {e}")

        return links

    def extract_resources(self, html: str, current_url: str) -> List[Dict[str, Any]]:
        """
        提取页面中的所有资源

        Args:
            html: HTML 内容
            current_url: 当前页面 URL

        Returns:
            资源列表
        """
        resources: List[Dict[str, Any]] = []

        try:
            soup = BeautifulSoup(html, "html.parser")

            # 提取图片
            for tag in soup.find_all("img", src=True):
                src = tag["src"]
                url = self._normalize_url(src)
                resources.append({
                    "url": url,
                    "type": "image",
                    "tag": "img"
                })

            # 提取 CSS
            for tag in soup.find_all("link", rel="stylesheet"):
                href = tag.get("href")
                if href:
                    url = self._normalize_url(href)
                    resources.append({
                        "url": url,
                        "type": "stylesheet",
                        "tag": "link"
                    })

            # 提取 JavaScript
            for tag in soup.find_all("script", src=True):
                src = tag["src"]
                url = self._normalize_url(src)
                resources.append({
                    "url": url,
                    "type": "script",
                    "tag": "script"
                })

            # 提取视频
            for tag in soup.find_all("video"):
                src = tag.get("src")
                if src:
                    url = self._normalize_url(src)
                    resources.append({
                        "url": url,
                        "type": "video",
                        "tag": "video"
                    })
                for source in tag.find_all("source", src=True):
                    url = self._normalize_url(source["src"])
                    resources.append({
                        "url": url,
                        "type": "video",
                        "tag": "source"
                    })

            # 提取音频
            for tag in soup.find_all("audio"):
                src = tag.get("src")
                if src:
                    url = self._normalize_url(src)
                    resources.append({
                        "url": url,
                        "type": "audio",
                        "tag": "audio"
                    })

            # 提取 iframe
            for tag in soup.find_all("iframe", src=True):
                src = tag["src"]
                url = self._normalize_url(src)
                resources.append({
                    "url": url,
                    "type": "iframe",
                    "tag": "iframe"
                })

        except Exception as e:
            logger.error(f"Error extracting resources from {current_url}: {e}")

        return resources

    def extract_meta(self, html: str, current_url: str) -> Dict[str, Any]:
        """
        提取页面元信息

        Args:
            html: HTML 内容
            current_url: 当前页面 URL

        Returns:
            元信息字典
        """
        meta_info: Dict[str, Any] = {"url": current_url}

        try:
            soup = BeautifulSoup(html, "html.parser")

            # 标题
            title_tag = soup.find("title")
            meta_info["title"] = title_tag.text.strip() if title_tag else ""

            # Meta 描述
            desc_tag = soup.find("meta", attrs={"name": "description"})
            meta_info["description"] = desc_tag.get("content", "") if desc_tag else ""

            # Meta keywords
            keywords_tag = soup.find("meta", attrs={"name": "keywords"})
            meta_info["keywords"] = keywords_tag.get("content", "") if keywords_tag else ""

            # Canonical URL
            canonical_tag = soup.find("link", attrs={"rel": "canonical"})
            meta_info["canonical"] = canonical_tag.get("href", "") if canonical_tag else ""

            # OG 标签
            og_tags = {}
            for tag in soup.find_all("meta", property=re.compile(r"^og:")):
                prop = tag.get("property", "")
                content = tag.get("content", "")
                if prop and content:
                    og_tags[prop] = content
            meta_info["og_tags"] = og_tags

        except Exception as e:
            logger.error(f"Error extracting meta from {current_url}: {e}")

        return meta_info

    def reset(self) -> None:
        """重置状态"""
        self._seen_urls.clear()

    def get_seen_count(self) -> int:
        """获取已见 URL 数量"""
        return len(self._seen_urls)

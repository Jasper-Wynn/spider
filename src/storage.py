"""
数据存储模块 - 统一存储接口
"""
import os
import orjson
from datetime import datetime
from pathlib import Path
from typing import Any, List, Dict
from dataclasses import dataclass, asdict
from urllib.parse import urlparse
import hashlib


@dataclass
class LogEntry:
    """网络请求日志条目"""
    method: str
    url: str
    headers: Dict[str, str]
    status: int | None = None
    response_headers: Dict[str, str] | None = None
    body_size: int | None = None
    timestamp: str | None = None
    timing: Dict[str, float] | None = None


class Storage:
    """
    统一存储接口
    - save_page(): 保存 HTML
    - save_logs(): 保存请求日志
    - save_sitemap(): 保存站点地图
    """

    def __init__(self, output_dir: str = "output"):
        self.output_dir = Path(output_dir)
        self.pages_dir = self.output_dir / "pages"
        self.logs_dir = self.output_dir / "logs"
        self.data_dir = self.output_dir / "data"

        # 创建目录
        for dir_path in [self.pages_dir, self.logs_dir, self.data_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

    def _get_filename_from_url(self, url: str) -> str:
        """从 URL 生成安全的文件名"""
        parsed = urlparse(url)
        # 使用 URL 路径的 hash 作为文件名
        path_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
        return f"{path_hash}.html"

    def _get_log_filename(self, url: str) -> str:
        """生成日志文件名"""
        parsed = urlparse(url)
        path_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
        return f"{path_hash}_log.json"

    def save_page(self, url: str, html: str) -> str:
        """
        保存 HTML 页面

        Args:
            url: 页面 URL
            html: HTML 内容

        Returns:
            保存的文件路径
        """
        filename = self._get_filename_from_url(url)
        filepath = self.pages_dir / filename

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html)

        return str(filepath)

    def save_logs(self, url: str, logs: List[LogEntry]) -> str:
        """
        保存请求/响应日志

        Args:
            url: 页面 URL
            logs: 日志条目列表

        Returns:
            保存的文件路径
        """
        filename = self._get_log_filename(url)
        filepath = self.logs_dir / filename

        # 设置时间戳
        timestamp = datetime.utcnow().isoformat() + "Z"

        data = {
            "url": url,
            "timestamp": timestamp,
            "requests": [asdict(log) for log in logs]
        }

        with open(filepath, "wb") as f:
            f.write(orjson.dumps(data, option=orjson.OPT_INDENT_2))

        return str(filepath)

    def save_sitemap(self, sitemap: Dict[str, Any]) -> str:
        """
        保存站点地图

        Args:
            sitemap: 站点地图数据

        Returns:
            保存的文件路径
        """
        filepath = self.data_dir / "sitemap.json"

        with open(filepath, "wb") as f:
            f.write(orjson.dumps(sitemap, option=orjson.OPT_INDENT_2))

        return str(filepath)

    def append_to_sitemap(self, base_url: str, pages: List[Dict[str, Any]]) -> None:
        """
        追加页面到站点地图

        Args:
            base_url: 基础 URL
            pages: 页面列表
        """
        sitemap_path = self.data_dir / "sitemap.json"

        # 加载现有站点地图
        if sitemap_path.exists():
            with open(sitemap_path, "rb") as f:
                sitemap = orjson.loads(f.read())
        else:
            sitemap = {
                "base_url": base_url,
                "pages": []
            }

        # 追加新页面（去重）
        existing_urls = {p["url"] for p in sitemap["pages"]}
        for page in pages:
            if page["url"] not in existing_urls:
                sitemap["pages"].append(page)
                existing_urls.add(page["url"])

        # 保存
        with open(sitemap_path, "wb") as f:
            f.write(orjson.dumps(sitemap, option=orjson.OPT_INDENT_2))

    def load_sitemap(self) -> Dict[str, Any] | None:
        """
        加载站点地图

        Returns:
            站点地图数据，如果不存在返回 None
        """
        sitemap_path = self.data_dir / "sitemap.json"

        if not sitemap_path.exists():
            return None

        with open(sitemap_path, "rb") as f:
            return orjson.loads(f.read())

    def get_page_path(self, url: str) -> str | None:
        """
        获取页面存储路径

        Args:
            url: 页面 URL

        Returns:
            文件路径，如果不存在返回 None
        """
        filename = self._get_filename_from_url(url)
        filepath = self.pages_dir / filename

        if filepath.exists():
            return str(filepath)
        return None

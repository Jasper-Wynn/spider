"""
网络监控模块 - 监控所有网络请求
"""
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict


@dataclass
class RequestLog:
    """请求日志"""
    method: str
    url: str
    headers: Dict[str, str]
    timestamp: str
    post_data: Optional[str] = None
    resource_type: Optional[str] = None


@dataclass
class ResponseLog:
    """响应日志"""
    url: str
    status: int
    headers: Dict[str, str]
    body_size: int
    timing: Dict[str, float]
    timestamp: str


class NetworkMonitor:
    """
    监控所有网络请求
    - 记录 request/response
    - 捕获 headers、body、timing
    """

    def __init__(self):
        self._requests: Dict[str, RequestLog] = {}
        self._responses: Dict[str, ResponseLog] = {}
        self._failed_requests: List[Dict[str, Any]] = []
        self._request_counter = 0
        self._response_counter = 0
        self._by_domain: Dict[str, int] = defaultdict(int)
        self._by_resource_type: Dict[str, int] = defaultdict(int)

    def on_request(self, request) -> None:
        """
        处理请求事件

        Args:
            request: Playwright Request 对象
        """
        try:
            request_id = getattr(request, "_requestId", str(id(request)))

            headers = dict(request.headers)
            post_data = None
            if request.post_data:
                post_data = request.post_data

            log = RequestLog(
                method=request.method,
                url=request.url,
                headers=headers,
                timestamp=datetime.utcnow().isoformat() + "Z",
                post_data=post_data,
                resource_type=request.resource_type
            )

            self._requests[request_id] = log
            self._request_counter += 1
            self._by_domain[self._extract_domain(request.url)] += 1

            if request.resource_type:
                self._by_resource_type[request.resource_type] += 1

        except Exception as e:
            # 记录但不中断爬取
            self._failed_requests.append({
                "type": "request_error",
                "url": getattr(request, "url", "unknown"),
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat() + "Z"
            })

    def on_response(self, response) -> None:
        """
        处理响应事件

        Args:
            response: Playwright Response 对象
        """
        try:
            request = response.request
            request_id = getattr(request, "_requestId", str(id(request)))

            headers = dict(response.headers)
            timing = self._extract_timing(response)

            log = ResponseLog(
                url=response.url,
                status=response.status,
                headers=headers,
                body_size=response.headers.get("content-length", 0),
                timing=timing,
                timestamp=datetime.utcnow().isoformat() + "Z"
            )

            self._responses[request_id] = log
            self._response_counter += 1

            # 记录失败的响应
            if response.status >= 400:
                self._failed_requests.append({
                    "type": "http_error",
                    "url": response.url,
                    "status": response.status,
                    "timestamp": log.timestamp
                })

        except Exception as e:
            self._failed_requests.append({
                "type": "response_error",
                "url": getattr(response, "url", "unknown"),
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat() + "Z"
            })

    def _extract_domain(self, url: str) -> str:
        """提取域名"""
        from urllib.parse import urlparse
        parsed = urlparse(url)
        return parsed.netloc

    def _extract_timing(self, response) -> Dict[str, float]:
        """
        提取时间信息

        Args:
            response: Playwright Response 对象

        Returns:
            时间信息字典
        """
        timing = {}
        try:
            # 尝试获取 server timing
            server_timing = response.headers.get("server-timing")
            if server_timing:
                timing["server"] = server_timing

            # 获取响应时间（从请求开始到响应结束）
            request = response.request
            if hasattr(request, "timing"):
                timing["total"] = request.timing.get("responseEnd", 0)

        except Exception:
            pass

        return timing

    def get_logs(self) -> List[Dict[str, Any]]:
        """
        获取所有日志（请求和响应配对）

        Returns:
            日志列表
        """
        logs = []

        for request_id, request_log in self._requests.items():
            response_log = self._responses.get(request_id)

            log_data = {
                "method": request_log.method,
                "url": request_log.url,
                "headers": request_log.headers,
                "timestamp": request_log.timestamp,
                "resource_type": request_log.resource_type
            }

            if request_log.post_data:
                log_data["post_data"] = request_log.post_data

            if response_log:
                log_data["response"] = {
                    "status": response_log.status,
                    "headers": response_log.headers,
                    "body_size": response_log.body_size,
                    "timing": response_log.timing,
                    "timestamp": response_log.timestamp
                }

            logs.append(log_data)

        return logs

    def get_stats(self) -> Dict[str, Any]:
        """
        获取统计信息

        Returns:
            统计信息字典
        """
        return {
            "total_requests": self._request_counter,
            "total_responses": self._response_counter,
            "failed_requests": len(self._failed_requests),
            "by_domain": dict(self._by_domain),
            "by_resource_type": dict(self._by_resource_type)
        }

    def get_failed_requests(self) -> List[Dict[str, Any]]:
        """获取失败的请求列表"""
        return self._failed_requests.copy()

    def reset(self) -> None:
        """重置监控数据"""
        self._requests.clear()
        self._responses.clear()
        self._failed_requests.clear()
        self._request_counter = 0
        self._response_counter = 0
        self._by_domain.clear()
        self._by_resource_type.clear()

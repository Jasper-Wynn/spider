"""
Excel 导出模块 - 将爬虫结果导出为 Excel 文件
"""
from typing import Dict, Any, List, Optional
from pathlib import Path
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


class ExcelExporter:
    """
    导出爬虫结果到 Excel
    - Pages Sheet: 页面信息
    - Links Sheet: 链接信息
    - Resources Sheet: 资源信息
    - Network Sheet: 网络请求日志
    """

    # 样式定义
    HEADER_FONT = Font(bold=True, color="FFFFFF")
    HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    HEADER_ALIGNMENT = Alignment(horizontal="center", vertical="center", wrap_text=True)
    CELL_ALIGNMENT = Alignment(horizontal="left", vertical="center", wrap_text=False)
    BORDER = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )

    def __init__(self, output_dir: str = "output"):
        """
        初始化导出器

        Args:
            output_dir: 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export(
        self,
        sitemap: Dict[str, Any],
        network_logs: List[Dict[str, Any]],
        filename: Optional[str] = None
    ) -> str:
        """
        导出所有数据到 Excel

        Args:
            sitemap: 站点地图数据
            network_logs: 网络日志列表
            filename: 输出文件名（默认自动生成）

        Returns:
            导出文件路径
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"crawler_report_{timestamp}.xlsx"

        filepath = self.output_dir / filename

        wb = Workbook()
        wb.remove(wb.active)  # 删除默认 sheet

        # 创建各个 sheet
        self._create_pages_sheet(wb, sitemap)
        self._create_links_sheet(wb, sitemap)
        self._create_resources_sheet(wb, sitemap)
        self._create_network_sheet(wb, network_logs)
        self._create_summary_sheet(wb, sitemap, network_logs)

        wb.save(filepath)
        return str(filepath)

    def _create_pages_sheet(self, wb: Workbook, sitemap: Dict[str, Any]) -> None:
        """创建页面信息 sheet"""
        ws = wb.create_sheet("Pages")

        # 定义列
        columns = ["URL", "Title", "Description", "Depth"]
        self._write_header(ws, columns)

        # 写入数据
        pages = sitemap.get("pages", [])
        for row_idx, page in enumerate(pages, start=2):
            ws.cell(row=row_idx, column=1, value=page.get("url", ""))
            ws.cell(row=row_idx, column=2, value=page.get("title", ""))
            ws.cell(row=row_idx, column=3, value=page.get("description", ""))
            ws.cell(row=row_idx, column=4, value=page.get("depth", 0))

        self._auto_fit_columns(ws, columns)
        self._apply_borders(ws, len(columns), len(pages) + 1)

    def _create_links_sheet(self, wb: Workbook, sitemap: Dict[str, Any]) -> None:
        """创建链接信息 sheet"""
        ws = wb.create_sheet("Links")

        columns = ["Source URL", "Target URL"]
        self._write_header(ws, columns)

        row_idx = 2
        pages = sitemap.get("pages", [])
        for page in pages:
            source_url = page.get("url", "")
            links = page.get("links", [])
            for link in links:
                ws.cell(row=row_idx, column=1, value=source_url)
                ws.cell(row=row_idx, column=2, value=link)
                row_idx += 1

        self._auto_fit_columns(ws, columns)
        self._apply_borders(ws, len(columns), row_idx - 1)

    def _create_resources_sheet(self, wb: Workbook, sitemap: Dict[str, Any]) -> None:
        """创建资源信息 sheet"""
        ws = wb.create_sheet("Resources")

        columns = ["Source URL", "Resource URL", "Type"]
        self._write_header(ws, columns)

        row_idx = 2
        pages = sitemap.get("pages", [])
        for page in pages:
            source_url = page.get("url", "")
            resources = page.get("resources", [])
            for resource in resources:
                ws.cell(row=row_idx, column=1, value=source_url)
                ws.cell(row=row_idx, column=2, value=resource)
                # 尝试从 URL 推断类型
                resource_type = self._infer_resource_type(resource)
                ws.cell(row=row_idx, column=3, value=resource_type)
                row_idx += 1

        self._auto_fit_columns(ws, columns)
        self._apply_borders(ws, len(columns), row_idx - 1)

    def _create_network_sheet(self, wb: Workbook, network_logs: List[Dict[str, Any]]) -> None:
        """创建网络请求日志 sheet"""
        ws = wb.create_sheet("Network")

        columns = ["Method", "URL", "Status", "Resource Type", "Timestamp"]
        self._write_header(ws, columns)

        # 收集所有页面的网络日志
        row_idx = 2
        for page_logs in network_logs:
            for log in page_logs:
                ws.cell(row=row_idx, column=1, value=log.get("method", ""))
                ws.cell(row=row_idx, column=2, value=log.get("url", ""))
                ws.cell(row=row_idx, column=3, value=log.get("status", ""))
                ws.cell(row=row_idx, column=4, value=log.get("resource_type", ""))
                ws.cell(row=row_idx, column=5, value=log.get("timestamp", ""))
                row_idx += 1

        self._auto_fit_columns(ws, columns)
        self._apply_borders(ws, len(columns), row_idx - 1)

    def _create_summary_sheet(
        self,
        wb: Workbook,
        sitemap: Dict[str, Any],
        network_logs: List[Dict[str, Any]]
    ) -> None:
        """创建统计摘要 sheet"""
        ws = wb.create_sheet("Summary", index=0)  # 放在最前面

        # 标题
        ws.merge_cells("A1:B1")
        ws["A1"] = "爬虫统计报告"
        ws["A1"].font = Font(size=16, bold=True)
        ws["A1"].alignment = Alignment(horizontal="center")

        # 生成时间
        ws["A3"] = "生成时间:"
        ws["B3"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 统计数据
        pages = sitemap.get("pages", [])
        base_url = sitemap.get("base_url", "")

        stats = [
            ("起始 URL", base_url),
            ("爬取页面数", len(pages)),
            ("总链接数", sum(len(p.get("links", [])) for p in pages)),
            ("总资源数", sum(len(p.get("resources", [])) for p in pages)),
        ]

        # 网络请求统计
        total_requests = 0
        success_requests = 0
        failed_requests = 0
        for page_logs in network_logs:
            for log in page_logs:
                total_requests += 1
                status = log.get("status")
                if status and status < 400:
                    success_requests += 1
                else:
                    failed_requests += 1

        stats.extend([
            ("总网络请求数", total_requests),
            ("成功请求", success_requests),
            ("失败请求", failed_requests),
        ])

        # 按深度统计
        depth_stats = {}
        for page in pages:
            depth = page.get("depth", 0)
            depth_stats[depth] = depth_stats.get(depth, 0) + 1

        row_idx = 5
        for label, value in stats:
            ws.cell(row=row_idx, column=1, value=label)
            ws.cell(row=row_idx, column=2, value=value)
            row_idx += 1

        # 深度分布
        row_idx += 1
        ws.cell(row=row_idx, column=1, value="爬取深度分布:")
        ws.cell(row=row_idx, column=1).font = Font(bold=True)
        row_idx += 1

        for depth in sorted(depth_stats.keys()):
            ws.cell(row=row_idx, column=1, value=f"  深度 {depth}")
            ws.cell(row=row_idx, column=2, value=depth_stats[depth])
            row_idx += 1

        # 设置列宽
        ws.column_dimensions["A"].width = 20
        ws.column_dimensions["B"].width = 30

    def _write_header(self, ws, columns: List[str]) -> None:
        """写入表头"""
        for col_idx, header in enumerate(columns, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = self.HEADER_FONT
            cell.fill = self.HEADER_FILL
            cell.alignment = self.HEADER_ALIGNMENT

    def _auto_fit_columns(self, ws, columns: List[str]) -> None:
        """自动调整列宽"""
        for col_idx, column in enumerate(columns, start=1):
            # 获取列字母
            col_letter = get_column_letter(col_idx)

            # 获取列中所有单元格
            max_length = len(column)
            for row in ws.iter_rows(min_col=col_idx, max_col=col_idx):
                for cell in row:
                    if cell.value:
                        cell.alignment = self.CELL_ALIGNMENT
                        max_length = max(max_length, len(str(cell.value)))

            # 设置列宽（限制最大宽度）
            ws.column_dimensions[col_letter].width = min(max_length + 2, 60)

    def _apply_borders(self, ws, num_cols: int, num_rows: int) -> None:
        """应用边框"""
        for row_idx in range(1, num_rows + 1):
            for col_idx in range(1, num_cols + 1):
                ws.cell(row=row_idx, column=col_idx).border = self.BORDER

    def _infer_resource_type(self, url: str) -> str:
        """从 URL 推断资源类型"""
        url_lower = url.lower()

        if url_lower.endswith((".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico")):
            return "image"
        elif url_lower.endswith((".css",)):
            return "stylesheet"
        elif url_lower.endswith((".js", ".mjs")):
            return "script"
        elif url_lower.endswith((".mp4", ".avi", ".mov", ".webm")):
            return "video"
        elif url_lower.endswith((".mp3", ".wav", ".ogg", ".flac")):
            return "audio"
        elif url_lower.endswith((".woff", ".woff2", ".ttf", ".otf", ".eot")):
            return "font"
        else:
            return "other"

    def export_from_storage(
        self,
        storage,
        network_monitor=None,
        filename: Optional[str] = None
    ) -> str:
        """
        从 Storage 对象导出数据

        Args:
            storage: Storage 对象
            network_monitor: NetworkMonitor 对象（可选）
            filename: 输出文件名

        Returns:
            导出文件路径
        """
        # 加载 sitemap
        sitemap = storage.load_sitemap() or {"base_url": "", "pages": []}

        # 收集网络日志
        network_logs = []
        logs_dir = Path(storage.output_dir) / "logs"
        if logs_dir.exists():
            for log_file in logs_dir.glob("*_log.json"):
                try:
                    import orjson
                    with open(log_file, "rb") as f:
                        data = orjson.loads(f.read())
                        network_logs.append(data.get("requests", []))
                except Exception:
                    pass

        return self.export(sitemap, network_logs, filename)

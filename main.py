#!/usr/bin/env python3
"""
Playwright 全自动爬虫 - 入口文件
"""
import asyncio
import argparse
import sys
import logging
import re
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent))

from src.crawler import Crawler


def sanitize_site_name(url: str) -> str:
    """
    从 URL 提取并清理站点名称

    Args:
        url: 目标 URL

    Returns:
        清理后的站点名称
    """
    parsed = urlparse(url)
    domain = parsed.netloc

    # 移除端口号
    domain = domain.split(':')[0]

    # 替换点和其他特殊字符为下划线
    safe_name = domain.replace('.', '_')
    safe_name = re.sub(r'[^\w\-]', '_', safe_name)

    return safe_name


def get_output_dir(base_output: str, url: str) -> Path:
    """
    生成输出目录：output/{site_name}/{YYYY-MM-DD}/

    Args:
        base_output: 基础输出目录
        url: 目标 URL

    Returns:
        完整输出路径
    """
    site_name = sanitize_site_name(url)
    date_str = datetime.now().strftime("%Y-%m-%d")

    output_path = Path(base_output) / site_name / date_str
    output_path.mkdir(parents=True, exist_ok=True)

    return output_path


def setup_logging(verbose: bool = False, log_file: str = None) -> None:
    """配置日志"""
    level = logging.DEBUG if verbose else logging.INFO
    handlers = [logging.StreamHandler(sys.stdout)]

    if log_file:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))

    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=handlers
    )


async def main() -> int:
    """主函数"""
    parser = argparse.ArgumentParser(
        description="Playwright 全自动爬虫",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 基本使用
  python main.py https://example.com

  # 爬取并导出 Excel 报告
  python main.py https://example.com --export-excel

  # 指定最大深度和页面数
  python main.py https://example.com --max-depth 5 --max-pages 500

  # 使用有头模式（显示浏览器，便于调试）
  python main.py https://example.com --no-headless

  # 调整请求延迟（避免被封禁）
  python main.py https://example.com --delay 2 5

  # 详细日志输出
  python main.py https://example.com --verbose

  # 指定输出目录
  python main.py https://example.com -o my_crawls

  # 完整配置示例
  python main.py https://example.com -d 3 -p 100 -e --excel-name report.xlsx

输出目录结构:
  output/{站点名}/{日期}/
    ├── pages/          # HTML 页面
    ├── logs/           # 网络请求日志
    ├── data/           # sitemap.json
    ├── crawler.log     # 运行日志
    └── crawler_report_{时间戳}.xlsx  # Excel 报告（使用 -e 时）
        """
    )

    parser.add_argument("url", help="起始 URL")
    parser.add_argument("--output", "-o", default="output", help="基础输出目录（默认: output），实际路径为 output/{站点名}/{日期}/")
    parser.add_argument("--max-depth", "-d", type=int, default=3, help="最大爬取深度（默认: 3）")
    parser.add_argument("--max-pages", "-p", type=int, default=1000, help="最大页面数（默认: 1000）")
    parser.add_argument("--no-headless", action="store_true", help="显示浏览器窗口")
    parser.add_argument("--no-sitemap", action="store_true", help="不使用 sitemap")
    parser.add_argument("--delay", type=float, nargs=2, default=[1, 3], help="请求延迟范围（秒，默认: 1 3）")
    parser.add_argument("--verbose", "-v", action="store_true", help="详细输出")
    parser.add_argument("--export-excel", "-e", action="store_true", help="导出结果到 Excel")
    parser.add_argument("--excel-name", help="Excel 文件名（默认自动生成）")

    args = parser.parse_args()

    # 验证 URL
    if not args.url.startswith(("http://", "https://")):
        print(f"错误: 无效的 URL '{args.url}'")
        print("URL 必须以 http:// 或 https:// 开头")
        return 1

    # 生成输出目录：output/{site_name}/{YYYY-MM-DD}/
    output_dir = get_output_dir(args.output, args.url)
    log_file = output_dir / "crawler.log"

    # 配置日志
    setup_logging(args.verbose, str(log_file))

    # 创建爬虫
    crawler = Crawler(
        base_url=args.url,
        output_dir=str(output_dir),
        max_depth=args.max_depth,
        max_pages=args.max_pages,
        headless=not args.no_headless,
        delay_range=tuple(args.delay)
    )

    try:
        # 开始爬取
        print(f"\n{'='*60}")
        print(f"开始爬取: {args.url}")
        print(f"最大深度: {args.max_depth}")
        print(f"最大页面数: {args.max_pages}")
        print(f"输出目录: {output_dir}")
        print(f"{'='*60}\n")

        stats = await crawler.crawl(use_sitemap=not args.no_sitemap)

        # 打印统计信息
        print(f"\n{'='*60}")
        print("爬取完成！")
        print(f"{'='*60}")
        print(f"已爬取页面: {stats['pages_crawled']}")
        print(f"站点地图页面: {stats['pages_in_sitemap']}")
        print(f"网络请求统计: {stats['network_stats']}")

        # 导出 Excel
        if args.export_excel:
            print(f"\n正在导出 Excel...")
            excel_path = crawler.export_to_excel(args.excel_name)
            print(f"Excel 已导出: {excel_path}")

        print(f"{'='*60}\n")

        return 0

    except KeyboardInterrupt:
        print("\n\n收到中断信号，正在停止...")
        crawler.stop()
        return 130

    except Exception as e:
        logging.error(f"爬取失败: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    # 运行
    sys.exit(asyncio.run(main()))

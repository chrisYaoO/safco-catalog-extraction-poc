from __future__ import annotations

import argparse
import time
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

from src.agents.catalog_discovery import CatalogDiscoveryAgent
from src.config import DEFAULT_CONFIG, TargetCategory
from src.scraper.http_client import HttpClient
from src.scraper.runner import ScrapeRunner
from src.storage.reporting import CrawlReporter
from src.storage.storage_agent import StorageAgent


def _category_name_from_url(url: str) -> str:
    slug = urlsplit(url).path.rstrip("/").split("/")[-1]
    name = " ".join(part for part in slug.replace("_", "-").split("-") if part)
    return name.title() if name else url


def _parse_category_value(value: str) -> TargetCategory:
    text = value.strip()
    if "|" in text:
        name, url = [part.strip() for part in text.split("|", 1)]
    else:
        name = _category_name_from_url(text)
        url = text
    if not name:
        raise ValueError("category name cannot be empty")
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"category URL must start with http:// or https://: {url}")
    return TargetCategory(name=name, url=url)


def _load_category_file(path: Path) -> tuple[TargetCategory, ...]:
    categories: list[TargetCategory] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        try:
            categories.append(_parse_category_value(text))
        except ValueError as error:
            raise ValueError(f"{path}:{line_number}: {error}") from error
    return tuple(categories)


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f".{path.name}.tmp")
    temp_path.write_text(text, encoding="utf-8")
    temp_path.replace(path)


def _print_report_summary(report: dict, report_path: Path, elapsed_seconds: float | None = None) -> None:
    print("Crawl report")
    print(f"Total products: {report['total_product_count']}")
    print(f"Products per category: {report['product_count_per_category']}")
    print(f"Missing fields: {report['missing_field_counts']}")
    print(f"Duplicate count: {report['duplicate_count']}")
    print(f"Failed URLs: {len(report['failed_urls'])}")
    print(f"Extraction methods: {report['extraction_method_distribution']}")
    print(f"Discovery sources: {report['discovery_source_distribution']}")
    print(f"HTTP fallback discovered URLs: {report['http_fallback_discovered_url_count']}")
    timing = report.get("timing_summary") or {}
    print(f"Discovery elapsed seconds by category: {timing.get('discovery_elapsed_seconds_by_category', {})}")
    print(f"Detail elapsed seconds: {timing.get('detail_elapsed_seconds', {})}")
    print(f"Detail elapsed seconds by source: {timing.get('detail_elapsed_seconds_by_source', {})}")
    print(f"LLM fallback usage count: {report['llm_fallback_usage_count']}")
    if elapsed_seconds is not None:
        print(f"Elapsed seconds: {elapsed_seconds:.2f}")
    print(f"Crawl report written: {report_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Safco catalog extraction prototype")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Fetch product detail pages and write output. Default verifies architecture wiring only.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_CONFIG.default_scrape_limit_per_category,
        help="Maximum product detail pages to fetch per target category.",
    )
    parser.add_argument(
        "--request-delay",
        type=float,
        default=DEFAULT_CONFIG.request_delay_seconds,
        help="Delay in seconds between successful HTTP requests.",
    )
    parser.add_argument(
        "--request-timeout",
        type=float,
        default=DEFAULT_CONFIG.request_timeout_seconds,
        help="Timeout in seconds for each HTTP request attempt.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_CONFIG.output_dir,
        help="Directory for products, CSV, SQLite, reports, and sibling checkpoint files.",
    )
    parser.add_argument(
        "--fallback-max-pages",
        type=int,
        default=DEFAULT_CONFIG.fallback_max_pages_per_category,
        help="Maximum category pages to scan with HTTP fallback pagination when Algolia discovery is unavailable.",
    )
    parser.add_argument(
        "--discovery-mode",
        choices=("auto", "algolia", "static-http"),
        default=DEFAULT_CONFIG.discovery_mode,
        help="Product URL discovery strategy. auto uses Algolia first, then static HTTP fallback.",
    )
    parser.add_argument(
        "--category-url",
        action="append",
        default=[],
        help="Custom category URL. Repeat to crawl multiple categories. Optional format: 'Category Name|https://...'.",
    )
    parser.add_argument(
        "--category-file",
        type=Path,
        help="Optional UTF-8 text file of category URLs, one per line. Lines may use 'Category Name|https://...'.",
    )
    parser.add_argument(
        "--discover-categories",
        action="store_true",
        help="Fetch the Safco catalog page, discover category URLs, write a category file, and exit.",
    )
    parser.add_argument(
        "--catalog-url",
        default="https://www.safcodental.com/catalog",
        help="Catalog page used by --discover-categories.",
    )
    parser.add_argument(
        "--category-output",
        type=Path,
        default=Path("data/categories.txt"),
        help="Output path for --discover-categories. Defaults to data/categories.txt.",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate existing output files, print data quality counts, and write crawl_report.json.",
    )
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Delete existing output and checkpoint artifacts before a live crawl.",
    )
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be at least 1")
    if args.request_delay < 0:
        parser.error("--request-delay must be non-negative")
    if args.request_timeout <= 0:
        parser.error("--request-timeout must be positive")
    if args.fallback_max_pages < 1:
        parser.error("--fallback-max-pages must be at least 1")
    if args.fresh and not args.live:
        parser.error("--fresh requires --live")
    if args.fresh and args.validate:
        parser.error("--fresh cannot be combined with --validate")
    if args.discover_categories and (args.live or args.validate or args.fresh):
        parser.error("--discover-categories cannot be combined with --live, --validate, or --fresh")

    custom_categories: list[TargetCategory] = []
    for category_url in args.category_url:
        try:
            custom_categories.append(_parse_category_value(category_url))
        except ValueError as error:
            parser.error(str(error))
    if args.category_file:
        try:
            custom_categories.extend(_load_category_file(args.category_file))
        except OSError as error:
            parser.error(f"could not read category file: {error}")
        except ValueError as error:
            parser.error(str(error))

    config = replace(
        DEFAULT_CONFIG,
        target_categories=tuple(custom_categories) if custom_categories else DEFAULT_CONFIG.target_categories,
        output_dir=args.output_dir,
        default_scrape_limit_per_category=args.limit,
        fallback_max_pages_per_category=args.fallback_max_pages,
        request_delay_seconds=args.request_delay,
        request_timeout_seconds=args.request_timeout,
        discovery_mode=args.discovery_mode,
    )

    if args.discover_categories:
        # Keep category discovery as a light pre-crawl step. The generated list is
        # then fed into the existing --category-file path without changing product crawling.
        page = HttpClient(config).fetch(args.catalog_url)
        catalog_discovery = CatalogDiscoveryAgent()
        categories = catalog_discovery.discover_categories(page.html, page.final_url)
        _write_text_atomic(args.category_output, catalog_discovery.format_category_file(categories))
        print(f"Discovered categories: {len(categories)}")
        print(f"Category file written: {args.category_output}")
        return

    print("Safco Catalog Extraction POC")
    print(f"Output directory: {config.output_dir}")
    print(f"Default scrape limit per category: {config.default_scrape_limit_per_category}")
    print(f"Discovery mode: {config.discovery_mode}")
    print("Target categories:")
    for category in config.target_categories:
        print(f"- {category.name}: {category.url}")

    if args.validate:
        reporter = CrawlReporter()
        report_path, report = reporter.write_report(config.output_dir)
        _print_report_summary(report, report_path)
        return

    if args.fresh:
        removed_paths = StorageAgent().clean_run_artifacts(config.output_dir)
        print(f"Fresh run cleanup removed {len(removed_paths)} artifact paths")
        for path in removed_paths:
            print(f"- {path}")

    runner = ScrapeRunner(config, progress=print if args.live else None)
    started_at = time.monotonic()
    result = runner.run(dry_run=not args.live)
    elapsed_seconds = time.monotonic() - started_at
    print(f"Mode: {'live' if args.live else 'dry-run'}")
    print(f"Valid products: {result.validation.valid_count}")
    print(f"Duplicates skipped: {result.validation.duplicate_count}")
    if result.output_path:
        print(f"JSON output written: {result.output_path}")
    if result.csv_output_path:
        print(f"CSV output written: {result.csv_output_path}")
    if args.live and result.output_path:
        reporter = CrawlReporter()
        report_path, report = reporter.write_report(config.output_dir)
        _print_report_summary(report, report_path, elapsed_seconds=elapsed_seconds)


if __name__ == "__main__":
    main()

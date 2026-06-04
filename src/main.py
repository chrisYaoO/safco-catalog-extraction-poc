from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

from src.config import DEFAULT_CONFIG, TargetCategory
from src.scraper.runner import ScrapeRunner
from src.storage.reporting import CrawlReporter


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
        "--fallback-max-pages",
        type=int,
        default=DEFAULT_CONFIG.fallback_max_pages_per_category,
        help="Maximum category pages to scan with HTTP fallback pagination when Algolia discovery is unavailable.",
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
        "--validate",
        action="store_true",
        help="Validate existing output files, print data quality counts, and write crawl_report.json.",
    )
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be at least 1")
    if args.request_delay < 0:
        parser.error("--request-delay must be non-negative")
    if args.fallback_max_pages < 1:
        parser.error("--fallback-max-pages must be at least 1")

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
        default_scrape_limit_per_category=args.limit,
        fallback_max_pages_per_category=args.fallback_max_pages,
        request_delay_seconds=args.request_delay,
    )
    print("Safco Catalog Extraction POC")
    print(f"Output directory: {config.output_dir}")
    print(f"Default scrape limit per category: {config.default_scrape_limit_per_category}")
    print("Target categories:")
    for category in config.target_categories:
        print(f"- {category.name}: {category.url}")

    if args.validate:
        reporter = CrawlReporter()
        report_path, report = reporter.write_report(config.output_dir)
        print("Validation report")
        print(f"Total products: {report['total_product_count']}")
        print(f"Products per category: {report['product_count_per_category']}")
        print(f"Missing fields: {report['missing_field_counts']}")
        print(f"Duplicate count: {report['duplicate_count']}")
        print(f"Failed URLs: {len(report['failed_urls'])}")
        print(f"Extraction methods: {report['extraction_method_distribution']}")
        print(f"LLM fallback usage count: {report['llm_fallback_usage_count']}")
        print(f"Crawl report written: {report_path}")
        return

    runner = ScrapeRunner(config)
    result = runner.run(dry_run=not args.live)
    print(f"Mode: {'live' if args.live else 'dry-run'}")
    print(f"Valid products: {result.validation.valid_count}")
    print(f"Duplicates skipped: {result.validation.duplicate_count}")
    if result.output_path:
        print(f"JSON output written: {result.output_path}")
    if result.csv_output_path:
        print(f"CSV output written: {result.csv_output_path}")


if __name__ == "__main__":
    main()

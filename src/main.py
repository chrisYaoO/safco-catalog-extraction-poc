from __future__ import annotations

import argparse
from dataclasses import replace

from src.config import DEFAULT_CONFIG
from src.scraper.runner import ScrapeRunner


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
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be at least 1")
    if args.request_delay < 0:
        parser.error("--request-delay must be non-negative")

    config = replace(
        DEFAULT_CONFIG,
        default_scrape_limit_per_category=args.limit,
        request_delay_seconds=args.request_delay,
    )
    print("Safco Catalog Extraction POC")
    print(f"Output directory: {config.output_dir}")
    print(f"Default scrape limit per category: {config.default_scrape_limit_per_category}")
    print("Target categories:")
    for category in config.target_categories:
        print(f"- {category.name}: {category.url}")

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

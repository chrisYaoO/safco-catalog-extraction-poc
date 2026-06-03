from __future__ import annotations

from src.config import DEFAULT_CONFIG


def main() -> None:
    config = DEFAULT_CONFIG
    print("Safco Catalog Extraction POC")
    print(f"Output directory: {config.output_dir}")
    print(f"Default scrape limit per category: {config.default_scrape_limit_per_category}")
    print("Target categories:")
    for category in config.target_categories:
        print(f"- {category.name}: {category.url}")


if __name__ == "__main__":
    main()

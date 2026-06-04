import json

import requests

from src.config import ScraperConfig, TargetCategory
from src.models import CategoryNavigationResult, FetchedPage, ProductLink
from src.scraper.runner import ScrapeRunner


class FakeHttpClient:
    def __init__(self, product_html: str) -> None:
        self.product_html = product_html

    def fetch(self, url: str) -> FetchedPage:
        if url.endswith("/catalog/cat"):
            return FetchedPage(url, url, 200, "<html></html>")
        if url.endswith("/product/a"):
            return FetchedPage(url, url, 200, self.product_html)
        raise requests.RequestException("simulated failure")


class FakeNavigator:
    def discover_product_links(self, category, page, limit, fallback_max_pages=25, discovery_mode="auto"):
        return CategoryNavigationResult(
            category.name,
            category.url,
            (
                ProductLink("https://www.safcodental.com/product/a", 1, "algolia_category_products"),
                ProductLink("https://www.safcodental.com/product/b", 2, "category_http_fallback"),
            ),
        )


def test_runner_writes_url_status_for_extracted_and_failed_urls(tmp_path):
    config = ScraperConfig(
        target_categories=(TargetCategory("Cat", "https://www.safcodental.com/catalog/cat"),),
        output_dir=tmp_path / "output",
        log_dir=tmp_path / "logs",
        default_scrape_limit_per_category=2,
        fallback_max_pages_per_category=1,
        write_category_csv_exports=False,
        write_sqlite_output=False,
        request_delay_seconds=0,
        request_timeout_seconds=10,
        max_retries=1,
        user_agent="test",
    )
    product_html = (
        '<script type="application/ld+json">'
        + json.dumps(
            {
                "@type": "Product",
                "name": "A",
                "url": "https://www.safcodental.com/product/a",
            }
        )
        + "</script>"
    )

    progress_messages: list[str] = []
    result = ScrapeRunner(
        config,
        http_client=FakeHttpClient(product_html),
        navigator=FakeNavigator(),
        progress=progress_messages.append,
    ).run(dry_run=False)

    rows = json.loads((tmp_path / "checkpoints" / "url-status.json").read_text(encoding="utf-8"))
    by_url = {row["url"]: row for row in rows}

    assert result.validation.valid_count == 1
    assert by_url["https://www.safcodental.com/product/a"]["status"] == "extracted"
    assert by_url["https://www.safcodental.com/product/a"]["retry_count"] == 0
    assert by_url["https://www.safcodental.com/product/a"]["discovery_elapsed_seconds"] >= 0
    assert by_url["https://www.safcodental.com/product/a"]["detail_elapsed_seconds"] >= 0
    assert by_url["https://www.safcodental.com/product/b"]["status"] == "failed"
    assert by_url["https://www.safcodental.com/product/b"]["retry_count"] == 1
    assert by_url["https://www.safcodental.com/product/b"]["fallback_used"] is True
    assert "Category started: Cat" in progress_messages
    assert any("Discovered 2 product URLs" in message and " in " in message for message in progress_messages)
    assert any("1/2" in message and "extracted in" in message and ": A" in message for message in progress_messages)
    assert any("2/2" in message and "failed fetch in" in message for message in progress_messages)

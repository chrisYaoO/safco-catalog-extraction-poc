import json

from src.storage.reporting import CrawlReporter
from src.storage.storage_agent import StorageAgent


def test_crawl_report_counts_output_quality_and_failed_urls(tmp_path):
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    products = [
        {
            "name": "A",
            "product_url": "https://example.test/a",
            "sku": "SKU1",
            "source_category": "Gloves",
            "extraction_method": "deterministic_json_ld",
            "crawl_run_id": "run1",
        },
        {
            "name": "B",
            "product_url": "https://example.test/b",
            "sku": "SKU1",
            "source_category": "Gloves",
            "extraction_method": "llm_fallback",
            "crawl_run_id": "run1",
        },
        {
            "name": "",
            "product_url": "https://example.test/c",
            "source_category": "Sutures",
            "extraction_method": "unknown",
        },
    ]
    (output_dir / "products.json").write_text(json.dumps(products), encoding="utf-8")
    StorageAgent().write_url_status(
        {
            "https://example.test/algolia": {
                "url": "https://example.test/algolia",
                "status": "extracted",
                "source_category": "Gloves",
                "discovery_source": "algolia_category_products",
                "discovery_elapsed_seconds": 0.5,
                "detail_elapsed_seconds": 1.25,
                "fallback_used": False,
            },
            "https://example.test/failed": {
                "url": "https://example.test/failed",
                "status": "failed",
                "source_category": "Gloves",
                "discovery_source": "category_http_fallback",
                "failure_reason": "fetch_failed",
                "retry_count": 2,
                "discovery_elapsed_seconds": 2.0,
                "detail_elapsed_seconds": 3.0,
                "fallback_used": True,
            }
        },
        output_dir,
    )

    report_path, report = CrawlReporter().write_report(output_dir)

    assert report_path == output_dir / "crawl_report.json"
    assert report["total_product_count"] == 3
    assert report["product_count_per_category"] == {"Gloves": 2, "Sutures": 1}
    assert report["missing_field_counts"]["name"] == 1
    assert report["duplicate_count"] == 1
    assert len(report["failed_urls"]) == 1
    assert report["llm_fallback_usage_count"] == 1
    assert report["fallback_discovered_url_count"] == 1
    assert report["http_fallback_discovered_url_count"] == 1
    assert report["discovery_source_distribution"] == {
        "algolia_category_products": 1,
        "category_http_fallback": 1,
    }
    assert report["timing_summary"]["discovery_elapsed_seconds_by_category"] == {"Gloves": 2.0}
    assert report["timing_summary"]["detail_elapsed_seconds"]["count"] == 2
    assert report["timing_summary"]["detail_elapsed_seconds"]["total"] == 4.25
    assert report["timing_summary"]["detail_elapsed_seconds_by_source"]["algolia_category_products"]["average"] == 1.25
    assert json.loads(report_path.read_text(encoding="utf-8"))["duplicate_count"] == 1

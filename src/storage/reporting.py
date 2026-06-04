from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.storage.storage_agent import StorageAgent


REQUIRED_FIELDS = ("name", "product_url")


class CrawlReporter:
    def __init__(self, storage: StorageAgent | None = None) -> None:
        self._storage = storage or StorageAgent()

    def build_report(self, output_dir: Path) -> dict[str, Any]:
        products = self._load_products(output_dir)
        url_statuses = list(self._storage.load_url_status(output_dir).values())
        duplicate_count = self._duplicate_count(products)
        missing_field_counts = self._missing_field_counts(products)
        crawl_run_ids = sorted({value for product in products if isinstance((value := product.get("crawl_run_id")), str)})

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "crawl_run_ids": crawl_run_ids,
            "total_product_count": len(products),
            "product_count_per_category": dict(sorted(Counter(self._category(product) for product in products).items())),
            "missing_field_counts": missing_field_counts,
            "duplicate_count": duplicate_count,
            "failed_urls": self._failed_urls(url_statuses),
            "extraction_method_distribution": dict(
                sorted(Counter(self._extraction_method(product) for product in products).items())
            ),
            "llm_fallback_usage_count": sum(
                1 for product in products if "llm" in self._extraction_method(product).lower()
            ),
            "url_status_counts": dict(sorted(Counter(self._status(row) for row in url_statuses).items())),
            "fallback_discovered_url_count": sum(1 for row in url_statuses if row.get("fallback_used") is True),
        }

    def write_report(self, output_dir: Path) -> tuple[Path, dict[str, Any]]:
        report = self.build_report(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        report_path = output_dir / "crawl_report.json"
        self._storage.write_json_payload(report, report_path)
        return report_path, report

    def _load_products(self, output_dir: Path) -> list[dict[str, Any]]:
        products_path = output_dir / "products.json"
        if not products_path.exists():
            return []
        try:
            payload = json.loads(products_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
        if not isinstance(payload, list):
            return []
        return [item for item in payload if isinstance(item, dict)]

    def _missing_field_counts(self, products: list[dict[str, Any]]) -> dict[str, int]:
        return {
            field: sum(1 for product in products if not product.get(field))
            for field in REQUIRED_FIELDS
        }

    def _duplicate_count(self, products: list[dict[str, Any]]) -> int:
        seen: set[str] = set()
        duplicates = 0
        for product in products:
            key = str(product.get("sku") or product.get("product_url") or "").strip().lower()
            if not key:
                continue
            if key in seen:
                duplicates += 1
                continue
            seen.add(key)
        return duplicates

    def _failed_urls(self, url_statuses: list[dict[str, Any]]) -> list[dict[str, Any]]:
        failed = []
        for row in url_statuses:
            if row.get("status") != "failed":
                continue
            failed.append(
                {
                    "url": row.get("url"),
                    "source_category": row.get("source_category"),
                    "failure_reason": row.get("failure_reason"),
                    "retry_count": row.get("retry_count", 0),
                }
            )
        return failed

    def _category(self, product: dict[str, Any]) -> str:
        value = product.get("source_category")
        return value if isinstance(value, str) and value else "uncategorized"

    def _extraction_method(self, product: dict[str, Any]) -> str:
        value = product.get("extraction_method")
        return value if isinstance(value, str) and value else "unknown"

    def _status(self, row: dict[str, Any]) -> str:
        value = row.get("status")
        return value if isinstance(value, str) and value else "unknown"

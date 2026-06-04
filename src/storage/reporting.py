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
            "discovery_source_distribution": dict(
                sorted(Counter(self._discovery_source(row) for row in url_statuses).items())
            ),
            "fallback_discovered_url_count": sum(1 for row in url_statuses if row.get("fallback_used") is True),
            # Keep the old generic field and the clearer HTTP-specific field
            # aligned so existing reports remain readable.
            "http_fallback_discovered_url_count": sum(1 for row in url_statuses if row.get("fallback_used") is True),
            "timing_summary": {
                "discovery_elapsed_seconds_by_category": self._discovery_elapsed_seconds_by_category(url_statuses),
                "detail_elapsed_seconds": self._elapsed_seconds_summary(
                    self._numeric_values(url_statuses, "detail_elapsed_seconds")
                ),
                "detail_elapsed_seconds_by_source": {
                    source: self._elapsed_seconds_summary(values)
                    for source, values in sorted(self._detail_elapsed_seconds_by_source(url_statuses).items())
                },
            },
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

    def _discovery_source(self, row: dict[str, Any]) -> str:
        value = row.get("discovery_source")
        return value if isinstance(value, str) and value else "unknown"

    def _discovery_elapsed_seconds_by_category(self, url_statuses: list[dict[str, Any]]) -> dict[str, float]:
        values: dict[str, float] = {}
        for row in url_statuses:
            category = row.get("source_category")
            elapsed = row.get("discovery_elapsed_seconds")
            if not isinstance(category, str) or not category or not isinstance(elapsed, (int, float)):
                continue
            values[category] = max(float(elapsed), values.get(category, 0.0))
        return dict(sorted((category, round(seconds, 3)) for category, seconds in values.items()))

    def _detail_elapsed_seconds_by_source(self, url_statuses: list[dict[str, Any]]) -> dict[str, list[float]]:
        values: dict[str, list[float]] = {}
        for row in url_statuses:
            elapsed = row.get("detail_elapsed_seconds")
            if not isinstance(elapsed, (int, float)):
                continue
            values.setdefault(self._discovery_source(row), []).append(float(elapsed))
        return values

    def _numeric_values(self, rows: list[dict[str, Any]], key: str) -> list[float]:
        return [float(value) for row in rows if isinstance((value := row.get(key)), (int, float))]

    def _elapsed_seconds_summary(self, values: list[float]) -> dict[str, float | int | None]:
        if not values:
            return {"count": 0, "total": 0.0, "average": None, "max": None}
        total = sum(values)
        return {
            "count": len(values),
            "total": round(total, 3),
            "average": round(total / len(values), 3),
            "max": round(max(values), 3),
        }

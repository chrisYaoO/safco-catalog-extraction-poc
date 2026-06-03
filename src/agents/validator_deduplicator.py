from __future__ import annotations

from src.models import ProductRecord, ValidationSummary


class ValidatorDeduplicatorAgent:
    def validate_and_deduplicate(
        self,
        products: list[ProductRecord],
    ) -> tuple[list[ProductRecord], ValidationSummary]:
        valid: list[ProductRecord] = []
        seen_keys: set[str] = set()
        duplicate_count = 0
        missing_required = {"name": 0, "product_url": 0}

        for product in products:
            if not product.name:
                missing_required["name"] += 1
                continue
            if not product.product_url:
                missing_required["product_url"] += 1
                continue
            key = (product.sku or product.product_url).strip().lower()
            if key in seen_keys:
                duplicate_count += 1
                continue
            seen_keys.add(key)
            valid.append(product)

        skipped_count = len(products) - len(valid) - duplicate_count
        return valid, ValidationSummary(
            input_count=len(products),
            valid_count=len(valid),
            duplicate_count=duplicate_count,
            skipped_count=skipped_count,
            missing_required=missing_required,
        )

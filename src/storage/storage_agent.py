from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path

from src.models import ProductRecord


class StorageAgent:
    def write_json(self, products: list[ProductRecord], output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "products.json"
        payload = [asdict(product) for product in products]
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return output_path

    def write_csv(self, products: list[ProductRecord], output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "products.csv"
        fieldnames = list(ProductRecord.__dataclass_fields__.keys())
        with output_path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            for product in products:
                writer.writerow(self._csv_row(product))
        return output_path

    def _csv_row(self, product: ProductRecord) -> dict[str, str | int | None]:
        row = asdict(product)
        for key, value in row.items():
            if isinstance(value, (tuple, list)):
                row[key] = " | ".join(str(item) for item in value)
        return row

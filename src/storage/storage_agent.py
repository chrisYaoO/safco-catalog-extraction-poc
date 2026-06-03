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

    def write_checkpoint(self, products: list[ProductRecord], output_dir: Path) -> Path:
        checkpoint_dir = output_dir.parent / "checkpoints"
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        checkpoint_path = checkpoint_dir / "products-checkpoint.json"
        payload = [asdict(product) for product in products]
        checkpoint_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return checkpoint_path

    def load_checkpoint(self, output_dir: Path) -> list[ProductRecord]:
        checkpoint_path = output_dir.parent / "checkpoints" / "products-checkpoint.json"
        if not checkpoint_path.exists():
            return []
        try:
            payload = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
        if not isinstance(payload, list):
            return []
        products: list[ProductRecord] = []
        tuple_fields = {"category_hierarchy", "specifications", "image_urls", "alternative_products"}
        for item in payload:
            if not isinstance(item, dict):
                continue
            normalized = {
                key: tuple(value) if key in tuple_fields and isinstance(value, list) else value
                for key, value in item.items()
            }
            try:
                products.append(ProductRecord(**normalized))
            except TypeError:
                continue
        return products

from __future__ import annotations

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

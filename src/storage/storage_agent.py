from __future__ import annotations

import csv
import json
import re
import shutil
import sqlite3
import tempfile
import time
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from src.models import ProductRecord


class StorageAgent:
    SQLITE_COLUMNS = (
        "product_id",
        "name",
        "product_url",
        "scraped_at",
        "crawl_run_id",
        "sku",
        "brand",
        "category_hierarchy",
        "price",
        "currency",
        "unit_or_pack_size",
        "availability",
        "description",
        "specifications",
        "image_urls",
        "alternative_products",
        "variants",
        "source_category",
        "source_category_url",
        "source_position",
        "extraction_method",
    )

    def write_json(self, products: list[ProductRecord], output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "products.json"
        payload = [asdict(product) for product in products]
        self._atomic_write_text(output_path, json.dumps(payload, indent=2))
        return output_path

    def write_json_payload(self, payload, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._atomic_write_text(output_path, json.dumps(payload, indent=2, sort_keys=True))
        return output_path

    def write_csv(self, products: list[ProductRecord], output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "products.csv"
        fieldnames = list(ProductRecord.__dataclass_fields__.keys())
        temp_path = self._temporary_path(output_path)
        try:
            with temp_path.open("w", encoding="utf-8-sig", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                for product in products:
                    writer.writerow(self._csv_row(product))
            temp_path.replace(output_path)
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise
        return output_path

    def write_outputs(self, products: list[ProductRecord], output_dir: Path) -> tuple[Path, Path]:
        output_dir.mkdir(parents=True, exist_ok=True)
        json_path = output_dir / "products.json"
        csv_path = output_dir / "products.csv"
        payload = [asdict(product) for product in products]
        fieldnames = list(ProductRecord.__dataclass_fields__.keys())

        def write_json(path: Path) -> None:
            path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        def write_csv(path: Path) -> None:
            with path.open("w", encoding="utf-8-sig", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                for product in products:
                    writer.writerow(self._csv_row(product))

        # JSON and CSV are the reviewer-facing pair, so publish them together
        # only after both temporary files have been written successfully.
        self._atomic_write_many(((json_path, write_json), (csv_path, write_csv)))
        return json_path, csv_path

    def write_category_csv_exports(self, products: list[ProductRecord], output_dir: Path) -> tuple[Path, ...]:
        category_dir = output_dir / "by-category"
        products_by_category: dict[str, list[ProductRecord]] = {}
        for product in products:
            category = product.source_category or "uncategorized"
            products_by_category.setdefault(category, []).append(product)

        written_paths: list[Path] = []
        for category, category_products in sorted(products_by_category.items()):
            output_path = category_dir / f"{self._slugify(category)}.csv"
            fieldnames = list(ProductRecord.__dataclass_fields__.keys())

            def write_csv(path: Path, rows: list[ProductRecord] = category_products) -> None:
                with path.open("w", encoding="utf-8-sig", newline="") as file:
                    writer = csv.DictWriter(file, fieldnames=fieldnames)
                    writer.writeheader()
                    for product in rows:
                        writer.writerow(self._csv_row(product))

            self._atomic_write_many(((output_path, write_csv),))
            written_paths.append(output_path)
        return tuple(written_paths)

    def write_sqlite(self, products: list[ProductRecord], output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        sqlite_path = output_dir / "catalog.sqlite"
        connection = sqlite3.connect(sqlite_path)
        try:
            self._ensure_products_table(connection)
            rows = [self._sqlite_row(product) for product in products]
            placeholders = ", ".join("?" for _ in self.SQLITE_COLUMNS)
            update_columns = [column for column in self.SQLITE_COLUMNS if column != "product_id"]
            update_clause = ", ".join(f"{column}=excluded.{column}" for column in update_columns)
            connection.executemany(
                f"""
                INSERT INTO products ({", ".join(self.SQLITE_COLUMNS)})
                VALUES ({placeholders})
                ON CONFLICT(product_id) DO UPDATE SET {update_clause}
                """,
                rows,
            )
            connection.commit()
        finally:
            connection.close()
        return sqlite_path

    def outputs_exist(self, output_dir: Path) -> bool:
        return (output_dir / "products.json").exists() or (output_dir / "products.csv").exists()

    def clean_run_artifacts(self, output_dir: Path) -> tuple[Path, ...]:
        removed: list[Path] = []
        artifact_paths = (
            output_dir / "products.json",
            output_dir / "products.csv",
            output_dir / "catalog.sqlite",
            output_dir / "crawl_report.json",
            output_dir.parent / "checkpoints" / "products-checkpoint.json",
            output_dir.parent / "checkpoints" / "url-status.json",
        )
        for path in artifact_paths:
            if path.exists():
                path.unlink()
                removed.append(path)

        category_dir = output_dir / "by-category"
        if category_dir.exists():
            shutil.rmtree(category_dir)
            removed.append(category_dir)
        return tuple(removed)

    def _csv_row(self, product: ProductRecord) -> dict[str, str | int | None]:
        row = asdict(product)
        for key, value in row.items():
            if key == "variants" and isinstance(value, (tuple, list)):
                row[key] = json.dumps(list(value), ensure_ascii=False)
                continue
            if isinstance(value, (tuple, list)):
                row[key] = " | ".join(str(item) for item in value)
        return row

    def _ensure_products_table(self, connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                product_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                product_url TEXT NOT NULL UNIQUE,
                scraped_at TEXT,
                crawl_run_id TEXT,
                sku TEXT,
                brand TEXT,
                category_hierarchy TEXT NOT NULL DEFAULT '[]',
                price TEXT,
                currency TEXT,
                unit_or_pack_size TEXT,
                availability TEXT,
                description TEXT,
                specifications TEXT NOT NULL DEFAULT '[]',
                image_urls TEXT NOT NULL DEFAULT '[]',
                alternative_products TEXT NOT NULL DEFAULT '[]',
                variants TEXT NOT NULL DEFAULT '[]',
                source_category TEXT,
                source_category_url TEXT,
                source_position INTEGER,
                extraction_method TEXT
            )
            """
        )

    def _sqlite_row(self, product: ProductRecord) -> tuple[object, ...]:
        row = asdict(product)
        # Keep the POC schema compact: repeated fields stay queryable as JSON text
        # without introducing child tables for every list-like product attribute.
        for key in ("category_hierarchy", "specifications", "image_urls", "alternative_products", "variants"):
            row[key] = json.dumps(row.get(key) or [], ensure_ascii=False)
        return tuple(row.get(column) for column in self.SQLITE_COLUMNS)

    def _atomic_write_text(self, output_path: Path, content: str) -> None:
        self._atomic_write_many(((output_path, lambda path: path.write_text(content, encoding="utf-8")),))

    def _atomic_write_many(self, writes: tuple[tuple[Path, Callable[[Path], object]], ...]) -> None:
        temp_paths: list[tuple[Path, Path]] = []
        try:
            for output_path, writer in writes:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                temp_path = self._temporary_path(output_path)
                writer(temp_path)
                temp_paths.append((temp_path, output_path))
            for temp_path, output_path in temp_paths:
                self._replace_with_retry(temp_path, output_path)
        except Exception:
            for temp_path, _ in temp_paths:
                temp_path.unlink(missing_ok=True)
            raise

    def _replace_with_retry(self, temp_path: Path, output_path: Path) -> None:
        for attempt in range(1, 6):
            try:
                temp_path.replace(output_path)
                return
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.1 * attempt)

    def _temporary_path(self, output_path: Path) -> Path:
        handle = tempfile.NamedTemporaryFile(
            delete=False,
            dir=output_path.parent,
            prefix=f".{output_path.name}.",
            suffix=".tmp",
        )
        handle.close()
        return Path(handle.name)

    def _slugify(self, value: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
        return slug or "category"

    def write_checkpoint(self, products: list[ProductRecord], output_dir: Path) -> Path:
        checkpoint_dir = output_dir.parent / "checkpoints"
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        checkpoint_path = checkpoint_dir / "products-checkpoint.json"
        payload = [asdict(product) for product in products]
        self._atomic_write_text(checkpoint_path, json.dumps(payload, indent=2))
        return checkpoint_path

    def write_url_status(self, statuses: dict[str, dict], output_dir: Path) -> Path:
        checkpoint_dir = output_dir.parent / "checkpoints"
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        status_path = checkpoint_dir / "url-status.json"
        payload = [statuses[url] for url in sorted(statuses)]
        self._atomic_write_text(status_path, json.dumps(payload, indent=2, sort_keys=True))
        return status_path

    def load_url_status(self, output_dir: Path) -> dict[str, dict]:
        status_path = output_dir.parent / "checkpoints" / "url-status.json"
        if not status_path.exists():
            return {}
        try:
            payload = json.loads(status_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
        if not isinstance(payload, list):
            return {}
        statuses: dict[str, dict] = {}
        for item in payload:
            if not isinstance(item, dict):
                continue
            url = item.get("url")
            if isinstance(url, str) and url:
                statuses[url] = item
        return statuses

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
        tuple_fields = {"category_hierarchy", "specifications", "image_urls", "alternative_products", "variants"}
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

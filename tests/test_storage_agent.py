import csv
import json
import sqlite3
from dataclasses import replace
from pathlib import Path

from src.models import ProductRecord
from src.storage.storage_agent import StorageAgent


def _product(price: str = "1") -> ProductRecord:
    return ProductRecord(
        name="A",
        product_url="https://www.safcodental.com/product/a",
        product_id="safco_a",
        price=price,
        category_hierarchy=("Dental Supplies", "Gloves"),
        specifications=("Spec",),
        image_urls=("https://example.test/a.jpg",),
        variants=({"sku": "V1", "price": "2"},),
        source_category="Gloves",
        source_category_url="https://www.safcodental.com/catalog/gloves",
        extraction_method="deterministic_json_ld",
    )


def test_storage_writes_json_csv_sqlite_and_category_exports(tmp_path):
    output_dir = tmp_path / "output"
    product = _product()
    storage = StorageAgent()

    json_path, csv_path = storage.write_outputs([product], output_dir)
    category_paths = storage.write_category_csv_exports([product], output_dir)
    sqlite_path = storage.write_sqlite([product], output_dir)

    assert json.loads(json_path.read_text(encoding="utf-8"))[0]["variants"][0]["sku"] == "V1"
    csv_row = list(csv.DictReader(csv_path.open(encoding="utf-8-sig")))[0]
    assert csv_row["source_category"] == "Gloves"
    assert json.loads(csv_row["variants"])[0]["sku"] == "V1"
    assert category_paths[0].name == "gloves.csv"

    connection = sqlite3.connect(sqlite_path)
    try:
        row = connection.execute("select price, variants from products where product_id = ?", ("safco_a",)).fetchone()
    finally:
        connection.close()
    assert row[0] == "1"
    assert json.loads(row[1])[0]["sku"] == "V1"


def test_sqlite_upserts_by_product_id(tmp_path):
    output_dir = tmp_path / "output"
    storage = StorageAgent()
    storage.write_sqlite([_product(price="1")], output_dir)
    storage.write_sqlite([replace(_product(price="1"), price="2")], output_dir)

    connection = sqlite3.connect(output_dir / "catalog.sqlite")
    try:
        rows = connection.execute("select product_id, price from products").fetchall()
    finally:
        connection.close()

    assert rows == [("safco_a", "2")]


def test_checkpoint_and_url_status_round_trip(tmp_path):
    output_dir = tmp_path / "output"
    storage = StorageAgent()
    product = _product()

    storage.write_checkpoint([product], output_dir)
    loaded_products = storage.load_checkpoint(output_dir)

    assert loaded_products[0].variants[0]["sku"] == "V1"

    statuses = {
        product.product_url: {
            "url": product.product_url,
            "status": "extracted",
            "retry_count": 0,
            "fallback_used": False,
        }
    }
    storage.write_url_status(statuses, output_dir)

    assert storage.load_url_status(output_dir)[product.product_url]["status"] == "extracted"


def test_clean_run_artifacts_removes_outputs_and_checkpoints_only(tmp_path):
    output_dir = tmp_path / "output"
    checkpoint_dir = tmp_path / "checkpoints"
    category_dir = output_dir / "by-category"
    category_dir.mkdir(parents=True)
    checkpoint_dir.mkdir()
    keep_path = output_dir / "keep.txt"
    keep_path.write_text("keep", encoding="utf-8")
    for path in (
        output_dir / "products.json",
        output_dir / "products.csv",
        output_dir / "catalog.sqlite",
        output_dir / "crawl_report.json",
        category_dir / "gloves.csv",
        checkpoint_dir / "products-checkpoint.json",
        checkpoint_dir / "url-status.json",
    ):
        path.write_text("{}", encoding="utf-8")

    removed = StorageAgent().clean_run_artifacts(output_dir)

    assert keep_path.exists()
    assert not (output_dir / "products.json").exists()
    assert not category_dir.exists()
    assert not (checkpoint_dir / "products-checkpoint.json").exists()
    assert output_dir in {path.parent for path in removed}


def test_atomic_write_retries_transient_permission_error(tmp_path, monkeypatch):
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    output_path = output_dir / "products.json"
    output_path.write_text("[]", encoding="utf-8")
    real_replace = Path.replace
    calls = {"count": 0}

    def flaky_replace(self, target):
        if Path(target).name == "products.json" and calls["count"] == 0:
            calls["count"] += 1
            raise PermissionError("simulated Windows file lock")
        return real_replace(self, target)

    monkeypatch.setattr(Path, "replace", flaky_replace)

    StorageAgent().write_json([_product()], output_dir)

    assert calls["count"] == 1
    assert json.loads(output_path.read_text(encoding="utf-8"))[0]["name"] == "A"

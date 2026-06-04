from src.agents.validator_deduplicator import ValidatorDeduplicatorAgent
from src.models import ProductRecord


def test_validator_tracks_missing_required_and_duplicates():
    products = [
        ProductRecord(name="A", product_url="https://example.test/a", sku="SKU1"),
        ProductRecord(name="Duplicate", product_url="https://example.test/other", sku="SKU1"),
        ProductRecord(name="", product_url="https://example.test/missing-name"),
        ProductRecord(name="Missing URL", product_url=""),
    ]

    valid, summary = ValidatorDeduplicatorAgent().validate_and_deduplicate(products)

    assert [product.name for product in valid] == ["A"]
    assert summary.input_count == 4
    assert summary.valid_count == 1
    assert summary.duplicate_count == 1
    assert summary.skipped_count == 2
    assert summary.missing_required == {"name": 1, "product_url": 1}

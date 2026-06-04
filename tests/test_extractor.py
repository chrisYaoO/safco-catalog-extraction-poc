import json

from src.agents.extractor import ExtractorAgent
from src.models import FetchedPage


def test_extractor_treats_missing_variant_availability_as_out_of_stock():
    html = (
        '<script type="application/ld+json">'
        + json.dumps(
            {
                "@type": "Product",
                "name": "A",
                "url": "https://www.safcodental.com/product/a",
                "offers": {
                    "url": "https://www.safcodental.com/product/a",
                    "availability": "https://schema.org/InStock",
                },
            }
        )
        + "</script>"
    )

    product = ExtractorAgent().extract_product(
        FetchedPage(
            url="https://www.safcodental.com/product/a",
            final_url="https://www.safcodental.com/product/a",
            status_code=200,
            html=html,
        ),
        source_category="Gloves",
        source_category_url="https://www.safcodental.com/catalog/gloves",
        source_position=1,
    )

    assert product.availability == "OutOfStock"


def test_extractor_aggregates_parent_availability_from_variants():
    master_data = json.dumps(
        {
            "SKU1": {
                "sku": "SKU1",
                "name": "Variant one",
                "stock_availability_label": "Backorder",
            },
            "SKU2": {
                "sku": "SKU2",
                "name": "Variant two",
                "stock_availability_label": "Special order",
            },
        }
    )
    html = (
        "<script>"
        f"window.masterData = {json.dumps(master_data)};"
        "</script>"
        '<script type="application/ld+json">'
        + json.dumps(
            {
                "@type": "Product",
                "name": "A",
                "url": "https://www.safcodental.com/product/a",
                "offers": {
                    "url": "https://www.safcodental.com/product/a",
                    "availability": "https://schema.org/InStock",
                },
            }
        )
        + "</script>"
    )

    product = ExtractorAgent().extract_product(
        FetchedPage(
            url="https://www.safcodental.com/product/a",
            final_url="https://www.safcodental.com/product/a",
            status_code=200,
            html=html,
        ),
        source_category="Gloves",
        source_category_url="https://www.safcodental.com/catalog/gloves",
        source_position=1,
    )

    assert product.availability == "Backorder"


def test_extractor_prefers_visible_detail_page_brand_over_seller_json_ld():
    html = (
        '<div class="pdp-brand-review">'
        '<a href="https://www.safcodental.com/shop-by-manufacturer/halyard">'
        "<span>Halyard</span>"
        "</a>"
        "</div>"
        '<script type="application/ld+json">'
        + json.dumps(
            {
                "@type": "Product",
                "name": "Aquasoft",
                "url": "https://www.safcodental.com/product/aquasoft",
                "brand": {"@type": "Brand", "name": "Safco Dental"},
                "offers": {"availability": "https://schema.org/InStock"},
            }
        )
        + "</script>"
    )

    product = ExtractorAgent().extract_product(
        FetchedPage(
            url="https://www.safcodental.com/product/aquasoft",
            final_url="https://www.safcodental.com/product/aquasoft",
            status_code=200,
            html=html,
        ),
        source_category="Gloves",
        source_category_url="https://www.safcodental.com/catalog/gloves",
        source_position=1,
    )

    assert product.brand == "Halyard"


def test_extractor_uses_embedded_manufacturer_name_when_visible_brand_missing():
    html = (
        "<script>"
        'window.productData = {"manufacturer_name":"Halyard"};'
        "</script>"
        '<script type="application/ld+json">'
        + json.dumps(
            {
                "@type": "Product",
                "name": "Aquasoft",
                "url": "https://www.safcodental.com/product/aquasoft",
                "brand": {"@type": "Brand", "name": "Safco Dental"},
            }
        )
        + "</script>"
    )

    product = ExtractorAgent().extract_product(
        FetchedPage(
            url="https://www.safcodental.com/product/aquasoft",
            final_url="https://www.safcodental.com/product/aquasoft",
            status_code=200,
            html=html,
        ),
        source_category="Gloves",
        source_category_url="https://www.safcodental.com/catalog/gloves",
        source_position=1,
    )

    assert product.brand == "Halyard"


def test_extractor_reads_grouped_item_variants_from_master_data():
    master_data = json.dumps(
        {
            "3021302": {
                "id": "42340",
                "sku": "3021302",
                "name": "Aquasoft gloves x-small 300/box",
                "description": "X-small, 300/box",
                "manufacturer_part_number": "43932",
                "manufacturer_name": "Halyard",
                "stock_availability": "in_stock",
                "stock_availability_label": "In stock",
                "product_price": "31.490000",
                "on_offer": True,
                "price_drop": True,
            },
            "3021304": {
                "id": "42343",
                "sku": "3021304",
                "name": "Aquasoft gloves small 300/box",
                "description": "Small, 300/box",
                "manufacturer_part_number": "43933",
                "manufacturer_name": "Halyard",
                "stock_availability_label": "In stock",
                "product_price": "31.490000",
            },
        }
    )
    html = (
        "<script>"
        f"window.masterData = {json.dumps(master_data)};"
        "</script>"
        '<script type="application/ld+json">'
        + json.dumps(
            {
                "@type": "Product",
                "name": "Aquasoft",
                "url": "https://www.safcodental.com/product/aquasoft",
                "brand": {"@type": "Brand", "name": "Safco Dental"},
            }
        )
        + "</script>"
    )

    product = ExtractorAgent().extract_product(
        FetchedPage(
            url="https://www.safcodental.com/product/aquasoft",
            final_url="https://www.safcodental.com/product/aquasoft",
            status_code=200,
            html=html,
        ),
        source_category="Gloves",
        source_category_url="https://www.safcodental.com/catalog/gloves",
        source_position=1,
    )

    assert len(product.variants) == 2
    assert product.variants[0] == {
        "item_number": "3021302",
        "sku": "3021302",
        "magento_product_id": "42340",
        "manufacturer_part_number": "43932",
        "name": "Aquasoft gloves x-small 300/box",
        "description": "X-small, 300/box",
        "brand": "Halyard",
        "availability": "InStock",
        "price": "31.49",
        "source": "magento_master_data",
        "on_offer": True,
        "price_drop": True,
    }


def test_extractor_pack_size_uses_high_confidence_packaging_rules_only():
    extractor = ExtractorAgent()

    assert (
        extractor._extract_unit_or_pack_size(
            ("Each box contains 100 gloves in a dispenser",),
            None,
        )
        == "Each box contains 100 gloves"
    )
    assert (
        extractor._extract_unit_or_pack_size(
            ("Each box contains 200 premium nitrile gloves, offering value",),
            None,
        )
        == "Each box contains 200 premium nitrile gloves"
    )
    assert (
        extractor._extract_unit_or_pack_size(
            ("To purchase a full case, please order as qty of 10 boxes",),
            None,
        )
        is None
    )

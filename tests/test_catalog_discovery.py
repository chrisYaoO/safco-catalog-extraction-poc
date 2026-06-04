from src.agents.catalog_discovery import CatalogDiscoveryAgent
from src.main import _load_category_file


def test_catalog_discovery_extracts_safco_catalog_urls_in_order(tmp_path):
    html = """
    <nav>
      <a href="/catalog/gloves">Dental Exam Gloves</a>
      <a href="https://www.safcodental.com/catalog/sutures-surgical-products?sort=name">Sutures</a>
      <a href="/catalog/gloves">Duplicate Gloves</a>
      <a href="/catalog/gloves/nitrile-gloves">Nested Gloves</a>
      <a href="/product/example">Product Detail</a>
      <a href="/catalog/product_compare/index">Compare Utility</a>
      <a href="/catalog/category/view/s/rubber-dam/id/913">Legacy Route</a>
      <a href="https://example.com/catalog/outside">Outside</a>
    </nav>
    """

    categories = CatalogDiscoveryAgent().discover_categories(
        html,
        "https://www.safcodental.com/catalog",
    )

    assert [category.name for category in categories] == [
        "Dental Exam Gloves",
        "Sutures",
    ]
    assert [category.url for category in categories] == [
        "https://www.safcodental.com/catalog/gloves",
        "https://www.safcodental.com/catalog/sutures-surgical-products",
    ]


def test_catalog_discovery_output_can_feed_category_file_loader(tmp_path):
    categories = CatalogDiscoveryAgent().discover_categories(
        """
        <a href="/catalog/gloves">Dental Exam Gloves</a>
        <a href="/catalog/sutures-surgical-products">Sutures & surgical products</a>
        """,
        "https://www.safcodental.com/catalog",
    )
    category_file = tmp_path / "categories.txt"
    category_file.write_text(CatalogDiscoveryAgent().format_category_file(categories), encoding="utf-8")

    loaded_categories = _load_category_file(category_file)

    assert loaded_categories == categories

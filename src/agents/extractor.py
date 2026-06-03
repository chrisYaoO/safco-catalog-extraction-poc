from __future__ import annotations

from src.models import FetchedPage, ProductRecord
from src.utils.structured_data import find_product_objects


class ExtractorAgent:
    def extract_product(
        self,
        page: FetchedPage,
        source_category: str,
        source_position: int,
    ) -> ProductRecord | None:
        products = find_product_objects(page.html)
        if not products:
            return None
        product = products[0]
        offers = product.get("offers") if isinstance(product.get("offers"), dict) else {}
        brand = product.get("brand") if isinstance(product.get("brand"), dict) else {}
        images = product.get("image") or []
        if isinstance(images, str):
            images = [images]

        product_url = (
            product.get("url")
            or offers.get("url")
            or str(product.get("@id", "")).replace("#product", "")
        )
        if not isinstance(product_url, str) or not product_url:
            product_url = page.final_url

        return ProductRecord(
            name=str(product.get("name") or ""),
            product_url=product_url,
            sku=product.get("sku"),
            brand=brand.get("name"),
            price=offers.get("price"),
            currency=offers.get("priceCurrency"),
            availability=offers.get("availability"),
            description=product.get("description"),
            image_urls=tuple(str(image) for image in images if image),
            source_category=source_category,
            source_position=source_position,
        )

from __future__ import annotations

from src.models import FetchedPage, PageType
from src.utils.structured_data import find_product_objects


class PageClassifierAgent:
    def classify(self, page: FetchedPage) -> PageType:
        final_url = page.final_url.lower()
        if "/product/" in final_url and find_product_objects(page.html):
            return PageType.PRODUCT
        if "/catalog/" in final_url:
            return PageType.CATEGORY
        return PageType.UNKNOWN

from __future__ import annotations

from bs4 import BeautifulSoup

from src.config import TargetCategory
from src.models import CategoryNavigationResult, FetchedPage, ProductLink
from src.utils.structured_data import extract_json_ld, walk_json


class NavigatorAgent:
    def discover_product_links(
        self,
        category: TargetCategory,
        page: FetchedPage,
        limit: int,
    ) -> CategoryNavigationResult:
        ordered_urls = self._discover_ordered_product_urls(page.html)
        links = tuple(
            ProductLink(url=url, position=index + 1, source="category_static_html")
            for index, url in enumerate(ordered_urls[:limit])
        )
        return CategoryNavigationResult(
            category_name=category.name,
            category_url=category.url,
            product_links=links,
        )

    def _discover_ordered_product_urls(self, html: str) -> list[str]:
        urls: list[str] = []
        seen: set[str] = set()

        # Prefer ItemList order because raw Product JSON-LD traversal may not match listing order.
        for root in extract_json_ld(html):
            for item in walk_json(root):
                if not isinstance(item, dict):
                    continue
                if item.get("@type") != "ListItem":
                    continue
                url = self._extract_product_url(item)
                if url and url not in seen:
                    seen.add(url)
                    urls.append(url)

        soup = BeautifulSoup(html, "html.parser")
        for anchor in soup.find_all("a", href=True):
            url = self._normalize_product_url(anchor["href"])
            if url and url not in seen:
                seen.add(url)
                urls.append(url)

        return urls

    def _extract_product_url(self, item: dict) -> str | None:
        direct_url = self._normalize_product_url(item.get("url"))
        if direct_url:
            return direct_url
        nested = item.get("item")
        if isinstance(nested, dict):
            offer = nested.get("offers")
            if isinstance(offer, dict):
                offer_url = self._normalize_product_url(offer.get("url"))
                if offer_url:
                    return offer_url
            nested_id = nested.get("@id")
            return self._normalize_product_url(nested_id.replace("#product", "") if isinstance(nested_id, str) else None)
        return None

    def _normalize_product_url(self, value: object) -> str | None:
        if not isinstance(value, str):
            return None
        if value.startswith("/product/"):
            value = f"https://www.safcodental.com{value}"
        if value.startswith("https://www.safcodental.com/product/"):
            return value.split("#", 1)[0]
        return None

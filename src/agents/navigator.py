from __future__ import annotations

import json
import re

import requests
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
        ordered_urls = self._discover_algolia_product_urls(category=category, html=page.html)
        source = "algolia_category_products"
        if not ordered_urls:
            ordered_urls = self._discover_static_product_urls(page.html)
            source = "category_static_html"

        links = tuple(
            ProductLink(url=url, position=index + 1, source=source)
            for index, url in enumerate(ordered_urls[:limit])
        )
        return CategoryNavigationResult(
            category_name=category.name,
            category_url=category.url,
            product_links=links,
        )

    def _discover_algolia_product_urls(self, category: TargetCategory, html: str) -> list[str]:
        config = self._extract_algolia_config(html)
        if not config:
            return []

        app_id = config.get("applicationId")
        api_key = config.get("apiKey")
        index_name = config.get("indexName")
        if not all(isinstance(value, str) and value for value in (app_id, api_key, index_name)):
            return []

        products_index = f"{index_name}_products"
        headers = {
            "x-algolia-api-key": api_key,
            "x-algolia-application-id": app_id,
            "content-type": "application/json",
            "User-Agent": "Mozilla/5.0",
        }
        base_query = {
            "query": "",
            "hitsPerPage": 100,
            "facetFilters": [
                f"categories.level1:Dental Supplies /// {category.name}",
                "type_id:grouped",
            ],
        }

        try:
            first_payload = self._fetch_algolia_page(
                app_id=app_id,
                products_index=products_index,
                headers=headers,
                query={**base_query, "page": 0},
            )
            nb_pages = int(first_payload.get("nbPages") or 1)
            payloads = [first_payload]
            for page_number in range(1, nb_pages):
                payloads.append(
                    self._fetch_algolia_page(
                        app_id=app_id,
                        products_index=products_index,
                        headers=headers,
                        query={**base_query, "page": page_number},
                    )
                )
        except (requests.RequestException, ValueError):
            return []

        urls: list[str] = []
        seen: set[str] = set()
        for payload in payloads:
            for hit in payload.get("hits", []):
                if not isinstance(hit, dict):
                    continue
                url = self._normalize_product_url(hit.get("url") or hit.get("family_url"))
                if url and url not in seen:
                    seen.add(url)
                    urls.append(url)
        return urls

    def _fetch_algolia_page(
        self,
        app_id: str,
        products_index: str,
        headers: dict[str, str],
        query: dict,
    ) -> dict:
        response = requests.post(
            f"https://{app_id}-dsn.algolia.net/1/indexes/{products_index}/query",
            headers=headers,
            json=query,
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        return payload if isinstance(payload, dict) else {}

    def _extract_algolia_config(self, html: str) -> dict | None:
        match = re.search(r"window\.algoliaConfig\s*=\s*(\{.*?\});", html, re.S)
        if not match:
            return None
        try:
            config = json.loads(match.group(1))
        except json.JSONDecodeError:
            return None
        return config if isinstance(config, dict) else None

    def _discover_static_product_urls(self, html: str) -> list[str]:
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

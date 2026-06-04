from __future__ import annotations

import json
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from src.config import TargetCategory
from src.models import CategoryNavigationResult, FetchedPage, ProductLink
from src.scraper.http_client import HttpClient
from src.utils.structured_data import extract_json_ld, walk_json


class NavigatorAgent:
    def __init__(self, http_client: HttpClient | None = None) -> None:
        self._http_client = http_client

    def discover_product_links(
        self,
        category: TargetCategory,
        page: FetchedPage,
        limit: int,
        fallback_max_pages: int = 25,
        discovery_mode: str = "auto",
    ) -> CategoryNavigationResult:
        if discovery_mode not in {"auto", "algolia", "static-http"}:
            raise ValueError(f"unsupported discovery mode: {discovery_mode}")

        ordered_urls: list[str] = []
        source = "category_http_fallback"
        if discovery_mode in {"auto", "algolia"}:
            ordered_urls = self._discover_algolia_product_urls(category=category, html=page.html)
            source = "algolia_category_products"
        if not ordered_urls and discovery_mode in {"auto", "static-http"}:
            ordered_urls = self._discover_http_fallback_product_urls(
                category=category,
                first_page=page,
                max_pages=fallback_max_pages,
            )
            source = "category_http_fallback"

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
        if not self._http_client:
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
                # Safco's rendered category grid is grouped by this public Algolia facet.
                f"categories.level1:Dental Supplies /// {category.name}",
                "type_id:grouped",
            ],
        }

        try:
            first_payload = self._fetch_algolia_page(
                category_name=category.name,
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
                        category_name=category.name,
                        app_id=app_id,
                        products_index=products_index,
                        headers=headers,
                        query={**base_query, "page": page_number},
                    )
                )
        except Exception:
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
        category_name: str,
        app_id: str,
        products_index: str,
        headers: dict[str, str],
        query: dict,
    ) -> dict:
        return self._http_client.post_json(
            f"https://{app_id}-dsn.algolia.net/1/indexes/{products_index}/query",
            headers=headers,
            payload=query,
            log_fields={
                "request_kind": "algolia_category_products",
                "category": category_name,
                "algolia_page": query.get("page"),
                "algolia_index": products_index,
            },
        )

    def _extract_algolia_config(self, html: str) -> dict | None:
        match = re.search(r"window\.algoliaConfig\s*=\s*(\{.*?\});", html, re.S)
        if not match:
            return None
        try:
            config = json.loads(match.group(1))
        except json.JSONDecodeError:
            return None
        return config if isinstance(config, dict) else None

    def _discover_http_fallback_product_urls(
        self,
        category: TargetCategory,
        first_page: FetchedPage,
        max_pages: int,
    ) -> list[str]:
        urls: list[str] = []
        seen_urls: set[str] = set()
        seen_signatures: set[tuple[str, ...]] = set()

        first_page_urls = self._discover_static_product_urls(first_page.html)
        self._append_new_urls(urls, seen_urls, first_page_urls)
        seen_signatures.add(tuple(first_page_urls))

        if not self._http_client or max_pages <= 1:
            return urls

        for page_number in range(2, max_pages + 1):
            page_url = self._with_page_query(category.url, page_number)
            try:
                fallback_page = self._http_client.fetch(page_url)
            except Exception:
                break

            page_urls = self._discover_static_product_urls(fallback_page.html)
            signature = tuple(page_urls)
            # Stop when pagination repeats or stops adding products; Magento pages can
            # return template-heavy HTML instead of a clear terminal pager marker.
            if not page_urls or signature in seen_signatures:
                break
            seen_signatures.add(signature)
            added_count = self._append_new_urls(urls, seen_urls, page_urls)
            if added_count == 0:
                break

        return urls

    def _append_new_urls(self, urls: list[str], seen: set[str], candidates: list[str]) -> int:
        added_count = 0
        for url in candidates:
            if url in seen:
                continue
            seen.add(url)
            urls.append(url)
            added_count += 1
        return added_count

    def _with_page_query(self, url: str, page_number: int) -> str:
        parts = urlsplit(url)
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        query["page"] = str(page_number)
        return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))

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

from __future__ import annotations

import hashlib
import html
import re

from bs4 import BeautifulSoup

from src.models import FetchedPage, ProductRecord
from src.utils.structured_data import extract_json_ld, find_product_objects, walk_json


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
        description = product.get("description")
        description_text = self._normalize_text(str(description)) if description else None
        specifications = self._extract_specifications(page.html, description_text)

        return ProductRecord(
            name=str(product.get("name") or ""),
            product_url=product_url,
            product_id=self._stable_product_id(product_url),
            sku=product.get("sku"),
            brand=brand.get("name"),
            category_hierarchy=self._extract_category_hierarchy(page.html),
            price=offers.get("price"),
            currency=offers.get("priceCurrency"),
            unit_or_pack_size=self._extract_unit_or_pack_size(specifications, description_text),
            availability=offers.get("availability"),
            description=description_text,
            specifications=specifications,
            image_urls=tuple(str(image) for image in images if image),
            alternative_products=self._extract_alternative_products(page.html),
            source_category=source_category,
            source_position=source_position,
        )

    def _extract_category_hierarchy(self, html_text: str) -> tuple[str, ...]:
        for root in extract_json_ld(html_text):
            for item in walk_json(root):
                if not isinstance(item, dict) or item.get("@type") != "BreadcrumbList":
                    continue
                crumbs = item.get("itemListElement")
                if not isinstance(crumbs, list):
                    continue
                names: list[str] = []
                for crumb in sorted(crumbs, key=lambda value: value.get("position", 0) if isinstance(value, dict) else 0):
                    if not isinstance(crumb, dict):
                        continue
                    name = crumb.get("name")
                    if isinstance(name, str) and name not in {"Home"}:
                        names.append(self._normalize_text(name))
                if len(names) > 1:
                    return tuple(names[:-1])
        return ()

    def _extract_specifications(self, html_text: str, description: str | None) -> tuple[str, ...]:
        soup = BeautifulSoup(html_text, "html.parser")
        values: list[str] = []
        description_section = soup.select_one("section#description")
        if description_section:
            for item in description_section.find_all("li"):
                text = self._normalize_text(item.get_text(" ", strip=True))
                if text and text not in values:
                    values.append(text)

        if not values and description:
            for line in re.split(r"[\r\n]+", description):
                for part in self._split_specification_text(line):
                    if part and part not in values:
                        values.append(part)
        return tuple(values)

    def _split_specification_text(self, value: str) -> tuple[str, ...]:
        text = self._normalize_text(value)
        if not text:
            return ()
        parts = [self._normalize_text(part) for part in re.split(r"\s*\u2022\s*", text)]
        return tuple(part for part in parts if part)

    def _extract_unit_or_pack_size(
        self,
        specifications: tuple[str, ...],
        description: str | None,
    ) -> str | None:
        patterns = [
            r"\b\d+\s*(?:gloves|sponges|pieces|pcs|items|sutures|blades)\s+per\s+(?:box|pack|case)\b",
            r"\b\d+\s*/\s*(?:box|pack|case|pkg)\b",
            r"\b(?:box|pack|case)\s+of\s+\d+\b",
            r"\b\d+\s+(?:boxes|packs|cases)\s+to\s+purchase\s+a\s+case\b",
        ]
        candidates = list(specifications)
        if description:
            candidates.append(description)
        for candidate in candidates:
            for pattern in patterns:
                match = re.search(pattern, candidate, re.I)
                if match:
                    return self._normalize_text(match.group(0))
        return None

    def _extract_alternative_products(self, html_text: str) -> tuple[str, ...]:
        soup = BeautifulSoup(html_text, "html.parser")
        urls: list[str] = []
        seen: set[str] = set()
        for container_id in ("relatedProducts", "frequentlyBoughtTogether", "trendItems"):
            container = soup.find(id=container_id)
            if not container:
                continue
            for anchor in container.find_all("a", href=True):
                url = anchor["href"].split("#", 1)[0]
                if url.startswith("https://www.safcodental.com/product/") and url not in seen:
                    seen.add(url)
                    urls.append(url)
        return tuple(urls)

    def _normalize_text(self, value: str) -> str:
        return " ".join(html.unescape(value).split())

    def _stable_product_id(self, product_url: str) -> str:
        normalized_url = product_url.strip().lower().rstrip("/")
        return f"safco_{hashlib.sha256(normalized_url.encode('utf-8')).hexdigest()[:16]}"

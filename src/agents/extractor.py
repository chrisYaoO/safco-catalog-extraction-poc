from __future__ import annotations

import hashlib
import html
import json
import re
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup

from src.models import FetchedPage, JsonObject, ProductRecord
from src.utils.structured_data import extract_json_ld, find_product_objects, walk_json


class ExtractorAgent:
    def extract_product(
        self,
        page: FetchedPage,
        source_category: str,
        source_category_url: str,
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
        variants = self._extract_variants(page.html, product_url)

        return ProductRecord(
            name=str(product.get("name") or ""),
            product_url=product_url,
            product_id=self._stable_product_id(product_url),
            sku=product.get("sku"),
            brand=self._extract_brand(page.html, brand.get("name")),
            category_hierarchy=self._extract_category_hierarchy(page.html),
            price=offers.get("price"),
            currency=offers.get("priceCurrency"),
            unit_or_pack_size=self._extract_unit_or_pack_size(specifications, description_text),
            availability=self._aggregate_variant_availability(variants),
            description=description_text,
            specifications=specifications,
            image_urls=tuple(str(image) for image in images if image),
            alternative_products=self._extract_alternative_products(page.html),
            variants=variants,
            source_category=source_category,
            source_category_url=source_category_url,
            source_position=source_position,
            extraction_method="deterministic_json_ld",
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
            r"\b(?:each\s+)?box\s+contains\s+\d+\s+(?:[\w-]+\s+){0,3}(?:gloves|sponges|pieces|pcs|items|sutures|blades)\b",
            r"\b\d+\s*(?:[\w-]+\s+){0,3}(?:gloves|sponges|pieces|pcs|items|sutures|blades)\s+per\s+(?:box|pack|case|bag|bottle|vial)\b",
            r"\b(?:box|pack|case|bag|bottle|vial)\s+of\s+\d+\b",
            r"\b\d+\s*/\s*(?:box|pack|case|pkg|bag|bottle|vial)\b",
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

    def _extract_brand(self, html_text: str, json_ld_brand: object) -> str | None:
        soup = BeautifulSoup(html_text, "html.parser")
        # Safco's JSON-LD can expose the seller as the brand; prefer the visible
        # manufacturer link because it matches what a reviewer sees on the PDP.
        for selector in (
            ".pdp-brand-review a[href*='/shop-by-manufacturer/']",
            ".product-manufacturer a[href*='/shop-by-manufacturer/']",
        ):
            brand_link = soup.select_one(selector)
            if brand_link:
                brand = self._optional_normalized(brand_link.get_text(" ", strip=True))
                if brand:
                    return brand

        for script in soup.find_all("script"):
            script_text = script.string or script.get_text()
            match = re.search(r'"manufacturer_name"\s*:\s*"([^"]+)"', script_text)
            if match:
                return self._normalize_text(json.loads(f'"{match.group(1)}"'))

        return self._optional_normalized(json_ld_brand)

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

    def _extract_variants(self, html_text: str, parent_product_url: str) -> tuple[JsonObject, ...]:
        variants: list[JsonObject] = []
        seen: set[str] = set()

        # Grouped products expose child item rows through different static
        # sources depending on page type, so merge them by the strongest key.
        for variant in self._extract_master_data_variants(html_text):
            key = self._variant_key(variant)
            if key and key not in seen:
                seen.add(key)
                variants.append(variant)

        for product in find_product_objects(html_text)[1:]:
            if not isinstance(product, dict):
                continue
            variant = self._variant_from_product_object(product)
            key = self._variant_key(variant)
            if key and variant.get("product_url") != parent_product_url and key not in seen:
                seen.add(key)
                variants.append(variant)

        soup = BeautifulSoup(html_text, "html.parser")
        for element in soup.find_all(attrs={"data-product-sku": True}):
            variant = self._variant_from_static_element(element)
            key = self._variant_key(variant)
            if key and key not in seen:
                seen.add(key)
                variants.append(variant)

        return tuple(variants)

    def _extract_master_data_variants(self, html_text: str) -> tuple[JsonObject, ...]:
        match = re.search(r'window\.masterData\s*=\s*"((?:\\.|[^"\\])*)"', html_text)
        if not match:
            return ()
        try:
            master_data_text = json.loads(f'"{match.group(1)}"')
            master_data = json.loads(master_data_text)
        except json.JSONDecodeError:
            return ()
        if not isinstance(master_data, dict):
            return ()

        variants: list[JsonObject] = []
        for item_number, item in master_data.items():
            if not isinstance(item, dict):
                continue
            variant: JsonObject = {
                "item_number": self._optional_normalized(item_number),
                "sku": self._optional_normalized(item.get("sku") or item_number),
                "magento_product_id": self._optional_normalized(item.get("id")),
                "manufacturer_part_number": self._optional_normalized(item.get("manufacturer_part_number")),
                "name": self._optional_normalized(item.get("name")),
                "description": self._optional_normalized(item.get("description")),
                "brand": self._optional_normalized(item.get("manufacturer_name")),
                "availability": self._normalize_master_data_availability(item.get("stock_availability_label") or item.get("stock_availability")),
                "price": self._normalize_price(item.get("product_price")),
                "source": "magento_master_data",
            }
            currency = self._optional_normalized(item.get("currency"))
            if currency:
                variant["currency"] = currency
            for flag in ("on_offer", "price_drop"):
                if isinstance(item.get(flag), bool):
                    variant[flag] = item[flag]
            variants.append({key: value for key, value in variant.items() if value is not None and value != ""})
        return tuple(variants)

    def _variant_from_product_object(self, product: dict) -> JsonObject:
        offers = product.get("offers") if isinstance(product.get("offers"), dict) else {}
        brand = product.get("brand") if isinstance(product.get("brand"), dict) else {}
        variant: JsonObject = {
            "name": self._optional_normalized(product.get("name")),
            "sku": self._optional_normalized(product.get("sku")),
            "brand": self._optional_normalized(brand.get("name")),
            "product_url": self._optional_normalized(product.get("url") or offers.get("url")),
            "price": self._optional_normalized(offers.get("price")),
            "currency": self._optional_normalized(offers.get("priceCurrency")),
            "availability": self._normalize_availability(offers.get("availability")),
        }
        return {key: value for key, value in variant.items() if value}

    def _variant_from_static_element(self, element) -> JsonObject:
        price_element = element.select_one(".price, [data-price-amount]")
        price = None
        if price_element:
            price = price_element.get("data-price-amount") or price_element.get_text(" ", strip=True)

        variant: JsonObject = {
            "name": self._optional_normalized(element.get("data-product-name") or element.get_text(" ", strip=True)),
            "sku": self._optional_normalized(element.get("data-product-sku")),
            "product_id": self._optional_normalized(element.get("data-product-id")),
            "price": self._optional_normalized(price),
        }
        return {key: value for key, value in variant.items() if value}

    def _variant_key(self, variant: JsonObject) -> str | None:
        for key in ("sku", "product_url", "product_id", "name"):
            value = variant.get(key)
            if isinstance(value, str) and value:
                return f"{key}:{value.lower()}"
        return None

    def _optional_normalized(self, value: object) -> str | None:
        if value is None:
            return None
        text = self._normalize_text(str(value))
        return text or None

    def _normalize_text(self, value: str) -> str:
        return " ".join(html.unescape(value).split())

    def _normalize_availability(self, value: object) -> str | None:
        text = self._optional_normalized(value)
        if not text:
            return None
        return text.rsplit("/", 1)[-1] if text.startswith("https://schema.org/") else text

    def _normalize_master_data_availability(self, value: object) -> str | None:
        text = self._optional_normalized(value)
        if not text:
            return None
        normalized = text.lower().replace("_", " ")
        if normalized == "in stock":
            return "InStock"
        if normalized == "out of stock":
            return "OutOfStock"
        return text

    def _aggregate_variant_availability(self, variants: tuple[JsonObject, ...]) -> str | None:
        values = {
            value
            for variant in variants
            if isinstance((value := self._optional_normalized(variant.get("availability"))), str)
        }
        if not values:
            return "OutOfStock"
        for value in ("InStock", "Backorder", "Special order", "Direct from manufacturer", "Non-purchasable"):
            if value in values:
                return value
        return "Mixed" if len(values) > 1 else next(iter(values))

    def _normalize_price(self, value: object) -> str | None:
        text = self._optional_normalized(value)
        if not text:
            return None
        try:
            return format(Decimal(text), "f").rstrip("0").rstrip(".")
        except InvalidOperation:
            return text

    def _stable_product_id(self, product_url: str) -> str:
        normalized_url = product_url.strip().lower().rstrip("/")
        return f"safco_{hashlib.sha256(normalized_url.encode('utf-8')).hexdigest()[:16]}"

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from bs4 import BeautifulSoup

from src.models import JsonObject


def extract_json_ld(html: str) -> list[Any]:
    soup = BeautifulSoup(html, "html.parser")
    values: list[Any] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        text = script.string or script.get_text()
        if not text or not text.strip():
            continue
        try:
            values.append(json.loads(text.strip()))
        except json.JSONDecodeError:
            continue
    return values


def walk_json(value: Any) -> Iterable[Any]:
    stack = [value]
    while stack:
        item = stack.pop(0)
        yield item
        if isinstance(item, dict):
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)


def find_product_objects(html: str) -> list[JsonObject]:
    products: list[JsonObject] = []
    for root in extract_json_ld(html):
        for item in walk_json(root):
            if not isinstance(item, dict):
                continue
            item_type = item.get("@type")
            types = item_type if isinstance(item_type, list) else [item_type]
            if "Product" in types:
                products.append(item)
    return products

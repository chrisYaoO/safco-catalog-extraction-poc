from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class PageType(str, Enum):
    CATEGORY = "category"
    PRODUCT = "product"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class FetchedPage:
    url: str
    final_url: str
    status_code: int
    html: str


@dataclass(frozen=True)
class ProductLink:
    url: str
    position: int
    source: str


@dataclass(frozen=True)
class CategoryNavigationResult:
    category_name: str
    category_url: str
    product_links: tuple[ProductLink, ...]


@dataclass(frozen=True)
class ProductRecord:
    name: str
    product_url: str
    product_id: str | None = None
    scraped_at: str | None = None
    crawl_run_id: str | None = None
    sku: str | None = None
    brand: str | None = None
    category_hierarchy: tuple[str, ...] = field(default_factory=tuple)
    price: str | None = None
    currency: str | None = None
    unit_or_pack_size: str | None = None
    availability: str | None = None
    description: str | None = None
    specifications: tuple[str, ...] = field(default_factory=tuple)
    image_urls: tuple[str, ...] = field(default_factory=tuple)
    alternative_products: tuple[str, ...] = field(default_factory=tuple)
    variants: tuple[JsonObject, ...] = field(default_factory=tuple)
    source_category: str | None = None
    source_category_url: str | None = None
    source_position: int | None = None
    extraction_method: str | None = None


@dataclass(frozen=True)
class ValidationSummary:
    input_count: int
    valid_count: int
    duplicate_count: int
    skipped_count: int
    missing_required: dict[str, int]


@dataclass(frozen=True)
class ScrapeResult:
    products: tuple[ProductRecord, ...]
    validation: ValidationSummary
    output_path: Path | None
    csv_output_path: Path | None = None


JsonObject = dict[str, Any]

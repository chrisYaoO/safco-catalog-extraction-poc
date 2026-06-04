from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class TargetCategory:
    name: str
    url: str


@dataclass(frozen=True)
class ScraperConfig:
    target_categories: tuple[TargetCategory, ...]
    output_dir: Path
    log_dir: Path
    default_scrape_limit_per_category: int
    fallback_max_pages_per_category: int
    write_category_csv_exports: bool
    write_sqlite_output: bool
    request_delay_seconds: float
    request_timeout_seconds: float
    max_retries: int
    user_agent: str
    discovery_mode: str = "auto"


DEFAULT_CONFIG = ScraperConfig(
    target_categories=(
        TargetCategory(
            name="Sutures & surgical products",
            url="https://www.safcodental.com/catalog/sutures-surgical-products",
        ),
        TargetCategory(
            name="Dental Exam Gloves",
            url="https://www.safcodental.com/catalog/gloves",
        ),
    ),
    output_dir=PROJECT_ROOT / "data" / "output",
    log_dir=PROJECT_ROOT / "logs",
    default_scrape_limit_per_category=20,
    fallback_max_pages_per_category=25,
    write_category_csv_exports=True,
    write_sqlite_output=True,
    request_delay_seconds=0.3,
    request_timeout_seconds=10.0,
    max_retries=3,
    user_agent="SafcoCatalogExtractionPOC/0.1",
    discovery_mode="auto",
)

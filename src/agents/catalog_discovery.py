from __future__ import annotations

from urllib.parse import urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from src.config import TargetCategory


class CatalogDiscoveryAgent:
    def discover_categories(self, html: str, base_url: str) -> tuple[TargetCategory, ...]:
        soup = BeautifulSoup(html, "html.parser")
        categories: list[TargetCategory] = []
        seen_urls: set[str] = set()

        for anchor in soup.find_all("a", href=True):
            url = self._normalize_catalog_url(anchor["href"], base_url)
            if not url or url in seen_urls:
                continue
            name = " ".join(anchor.get_text(" ", strip=True).split())
            if not name:
                name = self._category_name_from_url(url)
            if not name:
                continue
            seen_urls.add(url)
            categories.append(TargetCategory(name=name, url=url))

        return tuple(categories)

    def format_category_file(self, categories: tuple[TargetCategory, ...]) -> str:
        lines = [
            "# Discovered Safco catalog categories. Reuse with: python -m src.main --live --category-file data/categories.txt",
        ]
        lines.extend(f"{category.name}|{category.url}" for category in categories)
        return "\n".join(lines) + "\n"

    def _normalize_catalog_url(self, href: object, base_url: str) -> str | None:
        if not isinstance(href, str):
            return None
        absolute = urljoin(base_url, href.split("#", 1)[0])
        parts = urlsplit(absolute)
        if parts.scheme not in {"http", "https"}:
            return None
        if parts.netloc.lower() != "www.safcodental.com":
            return None
        path = parts.path.rstrip("/")
        if not path.startswith("/catalog/"):
            return None
        if path in {"", "/catalog"}:
            return None
        # Keep the generated category file lightweight: top-level catalog entries
        # feed the existing per-category crawler, while deeper subcategories stay out.
        if path.removeprefix("/catalog/").count("/") > 0:
            return None
        if path.startswith(("/catalog/product_compare", "/catalog/category/view")):
            return None
        return urlunsplit((parts.scheme, parts.netloc, path, "", ""))

    def _category_name_from_url(self, url: str) -> str:
        slug = urlsplit(url).path.rstrip("/").split("/")[-1]
        return " ".join(part for part in slug.replace("_", "-").split("-") if part).title()

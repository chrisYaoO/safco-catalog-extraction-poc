from __future__ import annotations

from src.agents.extractor import ExtractorAgent
from src.agents.navigator import NavigatorAgent
from src.agents.page_classifier import PageClassifierAgent
from src.agents.validator_deduplicator import ValidatorDeduplicatorAgent
from src.config import ScraperConfig
from src.models import PageType, ProductRecord, ScrapeResult
from src.scraper.http_client import HttpClient
from src.storage.storage_agent import StorageAgent


class ScrapeRunner:
    def __init__(
        self,
        config: ScraperConfig,
        http_client: HttpClient | None = None,
        navigator: NavigatorAgent | None = None,
        classifier: PageClassifierAgent | None = None,
        extractor: ExtractorAgent | None = None,
        validator: ValidatorDeduplicatorAgent | None = None,
        storage: StorageAgent | None = None,
    ) -> None:
        self._config = config
        self._http_client = http_client or HttpClient(config)
        self._navigator = navigator or NavigatorAgent()
        self._classifier = classifier or PageClassifierAgent()
        self._extractor = extractor or ExtractorAgent()
        self._validator = validator or ValidatorDeduplicatorAgent()
        self._storage = storage or StorageAgent()

    def run(self, dry_run: bool = True) -> ScrapeResult:
        products: list[ProductRecord] = []

        if dry_run:
            valid_products, validation = self._validator.validate_and_deduplicate(products)
            return ScrapeResult(
                products=tuple(valid_products),
                validation=validation,
                output_path=None,
                csv_output_path=None,
            )

        for category in self._config.target_categories:
            category_page = self._http_client.fetch(category.url)
            if self._classifier.classify(category_page) != PageType.CATEGORY:
                continue

            navigation = self._navigator.discover_product_links(
                category=category,
                page=category_page,
                limit=self._config.default_scrape_limit_per_category,
            )

            for link in navigation.product_links:
                product_page = self._http_client.fetch(link.url)
                if self._classifier.classify(product_page) != PageType.PRODUCT:
                    continue
                product = self._extractor.extract_product(
                    page=product_page,
                    source_category=navigation.category_name,
                    source_position=link.position,
                )
                if product:
                    products.append(product)

        valid_products, validation = self._validator.validate_and_deduplicate(products)
        output_path = self._storage.write_json(valid_products, self._config.output_dir)
        csv_output_path = self._storage.write_csv(valid_products, self._config.output_dir)
        return ScrapeResult(
            products=tuple(valid_products),
            validation=validation,
            output_path=output_path,
            csv_output_path=csv_output_path,
        )

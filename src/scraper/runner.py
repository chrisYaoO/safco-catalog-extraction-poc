from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from uuid import uuid4

from src.agents.extractor import ExtractorAgent
from src.agents.navigator import NavigatorAgent
from src.agents.page_classifier import PageClassifierAgent
from src.agents.validator_deduplicator import ValidatorDeduplicatorAgent
from src.config import ScraperConfig
from src.models import PageType, ProductRecord, ScrapeResult
from src.scraper.http_client import HttpClient
from src.storage.storage_agent import StorageAgent
from src.utils.run_logger import RunLogger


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
        logger: RunLogger | None = None,
    ) -> None:
        self._config = config
        self._logger = logger or RunLogger(config.log_dir)
        self._http_client = http_client or HttpClient(config, self._logger)
        self._navigator = navigator or NavigatorAgent(self._http_client)
        self._classifier = classifier or PageClassifierAgent()
        self._extractor = extractor or ExtractorAgent()
        self._validator = validator or ValidatorDeduplicatorAgent()
        self._storage = storage or StorageAgent()

    def run(self, dry_run: bool = True) -> ScrapeResult:
        products: list[ProductRecord] = []
        had_partial_failure = False
        crawl_run_id = uuid4().hex
        scraped_at = datetime.now(timezone.utc).isoformat()

        if dry_run:
            self._logger.info("dry_run_started", crawl_run_id=crawl_run_id)
            valid_products, validation = self._validator.validate_and_deduplicate(products)
            return ScrapeResult(
                products=tuple(valid_products),
                validation=validation,
                output_path=None,
                csv_output_path=None,
            )

        checkpoint_products = self._storage.load_checkpoint(self._config.output_dir)
        url_status = self._storage.load_url_status(self._config.output_dir)
        products_by_url = {product.product_url: product for product in checkpoint_products}
        self._logger.info(
            "run_started",
            checkpoint_count=len(checkpoint_products),
            url_status_count=len(url_status),
            crawl_run_id=crawl_run_id,
        )

        for category in self._config.target_categories:
            self._logger.info("category_started", category=category.name, url=category.url)
            try:
                category_page = self._http_client.fetch(category.url)
            except Exception as error:
                had_partial_failure = True
                self._logger.warning("category_fetch_skipped", category=category.name, url=category.url, error=str(error))
                continue
            if self._classifier.classify(category_page) != PageType.CATEGORY:
                had_partial_failure = True
                self._logger.warning("category_classification_skipped", category=category.name, url=category.url)
                continue

            navigation = self._navigator.discover_product_links(
                category=category,
                page=category_page,
                limit=self._config.default_scrape_limit_per_category,
                fallback_max_pages=self._config.fallback_max_pages_per_category,
            )
            self._logger.info("product_links_discovered", category=category.name, count=len(navigation.product_links))

            for link in navigation.product_links:
                self._mark_url_status(
                    url_status,
                    url=link.url,
                    status="fallback_used" if link.source == "category_http_fallback" else "pending",
                    category=navigation.category_name,
                    category_url=navigation.category_url,
                    position=link.position,
                    discovery_source=link.source,
                    crawl_run_id=crawl_run_id,
                    scraped_at=scraped_at,
                )
                self._storage.write_url_status(url_status, self._config.output_dir)
                if link.url in products_by_url:
                    checkpoint_product = self._with_run_metadata(
                        products_by_url[link.url],
                        crawl_run_id=crawl_run_id,
                        scraped_at=scraped_at,
                        source_category_url=navigation.category_url,
                    )
                    products.append(checkpoint_product)
                    products_by_url[link.url] = checkpoint_product
                    self._mark_url_status(
                        url_status,
                        url=link.url,
                        status="extracted",
                        category=navigation.category_name,
                        category_url=navigation.category_url,
                        position=link.position,
                        discovery_source=link.source,
                        crawl_run_id=crawl_run_id,
                        scraped_at=scraped_at,
                        failure_reason=None,
                    )
                    self._storage.write_url_status(url_status, self._config.output_dir)
                    self._logger.info("product_checkpoint_reused", url=link.url, category=category.name)
                    continue
                try:
                    product_page = self._http_client.fetch(link.url)
                except Exception as error:
                    had_partial_failure = True
                    self._mark_url_status(
                        url_status,
                        url=link.url,
                        status="failed",
                        category=navigation.category_name,
                        category_url=navigation.category_url,
                        position=link.position,
                        discovery_source=link.source,
                        crawl_run_id=crawl_run_id,
                        scraped_at=scraped_at,
                        failure_reason=f"fetch_failed: {error}",
                        increment_retry=True,
                    )
                    self._storage.write_url_status(url_status, self._config.output_dir)
                    self._logger.warning("product_fetch_skipped", url=link.url, category=category.name, error=str(error))
                    continue
                self._mark_url_status(
                    url_status,
                    url=link.url,
                    status="fetched",
                    category=navigation.category_name,
                    category_url=navigation.category_url,
                    position=link.position,
                    discovery_source=link.source,
                    crawl_run_id=crawl_run_id,
                    scraped_at=scraped_at,
                    failure_reason=None,
                )
                self._storage.write_url_status(url_status, self._config.output_dir)
                if self._classifier.classify(product_page) != PageType.PRODUCT:
                    had_partial_failure = True
                    self._mark_url_status(
                        url_status,
                        url=link.url,
                        status="skipped",
                        category=navigation.category_name,
                        category_url=navigation.category_url,
                        position=link.position,
                        discovery_source=link.source,
                        crawl_run_id=crawl_run_id,
                        scraped_at=scraped_at,
                        failure_reason="classification_not_product",
                    )
                    self._storage.write_url_status(url_status, self._config.output_dir)
                    self._logger.warning("product_classification_skipped", url=link.url, category=category.name)
                    continue
                product = self._extractor.extract_product(
                    page=product_page,
                    source_category=navigation.category_name,
                    source_category_url=navigation.category_url,
                    source_position=link.position,
                )
                if product:
                    product = self._with_run_metadata(
                        product,
                        crawl_run_id=crawl_run_id,
                        scraped_at=scraped_at,
                        source_category_url=navigation.category_url,
                    )
                    products.append(product)
                    products_by_url[product.product_url] = product
                    self._storage.write_checkpoint(list(products_by_url.values()), self._config.output_dir)
                    self._mark_url_status(
                        url_status,
                        url=link.url,
                        status="extracted",
                        category=navigation.category_name,
                        category_url=navigation.category_url,
                        position=link.position,
                        discovery_source=link.source,
                        crawl_run_id=crawl_run_id,
                        scraped_at=scraped_at,
                        failure_reason=None,
                    )
                    self._storage.write_url_status(url_status, self._config.output_dir)
                    self._logger.info("product_extracted", url=product.product_url, name=product.name)
                else:
                    had_partial_failure = True
                    self._mark_url_status(
                        url_status,
                        url=link.url,
                        status="skipped",
                        category=navigation.category_name,
                        category_url=navigation.category_url,
                        position=link.position,
                        discovery_source=link.source,
                        crawl_run_id=crawl_run_id,
                        scraped_at=scraped_at,
                        failure_reason="extraction_returned_none",
                    )
                    self._storage.write_url_status(url_status, self._config.output_dir)
                    self._logger.warning("product_extraction_skipped", url=link.url, category=category.name)

        valid_products, validation = self._validator.validate_and_deduplicate(products)
        output_path = None
        csv_output_path = None
        if had_partial_failure and self._storage.outputs_exist(self._config.output_dir):
            self._logger.warning(
                "output_write_skipped_due_to_partial_run",
                valid_count=validation.valid_count,
                existing_output_dir=str(self._config.output_dir),
            )
        else:
            output_path, csv_output_path = self._storage.write_outputs(valid_products, self._config.output_dir)
            if self._config.write_sqlite_output:
                sqlite_output_path = self._storage.write_sqlite(valid_products, self._config.output_dir)
                self._logger.info("sqlite_output_written", path=str(sqlite_output_path))
            if self._config.write_category_csv_exports:
                category_csv_paths = self._storage.write_category_csv_exports(valid_products, self._config.output_dir)
                self._logger.info(
                    "category_csv_exports_written",
                    count=len(category_csv_paths),
                    paths=[str(path) for path in category_csv_paths],
                )
        self._storage.write_checkpoint(list(products_by_url.values()), self._config.output_dir)
        self._storage.write_url_status(url_status, self._config.output_dir)
        self._logger.info(
            "run_completed",
            valid_count=validation.valid_count,
            duplicate_count=validation.duplicate_count,
            skipped_count=validation.skipped_count,
            partial_failure=had_partial_failure,
            crawl_run_id=crawl_run_id,
            json_output=str(output_path),
            csv_output=str(csv_output_path),
        )
        return ScrapeResult(
            products=tuple(valid_products),
            validation=validation,
            output_path=output_path,
            csv_output_path=csv_output_path,
        )

    def _mark_url_status(
        self,
        statuses: dict[str, dict],
        url: str,
        status: str,
        category: str,
        category_url: str,
        position: int,
        discovery_source: str,
        crawl_run_id: str,
        scraped_at: str,
        failure_reason: str | None = None,
        increment_retry: bool = False,
    ) -> None:
        current = statuses.get(url, {})
        retry_count = int(current.get("retry_count") or 0)
        if increment_retry:
            retry_count += 1
        statuses[url] = {
            "url": url,
            "status": status,
            "source_category": category,
            "source_category_url": category_url,
            "source_position": position,
            "discovery_source": discovery_source,
            "fallback_used": discovery_source == "category_http_fallback",
            "failure_reason": failure_reason,
            "retry_count": retry_count,
            "crawl_run_id": crawl_run_id,
            "updated_at": scraped_at,
        }

    def _with_run_metadata(
        self,
        product: ProductRecord,
        crawl_run_id: str,
        scraped_at: str,
        source_category_url: str,
    ) -> ProductRecord:
        return replace(
            product,
            crawl_run_id=crawl_run_id,
            scraped_at=scraped_at,
            source_category_url=product.source_category_url or source_category_url,
            extraction_method=product.extraction_method or "checkpoint_reuse",
        )

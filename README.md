# Safco Catalog Extraction POC

Runnable proof of concept for extracting structured product catalog data from Safco Dental Supply.

The project targets the two required assignment categories:

- Sutures & surgical products: https://www.safcodental.com/catalog/sutures-surgical-products
- Dental Exam Gloves: https://www.safcodental.com/catalog/gloves

It produces reviewer-friendly JSON and CSV exports, a small SQLite database, category-level CSV files, logs, checkpoints, and a crawl quality report.

The project is designed to run from a clean virtual environment with only `requirements.txt` installed. No API keys, browser drivers, or LLM credentials are required for the current public-data workflow.

## What Is Included

- Agent-based crawl workflow with separate navigation, classification, extraction, validation, storage, and reporting responsibilities.
- Deterministic extraction from public static HTML, JSON-LD, breadcrumbs, visible manufacturer links, and Magento grouped-product data.
- Lightweight top-level category URL discovery from Safco's `/catalog` page into a reusable category list file.
- Product URL discovery through Safco's public Algolia product index, with static HTML pagination as a fallback.
- Retry handling, checkpoint reuse, URL status tracking, deduplication, and atomic output writes.
- Tests for extraction, fallback discovery, storage, reporting, runner status tracking, and validation.

## Assignment Coverage

This POC addresses the assignment scope as follows:

- Product extraction: extracts name, brand, SKU, URL, price, currency, availability, descriptions, specifications, images, categories, variants, and pack-size information when visible in public page data.
- Structured output: writes JSON, CSV, SQLite, category CSVs, checkpoints, logs, and a crawl quality report.
- Agentic workflow: separates catalog category discovery, product URL navigation, page classification, extraction, validation and deduplication, storage, reporting, and orchestration.
- Production-minded design: includes retries, request delay, checkpointing, URL status tracking, deduplication, idempotent writes, config-driven execution, and validation reporting.
- Sample output: includes product records from both assignment target categories.

## Setup

Use Python 3.11 or newer.

Windows:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Linux/macOS:

```bash
python3.11 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

## Run

Windows:

```powershell
.\.venv\Scripts\python.exe -m src.main
.\.venv\Scripts\python.exe -m src.main --discover-categories
.\.venv\Scripts\python.exe -m src.main --live
.\.venv\Scripts\python.exe -m src.main --validate
.\.venv\Scripts\python.exe -m pytest
```

Linux/macOS:

```bash
./.venv/bin/python -m src.main
./.venv/bin/python -m src.main --discover-categories
./.venv/bin/python -m src.main --live
./.venv/bin/python -m src.main --validate
./.venv/bin/python -m pytest
```

Command meanings:

- No flag: dry-run wiring check; no network crawl.
- `--discover-categories`: fetch `https://www.safcodental.com/catalog`, discover top-level Safco category URLs, write `data/categories.txt`, and exit.
- `--live`: crawl the configured target categories and write outputs.
- `--validate`: inspect existing outputs and regenerate `data/output/crawl_report.json`.
- `pytest`: run the local test suite.

Useful optional flags:

- `--limit N`: maximum product detail pages per category.
- `--request-delay SECONDS`: delay between successful HTTP requests.
- `--fresh`: remove current output/checkpoint artifacts before a live crawl.
- `--category-url "Name|https://..."`: crawl a custom category.
- `--category-file categories.txt`: read custom categories from a UTF-8 text file. The generated `data/categories.txt` can be reused here.
- `--discovery-mode auto|algolia|static-http`: choose the product URL discovery strategy.

## Current Sample Output

Committed sample outputs are in `data/output/`:

- `products.json`: canonical structured product records.
- `products.csv`: spreadsheet-friendly export of the same records.
- `catalog.sqlite`: SQLite table for query/upsert demonstration.
- `by-category/*.csv`: category-specific CSV exports.
- `crawl_report.json`: output quality summary.

The current sample contains 157 product records:

- 56 from Sutures & surgical products.
- 101 from Dental Exam Gloves.

Example validation summary from the current crawl report:

- `total_products`: 157.
- `Sutures & surgical products`: 56.
- `Dental Exam Gloves`: 101.
- `duplicate_records`: 0.
- `missing_required_name`: 0.
- `missing_required_product_url`: 0.
- `failed_product_urls`: 0.

## Reproducing Sample Output

The committed sample output can be regenerated from a clean checkout with these commands:

Windows:

```powershell
.\.venv\Scripts\python.exe -m src.main --discover-categories
.\.venv\Scripts\python.exe -m src.main --live --fresh --limit 200
.\.venv\Scripts\python.exe -m src.main --validate
.\.venv\Scripts\python.exe -m pytest
```

Linux/macOS:

```bash
./.venv/bin/python -m src.main --discover-categories
./.venv/bin/python -m src.main --live --fresh --limit 200
./.venv/bin/python -m src.main --validate
./.venv/bin/python -m pytest
```

`--discover-categories` regenerates the lightweight top-level category list in `data/categories.txt`. The sample output crawl still uses the two default assignment categories from `src/config.py`; `--limit 200` is high enough to include the currently discovered product-family URLs for those two categories. `--validate` regenerates `data/output/crawl_report.json` from the output files and URL status checkpoint.

## Architecture

The implementation is intentionally split into small agents instead of one large scraper:

- `CatalogDiscoveryAgent`: discovers top-level category URLs from Safco's catalog landing page and writes reusable category inputs.
- `NavigatorAgent`: discovers ordered product URLs for selected categories.
- `PageClassifierAgent`: identifies category and product pages.
- `ExtractorAgent`: converts product detail pages into normalized product records.
- `ValidatorDeduplicatorAgent`: checks required fields and removes duplicates.
- `StorageAgent`: writes JSON, CSV, SQLite, category exports, and checkpoints.
- `CrawlReporter`: summarizes output quality and crawl status.
- `ScrapeRunner`: orchestrates the crawl, retries, checkpoint reuse, logging, and final output writes.

This keeps the POC easy to review while still showing the production shape: discovery, extraction, validation, persistence, recovery, and reporting are separate concerns.

## Why This Approach

This project uses deterministic, task-specialized workflow agents rather than LLM-first extraction. Safco product pages expose the required fields through public static HTML, JSON-LD, breadcrumbs, visible manufacturer links, and Magento grouped-product data, so direct parsing is cheaper, repeatable, and easier to validate.

Algolia discovery is the primary listing source because it more closely matches the rendered product-family order for the current storefront. Static HTML pagination remains available as an auditable fallback when Algolia is unavailable or changes.

An LLM or browser fallback would be useful in production for selector drift, unknown layouts, or fields that deterministic extraction cannot recover. It is intentionally left out of the default POC path to avoid extra credentials, cost, nondeterminism, and reviewer setup friction.

## Extraction Strategy

Product detail pages expose enough public data in static HTML and JSON-LD, so the POC does not require browser automation or LLM credentials.

The extractor reads:

- JSON-LD product data for name, URL, SKU, price, currency, image, and description.
- Breadcrumb JSON-LD for category hierarchy.
- Visible manufacturer links before JSON-LD brand, because Safco JSON-LD can use the seller as the brand.
- Description bullets and high-confidence packaging phrases for specifications and unit/pack size.
- Static Magento `window.masterData` where available for grouped-product variants and variant-level availability.

**LLM fallback is intentionally not implemented. A production version could add a gated LLM repair path for schema drift or missing fields, but deterministic extraction is cheaper, easier to validate, and easier for reviewers to run.**

## Discovery Strategy

The crawler has two discovery steps:

1. Catalog category discovery: `--discover-categories` fetches `https://www.safcodental.com/catalog`, extracts top-level Safco `/catalog/<slug>` links, deduplicates them in page order, and writes a lightweight `Name|URL` list to `data/categories.txt`. Nested subcategory links are intentionally left out of this file.
2. Product URL discovery: a live crawl uses the default assignment categories, explicit `--category-url` values, or a `--category-file` such as `data/categories.txt`. For each selected category, `NavigatorAgent` discovers product URLs and the existing product extraction workflow continues unchanged.

Category pages contain large Magento/Hyva HTML and embedded Algolia configuration. The default `auto` mode uses Algolia first because it matches the rendered grouped product-family listing more closely than raw static links.

If Algolia fails or is disabled, the navigator falls back to static category HTML and paginated `?page=` URLs. This fallback is less complete for the current storefront, but it keeps the scraper useful when the search integration changes.

The default crawl still targets only the two assignment categories. The catalog discovery command proves the front of the chain from target site category discovery to the existing category-file crawl input without turning the POC into an unrestricted full-site crawler.

## Product Schema

Each product record includes:

- Identity and run metadata: `product_id`, `name`, `product_url`, `scraped_at`, `crawl_run_id`.
- Commercial fields: `sku`, `brand`, `price`, `currency`, `availability`, `unit_or_pack_size`.
- Catalog fields: `category_hierarchy`, `source_category`, `source_category_url`, `source_position`.
- Content fields: `description`, `specifications`, `image_urls`, `variants`, `alternative_products`.
- Traceability: `extraction_method`.

Repeated fields are arrays in JSON. In CSV, simple repeated values are joined with ` | `, while `variants` is stored as compact JSON so child item fields remain machine-readable.

`alternative_products` is included as a schema field and populated when statically visible. Dynamic recommendation carousels are out of scope for this POC and documented as a production extension.

Parent product `availability` is derived from variant availability when variants are present. The extractor intentionally does not use the parent JSON-LD offer availability for this field because grouped products can have mixed child-item stock states. The current aggregation priority is `InStock`, `Backorder`, `Special order`, `Direct from manufacturer`, then `Non-purchasable`; products without variant availability are marked `OutOfStock`.

## Reliability

The live runner is designed not to lose the last good sample output:

- HTTP GET and JSON POST requests retry with exponential backoff.
- Failed category or product pages are logged and skipped where possible.
- Product checkpoints are written after successful extraction.
- URL status tracks pending, fetched, extracted, skipped, failed, retry count, discovery source, and timing.
- JSON and CSV outputs are written through temporary files and published atomically.
- If a later crawl partially fails and previous outputs already exist, final output replacement is skipped while checkpoints still record what happened.

## Data Quality Monitoring

The validation command and `crawl_report.json` track:

- Total product records.
- Product count per source category.
- Missing required fields.
- Duplicate product IDs and URLs.
- Failed, skipped, retried, and extracted URL statuses.
- Discovery source and fallback usage.
- Extraction method distribution.
- LLM fallback usage count, which is expected to stay `0` in this POC.
- Variant availability coverage through extracted variant records when visible.

## Limitations

- The default target scope is the two assignment categories, not the whole Safco catalog.
- The scraper uses only unauthenticated public data.
- `--discover-categories` creates a lightweight category URL list; it does not automatically crawl every discovered category.
- Prices, variant availability, variants, and pack sizes are extracted only when visible in static data.
- Alternative products are best-effort; dynamic recommendation carousels are left as a production extension.
- SQLite stores the latest product state, not historical price or availability timelines.

## Production Path

To turn this POC into a production crawler:

- Move outputs and checkpoints from local files to durable storage.
- Promote the lightweight category list into a category registry with source URL, display name, first-seen timestamp, last-crawled timestamp, status, product-count delta, and failure reason.
- Run category discovery and product extraction as scheduled or queued jobs, with category-level selection and request budgets rather than ad hoc full-site crawls.
- Add monitoring for product counts, missing fields, failed URLs, fallback usage, and schema drift.
- Add browser or LLM fallback only for fields that deterministic extraction cannot recover.
- Review robots/terms, enforce request budgets, and coordinate larger crawls through scheduled jobs.
- Add history tables for price and availability if change tracking becomes required.

## Configuration

Defaults live in `src/config.py`. Runtime overrides are available through CLI flags such as `--limit`, `--request-delay`, `--request-timeout`, `--output-dir`, `--category-url`, `--category-file`, `--discover-categories`, and `--discovery-mode`.

No secrets are required for the current public-data workflow.

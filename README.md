# Safco Catalog Extraction POC

Runnable prototype for an agent-based product scraping and structured catalog extraction system targeting Safco Dental Supply.

## Scope

Target categories:

- Sutures & surgical products: https://www.safcodental.com/catalog/sutures-surgical-products
- Dental Exam Gloves: https://www.safcodental.com/catalog/gloves

The prototype uses configurable scrape limits so development and sample runs stay polite and repeatable.

## Architecture Overview

The current strategy is to use `requests + BeautifulSoup` first. Phase 2 site exploration found that the required category and product pages return large static HTML responses with embedded JSON-LD product records, so browser automation is not the default path. A narrow browser-rendered fallback can be added later only if static extraction cannot recover specific fields.

Planned responsibilities:

- `NavigatorAgent`: discovers category, listing, pagination, and product URLs.
- `PageClassifierAgent`: classifies category, listing, product, detail, and unknown pages.
- `ExtractorAgent`: extracts product fields.
- `ValidatorDeduplicatorAgent`: validates records and removes duplicates.
- `StorageAgent`: writes normalized output.
- `ScrapeRunner`: coordinates retries, checkpointing, logging, and orchestration.

Phase 3 implements these boundaries with a minimal static HTML and JSON-LD path. Full product field extraction and richer output schema are completed in later phases.

## Setup

```powershell
& "C:\Users\Chris Yao\AppData\Local\Programs\Python\Python311\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If `python` already points to a working Python 3.11+ interpreter on another machine, `python -m venv .venv` is also fine.

## Run

```powershell
.\.venv\Scripts\python.exe -m src.main
```

The default command performs a no-network dry-run architecture check. To fetch product detail pages and write JSON output:

```powershell
.\.venv\Scripts\python.exe -m src.main --live
```

## Output Schema

`data/output/products.json` contains an array of product records:

- `name`: required product display name.
- `product_url`: required Safco product detail URL.
- `product_id`: stable generated identifier derived from the normalized product URL.
- `sku`: product family SKU or item number when publicly visible.
- `brand`: brand or manufacturer when publicly visible.
- `category_hierarchy`: ordered category path from product breadcrumbs, excluding the product name.
- `price`: public offer price when present in JSON-LD.
- `currency`: offer currency when present.
- `unit_or_pack_size`: best-effort pack or unit text parsed from public description/specification text.
- `availability`: public stock indicator when present in JSON-LD.
- `description`: public product description text.
- `specifications`: visible description bullets or attribute-like text.
- `image_urls`: public product image URLs.
- `alternative_products`: related product URLs when present in static HTML recommendation containers.
- `source_category`: target category used for discovery.
- `source_position`: product position in the target category's discovered listing order.

Nullable scalar fields are written as `null` when unavailable. Repeated fields are written as arrays and may be empty. CSV output is also written to `data/output/products.csv`; repeated fields are flattened with ` | ` and the file is encoded as UTF-8 with BOM for spreadsheet compatibility.

## Limitations

- Default runs are intentionally capped per category.
- Category product URL discovery uses the public Algolia products index first because it matches the rendered category family-card order; static JSON-LD and anchor discovery remain as a fallback.
- Prices, availability, and product attributes are extracted only when publicly visible in unauthenticated HTML or structured data.
- Product variations and recommendation-driven alternative products may need extra parsing or a browser/API fallback if they are not present in static HTML.

## Failure Handling

HTTP requests retry up to `max_retries` with exponential backoff based on `request_delay_seconds`. Failed category pages are skipped with a warning event. Failed product pages are skipped and the run continues so one bad page does not invalidate the sample export.

Runs write structured JSONL events to `logs/scrape-events.jsonl`, including category start, product URL discovery, fetch failures, checkpoint reuse, extraction success, and output completion.

Checkpoint data is written to `data/checkpoints/products-checkpoint.json` after each successful product extraction. A later run reuses checkpointed product records for matching discovered product URLs, while still respecting the current category list and scrape limit.

## Idempotency

Products are deduplicated by SKU when available, otherwise by product URL. Stable `product_id` values are derived from normalized product URLs, so rerunning the same category produces stable identifiers. Checkpoint reuse avoids refetching completed product details without changing the final validation and deduplication step.

## Configuration and Secrets

Prototype execution is controlled by `src/config.py` and CLI overrides such as `--limit` and `--request-delay`. The current public-data workflow does not require secrets. If authenticated sources or paid APIs are added later, secrets should live in environment variables or a managed secret store, never in committed config or output files.

## Scaling to Production

To scale beyond the prototype:

- Remove or raise `default_scrape_limit_per_category` only after validating rate limits and operational monitoring.
- Persist checkpoints and outputs in durable object storage or a database instead of local files.
- Move Algolia/category discovery and product detail extraction into scheduled jobs with queue-based retry.
- Add per-domain request budgets, robots-policy review, alerting on failure rates, and schema drift checks.
- Keep browser automation as a targeted fallback for fields that are unavailable in static HTML/API responses.

## Deployment Path

For production, package the scraper as a scheduled worker or containerized batch job. Mount durable storage for logs, checkpoints, and outputs; pass category targets and scrape limits through environment-specific configuration; and publish output artifacts to a downstream catalog store or review bucket after validation succeeds.

## Data Quality Monitoring

Each run prints valid and duplicate counts. The validator tracks missing required fields (`name`, `product_url`) and duplicate removals by SKU or product URL. Production monitoring should track these counts over time by target category and alert on sudden changes in product count, missing required fields, price availability, or category hierarchy extraction.

## Ethical Scraping

The prototype should use conservative scrape limits, rate limiting, retries with backoff, and clear logging of failures or skipped pages.

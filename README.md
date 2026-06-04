# Safco Catalog Extraction POC

Runnable prototype for an agent-based product scraping and structured catalog extraction system targeting Safco Dental Supply.

## Scope

Target categories:

- Sutures & surgical products: https://www.safcodental.com/catalog/sutures-surgical-products
- Dental Exam Gloves: https://www.safcodental.com/catalog/gloves

The prototype uses configurable scrape limits so development and sample runs stay polite and repeatable.

## Architecture

The prototype is implemented as a small agentic workflow with explicit responsibilities rather than one monolithic scraping script. It uses `requests + BeautifulSoup` for product detail extraction because the required product pages expose public JSON-LD and static description content. Category listing discovery uses Safco's public Algolia product index first because it matches the rendered category family-card order and count; static HTML JSON-LD and anchors remain as a fallback.

Agent responsibilities:

- `NavigatorAgent`: discovers ordered category product URLs, including Algolia pagination.
- `PageClassifierAgent`: classifies category, product, and unknown pages.
- `ExtractorAgent`: extracts normalized product fields from product detail pages.
- `ValidatorDeduplicatorAgent`: validates records and removes duplicates.
- `StorageAgent`: writes JSON, CSV, SQLite, category CSV exports, and checkpoint files.
- `CrawlReporter`: validates existing outputs and writes a data-quality report.
- `ScrapeRunner`: coordinates retries, checkpointing, logging, and orchestration.

Supporting notes are in `docs/site-exploration.md`, and the phase-by-phase implementation checklist is in `docs/implementation-checklist.md`.

## Why This Approach

The target pages expose enough public static HTML and JSON-LD to support deterministic extraction, so the prototype avoids mandatory browser automation and LLM credentials. That keeps the project easier to run in a reviewer environment while still demonstrating agent boundaries, retry/recovery behavior, structured storage, and a clear production hardening path.

## Setup

Windows example:

```powershell
& "C:\Users\Chris Yao\AppData\Local\Programs\Python\Python311\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Cross-platform equivalent:

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

If `python` already points to a working Python 3.11+ interpreter on another machine, the cross-platform commands are sufficient.

## Run

```powershell
.\.venv\Scripts\python.exe -m src.main
```

The default command performs a no-network dry-run architecture check. To fetch product detail pages and write JSON output:

```powershell
.\.venv\Scripts\python.exe -m src.main --live
```

For a small repeatable sample run:

```powershell
.\.venv\Scripts\python.exe -m src.main --live --limit 3 --request-delay 0.2
```

To compare Algolia discovery against static category HTML discovery, run the same category and limit twice:

```powershell
.\.venv\Scripts\python.exe -m src.main --live --limit 3 --request-delay 0.2 --category-url "Dental Exam Gloves|https://www.safcodental.com/catalog/gloves" --discovery-mode algolia
.\.venv\Scripts\python.exe -m src.main --live --limit 3 --request-delay 0.2 --category-url "Dental Exam Gloves|https://www.safcodental.com/catalog/gloves" --discovery-mode static-http
```

To crawl custom categories instead of the two defaults:

```powershell
.\.venv\Scripts\python.exe -m src.main --live --category-url "Dental Exam Gloves|https://www.safcodental.com/catalog/gloves"
```

Multiple categories can also be read from a UTF-8 text file:

```powershell
.\.venv\Scripts\python.exe -m src.main --live --category-file categories.txt
```

Each non-empty file line may be either a URL or `Category Name|https://...`. Lines starting with `#` are ignored.

To validate the current output files and generate a crawl report:

```powershell
.\.venv\Scripts\python.exe -m src.main --validate
```

To force a from-scratch live crawl without reusing checkpoints:

```powershell
.\.venv\Scripts\python.exe -m src.main --live --fresh
```

To run the focused local test suite:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Runtime options:

- `--live`: fetch category and product pages; without this flag the command is a no-network dry run.
- `--limit`: maximum product detail pages to fetch per target category.
- `--request-delay`: delay in seconds between successful HTTP requests.
- `--request-timeout`: timeout in seconds for each HTTP request attempt.
- `--output-dir`: directory for output files; checkpoint files are written to a sibling `checkpoints` directory.
- `--fallback-max-pages`: maximum category pages to scan with HTTP fallback pagination when Algolia discovery is unavailable.
- `--discovery-mode`: product URL discovery strategy; `auto` uses Algolia first and static HTTP fallback only when needed, while `algolia` and `static-http` force one strategy for comparison.
- `--category-url`: custom category URL; repeat to crawl multiple categories. Optional format: `Category Name|https://...`.
- `--category-file`: optional UTF-8 text file of category URLs, one per line.
- `--validate`: inspect existing output files, print data quality counts, and write `crawl_report.json`.
- `--fresh`: before a live crawl, delete the known output and checkpoint artifacts for the selected `--output-dir` so product detail pages are fetched again instead of reused from checkpoint.

## Sample Output

The committed sample output is under `data/output/`:

- `products.json`: structured JSON sample.
- `products.csv`: spreadsheet-friendly CSV sample.
- `catalog.sqlite`: lightweight SQLite catalog output for query/upsert demonstration.
- `by-category/*.csv`: optional category-specific review exports generated from the same canonical product records.

The included sample was generated from the two required target categories with a high scrape limit that covers the discovered grouped product-family URLs for those categories. The current sample contains 157 product records: 56 from Sutures & surgical products and 101 from Dental Exam Gloves.

## Output Schema

`data/output/products.json` contains an array of product records:

- `name`: required product display name.
- `product_url`: required Safco product detail URL.
- `product_id`: stable generated identifier derived from the normalized product URL.
- `scraped_at`: UTC timestamp for the run that accepted the record into output.
- `crawl_run_id`: unique identifier shared by records produced or reused during the same run.
- `sku`: product family SKU or item number when publicly visible.
- `brand`: brand or manufacturer when publicly visible.
- `category_hierarchy`: ordered category path from product breadcrumbs, excluding the product name.
- `price`: public offer price when present in JSON-LD.
- `currency`: offer currency when present.
- `unit_or_pack_size`: high-confidence packaging quantity parsed from public description/specification text, such as `300 gloves per box` or `Each box contains 100 gloves`.
- `availability`: normalized public stock indicator when present in JSON-LD, such as `InStock`.
- `description`: public product description text.
- `specifications`: visible description bullets or attribute-like text.
- `image_urls`: public product image URLs.
- `alternative_products`: related product URLs when present in static HTML recommendation containers. Runtime recommendation carousels are intentionally left for the production roadmap.
- `variants`: best-effort product variation or grouped-item data when statically available, including Magento grouped rows exposed through `window.masterData`.
- `source_category`: target category used for discovery.
- `source_category_url`: category URL used for discovery.
- `source_position`: product position in the target category's discovered listing order.
- `extraction_method`: extraction path used for the product record, such as deterministic JSON-LD or checkpoint reuse.

Nullable scalar fields are written as `null` when unavailable. Repeated fields are written as arrays and may be empty. CSV output is also written to `data/output/products.csv`; simple repeated text fields are flattened with ` | `, while `variants` is written as a compact JSON array so child item fields remain machine-readable. The file is encoded as UTF-8 with BOM for spreadsheet compatibility.

`products.json` and `products.csv` intentionally keep stable file names so reviewers and downstream jobs have predictable paths. If historical snapshots are needed, production can additionally write timestamped or run-scoped copies such as `data/output/runs/<crawl_run_id>/products.csv` while keeping the stable latest files as the primary export contract.

## SQLite Output

Each successful full run also writes `data/output/catalog.sqlite`. The database contains a simple `products` table aligned with the normalized product schema. Repeated fields such as category hierarchy, specifications, images, alternatives, and variants are stored as JSON text to keep the prototype lightweight.

Rows are upserted by stable `product_id`, with `product_url` also constrained unique. SQLite is included to demonstrate queryable, idempotent storage; CSV and JSON remain the primary reviewer-friendly outputs.

SQLite writes rely on SQLite transactions and upserts rather than whole-file atomic replacement. That is enough for the POC; production hardening should revisit backups, WAL mode, and storage-level recovery.

The current SQLite table stores the latest known product state rather than a historical price timeline. That is reasonable for the POC because the assignment asks for queryable/exportable structured output. A production catalog should add a separate price or availability history table keyed by `product_id`, observed value, currency, crawl run ID, and observed timestamp if price-change tracking becomes a business requirement.

## Discovery Trade-Offs

Category listing discovery uses Safco's public Algolia product index as the primary path and static category HTML as the fallback path.

Algolia advantages:

- Returns the grouped product-family cards that match the rendered category experience.
- Provides clearer pagination and product counts for categories with many products.
- Avoids parsing large Magento/Alpine template-heavy category HTML for every listing page.

Algolia trade-offs:

- Depends on page-exposed search configuration and index shape that Safco may change.
- Requires clear logging so a drift or failed search request is visible rather than silently reducing coverage.
- Should be treated as a public-site-derived integration, not as a private or authenticated API contract.

Static HTTP fallback advantages:

- Simple, auditable, and easy to explain from the returned HTML.
- Useful when Algolia configuration, credentials, index names, or filters drift.
- Keeps the scraper functional for at least partial recovery without browser automation.

Static HTTP fallback trade-offs:

- The category HTML is large and includes template fragments that can look like products.
- Static JSON-LD and anchors can return fewer products than the rendered category grid.
- Ordering may not match the storefront's visible family-card order.

Short live verification on June 4, 2026 used the Dental Exam Gloves category with `--limit 3`, `--request-delay 0.1`, and clean output directories for each mode. Algolia discovery found the first three product URLs in 1.562 seconds: Aquasoft, BeeSure SuperSlim Nitrile, and Microflex Ultraform. Static HTTP discovery found a different first three URLs in 3.875 seconds: Compac Nitrile, Crave, and Alasta Pro. Detail-page extraction time was similar once URLs were selected, with Algolia-sourced details averaging 2.531 seconds and static-HTTP-sourced details averaging 2.323 seconds for this small sample.

That result supports the current default: use Algolia first because it is faster for category discovery and better matches the rendered product-family listing order; keep static HTTP as a fallback because it is transparent, independent of the search index, and can still recover useful product URLs if Algolia configuration or filters drift. A production version should continue logging discovery elapsed time, discovery method, discovered URL count, and fallback usage per category so speed and coverage changes can be monitored over time.

## LLM Fallback Design

LLM fallback is intentionally not implemented in this prototype because the required fields are available through deterministic public HTML and JSON-LD for the target categories. The assignment allows selective LLM use where it adds practical value; here, deterministic extraction is cheaper, faster, easier to validate, and easier for reviewers to run without credentials.

A production LLM fallback should be gated and disabled by default. It would trigger only when deterministic extraction fails or detects schema drift, such as missing required fields, unknown page classification, irregular layout, or a selector repair candidate. Any LLM output must pass the same product schema validation and should fill only missing fields rather than overwriting reliable deterministic values. Logs and reports should track fallback skipped, attempted, succeeded, failed, latency, cost, and resulting `extraction_method`.

## Crawl Report

The validation command writes `data/output/crawl_report.json`. The report includes total product count, count per category, missing required field counts, duplicate count, failed URLs from `url-status.json`, extraction method distribution, discovery source distribution, timing summary, LLM fallback usage count, HTTP fallback-discovered URL count, generation timestamp, and crawl run IDs present in the output. Live runs also generate this report at the end and print the same summary plus elapsed runtime.

## Limitations

- Default runs are intentionally capped per category.
- Category product URL discovery uses the public Algolia products index first because it matches the rendered category family-card order; paginated category HTML discovery with `?page=` remains as a fallback.
- Prices, availability, and product attributes are extracted only when publicly visible in unauthenticated HTML or structured data.
- Product variations are extracted on a best-effort basis when variant data is statically available, including grouped item rows in Magento `window.masterData`. Recommendation-driven alternative products are left as a production extension because they require replaying runtime recommendation services and deciding which recommendation unit types count as alternatives.
- `unit_or_pack_size` intentionally uses conservative high-confidence packaging rules only. Ambiguous expressions such as individual sterile packaging, ordering instructions, or dosage-like unit text are left in `description`/`specifications`; a future gated LLM or browser/API fallback could classify those cases if broader coverage becomes important.

## Failure Handling

HTTP requests retry up to `max_retries` with exponential backoff based on `request_delay_seconds`. Each request attempt uses the configurable `request_timeout_seconds` value, exposed through `--request-timeout`; timed-out requests enter the same retry and failed-URL path as other HTTP failures. Failed category pages are skipped with a warning event. Failed product pages are skipped and the run continues so one bad page does not invalidate the sample export.

Runs write structured JSONL events to `logs/scrape-events.jsonl`, including category start, product URL discovery, fetch failures, checkpoint reuse, extraction success, and output completion.

Checkpoint data is written to `data/checkpoints/products-checkpoint.json` after each successful product extraction. URL-level crawl status is written to `data/checkpoints/url-status.json`, including status, source category, discovery source, retry count, failure reason, and update timestamp.

A later run reuses checkpointed product records for matching discovered product URLs, while still respecting the current category list and scrape limit. URL status tracking makes failed, skipped, fetched, and extracted URLs visible for review and later resumability work.

URL status is product URL scoped. Category page failures remain available in `logs/scrape-events.jsonl` rather than `url-status.json`.

## Idempotency

Products are deduplicated by SKU when available, otherwise by product URL. Stable `product_id` values are derived from normalized product URLs, so rerunning the same category produces stable identifiers. Checkpoint reuse avoids refetching completed product details without changing the final validation and deduplication step.

SQLite output uses the same stable `product_id` for upserts, so repeated successful runs update existing product rows instead of appending duplicates.

URL status checkpoints are keyed by product URL and rewritten atomically. Reruns update each URL status instead of appending duplicate checkpoint entries.

## Configuration and Secrets

Prototype execution is controlled by `src/config.py` and CLI overrides such as `--limit` and `--request-delay`. The current public-data workflow does not require secrets. If authenticated sources or paid APIs are added later, secrets should live in environment variables or a managed secret store, never in committed config or output files.

## Scaling to Production

To scale beyond the prototype:

- Remove or raise `default_scrape_limit_per_category` only after validating rate limits and operational monitoring.
- Persist checkpoints and outputs in durable object storage or a database instead of local files.
- Move Algolia/category discovery and product detail extraction into scheduled jobs with queue-based retry.
- Add a recommendation-ingestion job for alternative products only after the business contract is explicit. It should capture recommendation unit type, label, source service, rank, product URL or ID, price snapshot, and observed timestamp as structured recommendation edges rather than overloading the core product record.
- Add a category discovery job that crawls `/catalog/` navigation, builds a category registry, and schedules each category independently with last-crawled timestamps, status, product-count deltas, and failure reasons.
- Add per-domain request budgets, robots-policy review, alerting on failure rates, and schema drift checks.
- Keep browser automation as a targeted fallback for fields that are unavailable in static HTML/API responses.

## Deployment Path

For production, package the scraper as a scheduled worker or containerized batch job. Mount durable storage for logs, checkpoints, and outputs; pass category targets and scrape limits through environment-specific configuration; and publish output artifacts to a downstream catalog store or review bucket after validation succeeds.

## Data Quality Monitoring

Each run prints valid and duplicate counts. The validator tracks missing required fields (`name`, `product_url`) and duplicate removals by SKU or product URL. Production monitoring should track these counts over time by target category and alert on sudden changes in product count, missing required fields, price availability, category hierarchy extraction, discovery method, discovery elapsed time, and fallback usage.

## Ethical Scraping

The prototype defaults to capped sample runs and configurable request delays. It avoids browser automation unless a field cannot be recovered from public static/API responses. A production rollout should review Safco's current robots and terms, enforce per-domain request budgets, and coordinate larger crawls through scheduled jobs rather than ad hoc unrestricted runs.

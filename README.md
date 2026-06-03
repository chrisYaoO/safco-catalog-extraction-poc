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

To be documented when product extraction is implemented.

## Limitations

- Default runs are intentionally capped per category.
- Prices, availability, and product attributes are extracted only when publicly visible in unauthenticated HTML.
- Product variations may need extra parsing or a browser/API fallback after the static extractor is implemented.

## Failure Handling

To be documented when reliability controls are implemented.

## Scaling to Production

To be documented as the prototype architecture is implemented.

## Data Quality Monitoring

To be documented with the validation command and output summary.

## Ethical Scraping

The prototype should use conservative scrape limits, rate limiting, retries with backoff, and clear logging of failures or skipped pages.

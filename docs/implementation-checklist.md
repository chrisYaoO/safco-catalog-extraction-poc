# Implementation Checklist

This checklist is the execution guide for the Safco Catalog Extraction POC improvement pass. It is based on the assignment PDF, the current README, `CONTEXT.md`, `docs/site-exploration.md`, and the existing source code.

## Execution Rules

- Do not start implementation until Phase 0 is confirmed.
- After each implementation phase, stop and report:
  - what changed
  - files changed
  - commands run
  - test or verification results
  - risks or remaining issues
- Wait for confirmation before moving to the next phase.
- Keep the project a practical working POC. Avoid heavy infrastructure unless it clearly improves reliability, reviewability, or assignment fit.
- Preserve the two assignment target categories as defaults.
- Keep CSV and JSON as the reviewer-friendly canonical outputs unless explicitly changed.

## Current Repo Baseline

- The project is already a runnable Python agentic workflow with navigator, classifier, extractor, validator/deduplicator, storage, HTTP client, runner, structured logging, checkpointing, README, and sample JSON/CSV output.
- Algolia category discovery is routed through the shared `HttpClient` retry/logging path.
- Static category fallback pages through `?page=` when Algolia discovery is unavailable.
- Output writing uses temporary files and atomic replacement for `products.json`, `products.csv`, and checkpoint files.
- Product schema includes `scraped_at`, `crawl_run_id`, `source_category_url`, `extraction_method`, and best-effort `variants`.
- SQLite output, URL-level checkpoint status, validator/report command, and focused tests are implemented.
- Gated LLM fallback is intentionally not implemented for the POC; document the design and keep deterministic extraction as the default.
- Current sample output must still be regenerated before final submission so it includes the Phase 3 metadata fields, URL status report evidence, and `catalog.sqlite`.

## Phase 0: Inspect and Plan

Status: Complete

Checklist:

- [x] Read the assignment PDF.
- [x] Read the existing README.
- [x] Read `CONTEXT.md`.
- [x] Read existing docs, including `docs/site-exploration.md` and this checklist.
- [x] Inspect the current source layout and agent responsibilities.
- [x] Identify concrete gaps between the assignment, README claims, pasted plan, and implementation.
- [x] Get user confirmation before starting Phase 1 implementation.

Notes:

- The assignment PDF says the sutures target URL as `https://www.safcodental.com/catalog/sutures-surgicalproducts`; the current project uses `https://www.safcodental.com/catalog/sutures-surgical-products`. Phase 2 should verify the live canonical URL and preserve whichever URL actually resolves correctly.
- No implementation code was changed in Phase 0.

## Phase 1: Fix Reliability and Prevent Data Loss

Status: Complete

Goal: A failed fetch or partial run must not destroy the last valid outputs.

Checklist:

- [x] Add atomic file writes for JSON, CSV, checkpoint, and future report files: write to a temporary file in the destination directory, then replace on success.
- [x] Ensure an exception during a run cannot truncate existing `products.json` or `products.csv`.
- [x] Route Algolia requests through the shared retry/logging behavior, either by extending `HttpClient` with JSON POST support or by introducing a small HTTP request method that preserves the existing retry contract.
- [x] Log Algolia fetch failures with category, page number, attempt, and reason.
- [x] Keep category and product fetch failures non-fatal where practical so one failed URL does not crash the entire pipeline.
- [x] Add focused verification for safe writes and fetch failure behavior.
- [x] Run a small dry run and a small live run if network access is available.

## Phase 2: Improve Crawling Strategy and HTTP Fallback

Status: Complete

Goal: Keep Algolia as the fast path, but make fallback crawling meaningful when Algolia is unavailable or drifts.

Checklist:

- [x] Preserve Algolia discovery as the primary category discovery path when it succeeds.
- [x] Verify the canonical sutures category URL from the assignment PDF versus the current README/config URL.
- [x] Implement HTTP fallback pagination using `?page=` category listing pages.
- [x] Collect product URLs across fallback pages, deduplicate them, and preserve discovered order.
- [x] Define a practical stop condition for pagination, such as no new product URLs, repeated page content, 404/empty page, or a configurable max page count.
- [x] Preserve the two assignment target categories as defaults.
- [x] Add CLI support for custom category URLs.
- [x] Add optional CLI support for reading multiple category URLs from a category file.
- [x] Keep CLI/category parsing simple and documented.
- [x] Verify fallback behavior with a focused test or fake-page fixture if live fallback is hard to force.

Notes:

- Live URL verification showed `https://www.safcodental.com/catalog/sutures-surgicalproducts` returns 404 and `https://www.safcodental.com/catalog/sutures-surgical-products` returns 200, so the current config URL remains the correct default.
- Algolia versus static HTTP short verification on June 4, 2026 used Dental Exam Gloves with `--limit 3`, `--request-delay 0.1`, and isolated output directories. Algolia discovery found the first three URLs in 1.562 seconds and matched the rendered-family path; static HTTP discovery found a different first three URLs in 3.875 seconds. This supports Algolia as the primary path and static HTTP as an auditable fallback.

## Phase 3: Improve Schema, Metadata, and Product Variations

Status: Complete

Goal: Make output records more auditable without making category-specific files the primary data model.

Checklist:

- [x] Extend `ProductRecord` with `scraped_at`, `crawl_run_id`, `source_category_url`, `extraction_method`, and `variants`.
- [x] Ensure every run has one stable `crawl_run_id` propagated through extraction, storage, logging, and reports.
- [x] Populate `scraped_at` at extraction or accepted-record time using UTC ISO-8601.
- [x] Populate `source_category_url` from the discovery category.
- [x] Populate `extraction_method` with values such as deterministic JSON-LD, deterministic HTML, Algolia discovery, HTTP fallback, or LLM fallback as appropriate.
- [x] Add best-effort variation/item extraction from visible static data or embedded scripts without heavy browser automation.
- [x] Keep one canonical `products.csv`.
- [x] Keep one canonical `products.json`.
- [x] Add optional category-specific CSV exports for reviewer convenience only.
- [x] Update README schema documentation.

Notes:

- Category-specific CSV files are secondary review exports under `data/output/by-category/`; canonical outputs remain `products.json` and `products.csv`.
- Variant extraction is best-effort from additional structured Product data or static grouped-item attributes. Client-only grouped item state remains a later browser/API fallback candidate.

## Phase 4: Add SQLite Storage

Status: Complete

Goal: Demonstrate production-minded structured persistence while keeping CSV/JSON reviewer-friendly.

Checklist:

- [x] Add lightweight SQLite output, for example `data/output/catalog.sqlite`.
- [x] Create a simple `products` table aligned with the normalized product schema.
- [x] Store repeated fields as JSON text unless a normalized child table is clearly worth the complexity.
- [x] Add an upsert keyed by a stable unique constraint, likely `product_id` or normalized `product_url`.
- [x] Keep JSON and CSV writes unchanged as primary visible outputs.
- [x] Add a focused storage verification for insert/update/idempotency.
- [x] Document SQLite purpose and limitations in README.

Notes:

- SQLite writes to `data/output/catalog.sqlite` and uses `product_id` as the upsert key, with `product_url` also unique.
- JSON and CSV remain the primary reviewer-friendly outputs.
- SQLite uses SQLite transactions and upserts rather than whole-file atomic replacement. That is sufficient for this POC, but production hardening should revisit durability settings such as backups, WAL mode, and storage-level recovery.

## Phase 5: Document Gated LLM Fallback

Status: Documentation only

Goal: Explain why LLM fallback is not required for the current POC, and define how it would be added safely if deterministic extraction starts failing.

Checklist:

- [x] Confirm the assignment treats LLM use as selective, not mandatory.
- [x] Keep real LLM integration out of the POC because target fields are available through deterministic public HTML and JSON-LD.
- [x] Document future fallback trigger conditions: missing required fields, irregular page classification, selector drift, or unknown layout.
- [x] Document that fallback must be disabled by default, credential-gated, and provider-replaceable.
- [x] Document that fallback output must pass the same schema validation before storage.
- [x] Document that reliable deterministic fields should be preserved and LLM output should fill gaps only.
- [x] Document fallback logging and reporting expectations: skipped, attempted, succeeded, failed, latency, cost, and `extraction_method`.

Notes:

- The current README now carries the LLM fallback design. No LLM code or credentials are needed for the final POC unless a later live verification shows deterministic extraction cannot recover required fields.

## Phase 6: Improve Checkpointing, Deduplication, and Resumability

Status: Complete

Goal: Make reruns resumable and idempotent at the URL level, not just at the product-record level.

Checklist:

- [x] Add or update a URL status checkpoint file such as `data/checkpoints/url-status.json`.
- [x] Track URL status: pending, fetched, extracted, failed, skipped, and fallback_used.
- [x] Track failure reason and retry count where practical.
- [x] Load URL status at run start and avoid unnecessary refetching of completed records.
- [x] Keep deduplication by SKU or product URL, but verify it still works with the extended schema.
- [x] Ensure JSON, CSV, and SQLite outputs remain idempotent across reruns.
- [x] Ensure checkpoint writes are atomic.
- [x] Add focused checkpoint load/save verification.

Notes:

- `url-status.json` is stored under `data/checkpoints/` and written atomically.
- URL status uses a main `status` field plus `fallback_used` to preserve fallback discovery even when the final status becomes `extracted`.
- Product record checkpoint reuse remains the mechanism that avoids unnecessary refetching of already extracted URLs.
- URL status is currently product URL scoped. Category page fetch or classification failures are still captured in structured logs, not in `url-status.json`.

## Phase 7: Add Validation Command and Crawl Report

Status: Complete

Goal: Give reviewers a fast way to inspect output health.

Checklist:

- [x] Add a validation command or script.
- [x] Print total product count.
- [x] Print product count per category.
- [x] Print missing field counts.
- [x] Print duplicate count.
- [x] Include failed URLs from URL status when available.
- [x] Include extraction method distribution.
- [x] Include LLM fallback usage count.
- [x] Write `data/output/crawl_report.json`.
- [x] Include timestamp and/or crawl run ID in the report.
- [x] Add focused tests if feasible.

Notes:

- Validation is available through `python -m src.main --validate`.
- `crawl_report.json` is generated from existing output files and URL status checkpoints; it does not perform a crawl.

## Phase 8: Focused Tests and Clean Environment Verification

Status: Complete

Goal: Add just enough tests and setup verification to support the production-minded claims.

Checklist:

- [x] Add minimal pytest dependency only if tests are added.
- [x] Test validator and deduplicator behavior.
- [x] Test JSON, CSV, and SQLite storage behavior.
- [x] Test checkpoint load/save behavior.
- [x] Test HTTP fallback pagination with fake pages or fixtures.
- [x] Verify setup commands from README.
- [x] Verify the project can regenerate sample output.
- [x] Keep tests focused on contracts rather than brittle live website content.

Notes:

- Added focused pytest coverage for validator/deduplication, storage outputs, checkpoint/status persistence, HTTP fallback pagination, runner URL statuses, and crawl reporting.
- Existing committed sample output predates Phase 3 metadata, so `--validate` reports `extraction_method: unknown` for that old sample until final sample regeneration.
- Windows local tests pass; macOS verification is optional. The README should keep cross-platform setup commands so reviewers can run the project outside Windows.

## Phase 9: Final Cleanup and Documentation

Status: Complete

Goal: Make the final submission easy to run, review, and evaluate.

Known blockers before final submission:

- Regenerate the sample outputs with the current schema; the current `products.json`/`products.csv` sample predates Phase 3 metadata and causes `--validate` to report `extraction_method: unknown`.
- Produce and verify `data/output/catalog.sqlite`; the code path exists, but the current output directory does not yet contain the SQLite artifact claimed by README.
- Generate `data/checkpoints/url-status.json` and a fresh `crawl_report.json` from the regenerated run so the report reflects current metadata and URL status evidence.

Checklist:

- [x] Remove unused code and duplicated logic introduced during the improvement pass.
- [x] Keep naming aligned with `CONTEXT.md` terms such as Target Category, Product Record, Agentic Workflow, and Production-Minded Prototype.
- [x] Update README architecture overview.
- [x] Update agent responsibilities.
- [x] Update setup and execution instructions.
- [x] Update sample output schema.
- [x] Update current limitations.
- [x] Update failure handling.
- [x] Update data quality monitoring.
- [x] Add Algolia vs HTTP fallback trade-off section.
- [x] Add LLM fallback design section.
- [x] Add SQLite storage explanation.
- [x] Document stable latest output filenames and optional run-scoped/timestamped historical snapshots.
- [x] Add prototype-to-production roadmap.
- [x] Put full `/catalog/` category discovery in the production roadmap, not in the final POC implementation.
- [x] Ensure README explains that macOS testing is optional but the setup commands are cross-platform.
- [x] Add only targeted comments for non-obvious decisions, such as Algolia filters, fallback pagination stop conditions, and SQLite JSON storage.
- [x] Add final production roadmap review and further notes.
- [x] Regenerate the formal sample output for both default target categories with a practical scrape limit.
- [x] Confirm regenerated output includes `products.json`, `products.csv`, `catalog.sqlite`, optional `by-category/*.csv`, `data/checkpoints/url-status.json`, and `crawl_report.json`.
- [x] Run `--validate` after formal sample regeneration and confirm `crawl_report.json` reflects regenerated metadata rather than `extraction_method: unknown`.
- [x] Run final verification commands.
- [x] Report final changed files, commands, verification results, risks, and remaining issues.

Notes:

- Full-site category discovery is a production extension, not a Phase 9 implementation requirement. The final submission should show how it would be done through a category registry and scheduled per-category jobs.
- Do not rename the canonical `products.csv` with a timestamp. Keep stable latest-file paths and document optional historical copies under a run-scoped output directory.
- Final sample regeneration on June 4, 2026 produced 157 product records: 56 from Sutures & surgical products and 101 from Dental Exam Gloves.
- `crawl_report.json` now reports 0 missing required fields, 0 duplicates, 0 failed URLs, 157 extracted URL statuses, and `deterministic_json_ld` for all product records.
- A transient Windows `PermissionError` during `url-status.json` replacement was fixed with a short atomic-replace retry and covered by a focused storage test.

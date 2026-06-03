# Implementation Checklist

This checklist is the execution guide for the Safco Catalog Extraction POC. Before starting code for any phase, expand that phase into a concrete task checklist based on the assignment PDF, `CONTEXT.md`, and the phase-specific requirements below.

## Execution Rules

- Do not start a coding phase until its phase checklist is written.
- Keep each checklist item implementable, testable, or documentable.
- After each major phase, stop and report:
  - files created or changed
  - what was implemented
  - how to run or test the phase
  - blockers or assumptions
  - whether the current state is ready to commit
- Wait for confirmation before creating the phase commit.
- Do not push to GitHub without explicit confirmation.
- Prefer a working prototype slice over broad abstraction.
- Use configurable scrape limits for polite, repeatable sample runs.

## Phase 1: Project Setup and Repo Structure

Status: Complete

Phase checklist:

- [x] Initialize a local Git repository if one does not already exist.
- [x] Create the repository layout: `src/`, `src/agents/`, `src/scraper/`, `src/storage/`, `src/utils/`, `data/output/`, `logs/`, and `docs/`.
- [x] Use `requirements.txt` for dependencies because it is simple and sufficient for a 24-hour Python take-home.
- [x] Add a lightweight CLI entrypoint at `src/main.py`.
- [x] Add a config module with target category URLs, output path, log path, default scrape limit, request delay, retry count, and user agent.
- [x] Add package `__init__.py` files so modules import cleanly.
- [x] Add README skeleton sections aligned with the PDF deliverables.
- [x] Add `.gitignore` for Python caches, virtualenvs, logs, generated checkpoints, and non-sample output churn.
- [x] Verify the placeholder CLI runs from the command line.

Expected output:

- Clean Python project structure.
- Dependency file.
- README skeleton.
- Config module.
- `.gitignore`.
- Basic command-line runnable placeholder.

## Phase 2: Site Exploration and Scraping Strategy

Status: Complete

Phase checklist:

- [x] Make one polite static HTML request for each target category.
- [x] Record status code, final URL, response size, title, and obvious page markers.
- [x] Check whether product names, product links, prices, pagination, or JavaScript app markers appear in static HTML.
- [x] Look for embedded JSON, API endpoints, or scripts that may load product data.
- [x] Decide whether Phase 3 should use `requests + BeautifulSoup`, Playwright, or a hybrid approach.
- [x] Document category/listing/product/detail page classification markers.
- [x] Document assumptions, limitations, and polite scraping constraints in `docs/site-exploration.md`.
- [x] Update README limitations/approach summary with the Phase 2 decision.

Expected output:

- Site exploration notes.
- Scraping strategy decision.
- Initial selectors or network targets if available.

## Phase 3: Core Agent Architecture

Status: Complete

Phase checklist:

- [x] Define shared data models for fetched pages, navigation results, extracted product records, validation summaries, and scrape results.
- [x] Define agent interfaces and data flow: config -> runner -> navigator/classifier/extractor/validator/storage.
- [x] Ensure navigation preserves category/list display order and does not assume JSON-LD product traversal order is the current first-product order.
- [x] Implement `NavigatorAgent` with ordered product URL discovery placeholders backed by static HTML parsing.
- [x] Implement `PageClassifierAgent` using URL and structured-data markers from Phase 2.
- [x] Implement `ExtractorAgent` with a minimal JSON-LD extraction path to prove architecture wiring, leaving full field extraction to Phase 4.
- [x] Implement `ValidatorDeduplicatorAgent` with required URL/name checks and URL/SKU deduplication.
- [x] Implement `StorageAgent` with JSON output writing to prove the storage boundary.
- [x] Implement `ScrapeRunner` orchestration with category iteration, scrape limit enforcement, and summary output.
- [x] Keep LLM usage optional and out of the default path because static extraction is currently sufficient.
- [x] Update `src/main.py` to run the architecture path.
- [x] Update README architecture notes for the implemented components.
- [x] Verify the CLI runs without network by default or with a dry-run-safe path.

Expected output:

- Agent-based structure, not a monolithic script.
- Clear responsibility boundaries.
- Runnable orchestration path.

## Phase 4: Product Extraction

Status: Completed

Phase checklist:

- [x] Re-inspect category listing order and identify a source closer to the current rendered listing than raw JSON-LD `Product` traversal.
- [x] Update `NavigatorAgent` so product link order is sourced from visible/listing markup when available, with JSON-LD only as fallback.
- [x] Define extraction fields and nullable behavior.
- [x] Extract product name.
- [x] Extract brand or manufacturer.
- [x] Extract SKU, item number, or product code.
- [x] Extract category hierarchy.
- [x] Extract product URL.
- [x] Extract price if publicly visible.
- [x] Extract unit or pack size if available.
- [x] Extract availability or stock indicator if available.
- [x] Extract description.
- [x] Extract specifications or attributes.
- [x] Extract image URLs.
- [x] Extract alternative products if available.
- [x] Validate extraction on both required categories with a small live run.
- [x] Document remaining unavailable fields and ordering limitations.

Expected output:

- Product records from Sutures & surgical products.
- Product records from Dental Exam Gloves.
- Clear handling of unavailable fields.

## Phase 5: Structured Output and Schema

Status: Completed

Phase checklist:

- [x] Define normalized product schema.
- [x] Generate stable product identifiers.
- [x] Save JSON output.
- [x] Save CSV output.
- [x] Deduplicate by product URL and/or SKU.
- [x] Include sample output under `data/output/`.
- [x] Document schema in README.

Expected output:

- JSON and CSV sample output.
- Schema documentation.
- Deduplicated records from both categories.

## Phase 6: Reliability and Production-Minded Features

Status: Completed

Phase checklist:

- [x] Implement rate limiting.
- [x] Implement retries with backoff.
- [x] Implement error handling.
- [x] Implement structured logging.
- [x] Implement checkpointing or resumability.
- [x] Implement config-driven execution.
- [x] Document idempotency approach.
- [x] Document secrets management approach.
- [x] Document deployment path.
- [x] Document full-site scaling path.
- [x] Document data quality monitoring path.

Expected output:

- Working reliability controls for the prototype.
- Documented production-hardening path.

## Phase 7: README and Documentation

Status: Completed

Phase checklist:

- [x] Write architecture overview.
- [x] Explain why the approach was chosen.
- [x] Document agent responsibilities.
- [x] Add setup instructions.
- [x] Add execution instructions and example commands.
- [x] Document output schema.
- [x] Document limitations.
- [x] Document failure handling.
- [x] Document scaling to full-site crawling.
- [x] Document data quality monitoring.
- [x] Document ethical and polite scraping notes.

Expected output:

- Professional README suitable for take-home submission.
- Supporting docs where useful.

## Phase 8: Testing and Validation

Status: Not started

Phase checklist to write before coding:

- Add validation command.
- Print total product count.
- Print product count per category.
- Print missing field counts.
- Print duplicate count.
- Add focused tests if feasible.
- Verify the project runs from a clean environment.

Expected output:

- Validation script or command.
- Basic confidence that output is structured and deduplicated.

## Phase 9: GitHub Commit Workflow

Status: Not started

Phase checklist to write before coding:

- Review changed files after each major phase.
- Confirm run/test command for the phase.
- Confirm assumptions and blockers.
- Ask whether the current state is ready to commit.
- Commit only after confirmation.
- Push only after explicit confirmation.

Expected output:

- Step-by-step local commits with clear commit messages.
- No unapproved GitHub push.

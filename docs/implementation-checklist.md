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

Status: Not started

Phase checklist to write before coding:

- Inspect both Safco target category pages.
- Determine whether listing/product data is static, JavaScript-rendered, paginated, or loaded through network APIs.
- Decide whether to use `requests + BeautifulSoup`, Playwright, or a hybrid approach.
- Identify category/listing/product/detail page markers.
- Document assumptions, limitations, and polite scraping constraints.

Expected output:

- Site exploration notes.
- Scraping strategy decision.
- Initial selectors or network targets if available.

## Phase 3: Core Agent Architecture

Status: Not started

Phase checklist to write before coding:

- Define agent interfaces and data flow.
- Implement `NavigatorAgent`.
- Implement `PageClassifierAgent`.
- Implement `ExtractorAgent`.
- Implement `ValidatorDeduplicatorAgent`.
- Implement `StorageAgent`.
- Implement `ScrapeRunner` or equivalent orchestrator.
- Keep LLM usage optional and only where it adds practical value.

Expected output:

- Agent-based structure, not a monolithic script.
- Clear responsibility boundaries.
- Runnable orchestration path.

## Phase 4: Product Extraction

Status: Not started

Phase checklist to write before coding:

- Define extraction fields and nullable behavior.
- Extract product name.
- Extract brand or manufacturer.
- Extract SKU, item number, or product code.
- Extract category hierarchy.
- Extract product URL.
- Extract price if publicly visible.
- Extract unit or pack size if available.
- Extract availability or stock indicator if available.
- Extract description.
- Extract specifications or attributes.
- Extract image URLs.
- Extract alternative products if available.
- Validate extraction on both required categories.

Expected output:

- Product records from Sutures & surgical products.
- Product records from Dental Exam Gloves.
- Clear handling of unavailable fields.

## Phase 5: Structured Output and Schema

Status: Not started

Phase checklist to write before coding:

- Define normalized product schema.
- Generate stable product identifiers.
- Save JSON output.
- Save CSV output.
- Deduplicate by product URL and/or SKU.
- Include sample output under `data/output/`.
- Document schema in README.

Expected output:

- JSON and CSV sample output.
- Schema documentation.
- Deduplicated records from both categories.

## Phase 6: Reliability and Production-Minded Features

Status: Not started

Phase checklist to write before coding:

- Implement rate limiting.
- Implement retries with backoff.
- Implement error handling.
- Implement structured logging.
- Implement checkpointing or resumability.
- Implement config-driven execution.
- Document idempotency approach.
- Document secrets management approach.
- Document deployment path.
- Document full-site scaling path.
- Document data quality monitoring path.

Expected output:

- Working reliability controls for the prototype.
- Documented production-hardening path.

## Phase 7: README and Documentation

Status: Not started

Phase checklist to write before coding:

- Write architecture overview.
- Explain why the approach was chosen.
- Document agent responsibilities.
- Add setup instructions.
- Add execution instructions and example commands.
- Document output schema.
- Document limitations.
- Document failure handling.
- Document scaling to full-site crawling.
- Document data quality monitoring.
- Document ethical and polite scraping notes.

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

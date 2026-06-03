# Safco Catalog Extraction POC

This context captures the domain language for the take-home assessment: a runnable agent-based prototype that extracts Safco Dental Supply product catalog data and normalizes it for export.

## Language

**Target Category**:
A Safco catalog category selected for the prototype crawl.
_Avoid_: Whole site, arbitrary department

**Product Record**:
A normalized structured representation of one scraped Safco product.
_Avoid_: Raw page, card, item blob

**Category Hierarchy**:
The ordered category path associated with a product in the Safco catalog.
_Avoid_: Tag list, breadcrumb text only

**Agentic Workflow**:
A coordinated set of responsibility-specific components for navigation, classification, extraction, validation, storage, and recovery.
_Avoid_: Monolithic scraper, decorative AI wrapper

**Production-Minded Prototype**:
A working limited-scope system that demonstrates reliability controls and documents the path to production hardening.
_Avoid_: Slide deck, full production crawler

**Sample Output Dataset**:
Exported product records from both required target categories included with the submission.
_Avoid_: Mock data, single-category sample

**Scrape Limit**:
A configurable cap on live product scraping used to keep prototype runs polite and repeatable.
_Avoid_: Hardcoded sample size, unrestricted crawl

## Relationships

- A **Target Category** contains zero or more product listing pages and product detail pages.
- A **Product Record** belongs to one **Category Hierarchy**.
- A **Sample Output Dataset** contains **Product Records** from both required **Target Categories**.
- An **Agentic Workflow** produces and validates **Product Records**.
- A **Production-Minded Prototype** implements a limited **Agentic Workflow** and documents production gaps.
- A **Scrape Limit** constrains each **Target Category** run without changing the extraction workflow.

## Example dialogue

> **Dev:** "Should the prototype crawl all Safco categories?"
> **Domain expert:** "No. The **Target Categories** are sutures/surgical products and gloves; the **Production-Minded Prototype** should prove it can scale beyond them without trying to finish the whole site in 24 hours."

## Flagged ambiguities

- "AI agent" does not require mandatory LLM calls. Resolved: use an **Agentic Workflow** in the practical software-engineering sense, with optional LLM usage only if it adds measurable value.
- "All product data" conflicts with the 24-hour POC scope. Resolved: extract as many requested fields as publicly available and document unavailable fields or site-access limitations.
- "Crawl the categories" does not mean aggressive full completion during assessment runs. Resolved: use a configurable **Scrape Limit** for the sample run and document how to raise or remove it for production crawling.

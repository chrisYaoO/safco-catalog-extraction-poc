# Site Exploration

Phase 2 records what was observed on the two required Safco Dental Supply target categories and the resulting scraping strategy.

## Target Pages

| Category | URL | Static status | Static response size | Title |
| --- | --- | ---: | ---: | --- |
| Sutures & surgical products | `https://www.safcodental.com/catalog/sutures-surgical-products` | 200 | 989,550 bytes | `Sutures & Surgical Products | Safco Dental Supply` |
| Dental Exam Gloves | `https://www.safcodental.com/catalog/gloves` | 200 | 985,220 bytes | `Dental Exam Gloves | Safco Dental Supply` |

Both pages return large static HTML responses. They are not empty JavaScript shells.

## Static HTML Markers

Both category pages contained:

- `x-magento-init`: present once.
- `product-item`: present 10 times.
- `product-item-link`: present 4 times.
- `data-product-id`: present 2 times.
- `price-box`: present 3 times.
- `catalog/product`: present 19 times.
- `graphql`: not found.
- `rest/V1`: not found.
- `pager`: not found in the static response.

Some `product-item` and price markers are Alpine/Magento template fragments, not direct product cards. The more reliable source is embedded structured data.

## Embedded Structured Data

Both category pages contained JSON-LD structured data:

- Sutures category:
  - `Product` JSON-LD records: 15
  - `ItemList` JSON-LD records: 2
  - sample product URL: `https://www.safcodental.com/product/myco-medical-technocut-reg-disposable-scalpels`
- Gloves category:
  - `Product` JSON-LD records: 15
  - `ItemList` JSON-LD records: 2
  - sample product URL: `https://www.safcodental.com/product/compac-nitrile`

The first JSON-LD names on each category include subcategory/list metadata before product records, so extraction must filter for objects with product URLs, SKUs, offers, or `@type = Product`.

## Product Detail Pages

Sample detail pages:

| Product URL | Static status | Static response size | Title | Notes |
| --- | ---: | ---: | --- | --- |
| `https://www.safcodental.com/product/myco-medical-technocut-reg-disposable-scalpels` | 200 | 1,077,947 bytes | `Myco Medical TechnoCut Disposable Scalpels` | JSON-LD product schema present. |
| `https://www.safcodental.com/product/compac-nitrile` | 200 | 1,091,107 bytes | `Compac Nitrile Exam Gloves | By The Cuff Dispensing` | JSON-LD product schema present; page identifies product type as grouped in storefront event data. |

The Compac Nitrile detail page includes:

- JSON-LD product fields: URL, name, description, SKU, image, brand, offer price, currency, and availability.
- Magento storefront event data with product ID, name, SKU, top-level SKU, categories, product type, canonical URL, and image URL.
- Dynamic pricing/variation UI markers such as `activeProductsPriceData`, but no obvious `graphql` or `rest/V1` API marker in static HTML.

Aquasoft detail-page verification on June 4, 2026 showed JSON-LD `brand.name` can be the seller-level `Safco Dental`, while the visible product manufacturer link in the `pdp-brand-review` section identifies the actual brand as `Halyard`. Product extraction should therefore prefer visible detail-page manufacturer/brand links, then embedded `manufacturer_name`, and use JSON-LD brand only as a fallback.

The same Aquasoft page exposes grouped child items in a static `window.masterData` JSON string. Those rows include item number, Magento product ID, manufacturer part number, product name, description, manufacturer name, stock label, price, and promotional flags. This source matches the visible variant table and can be written to the parent Product Record's `variants` array without treating child items as independent category products.

Aquasoft also renders recommendation carousels such as value options and trending products, but those cards are not emitted as static product anchors in the returned HTML. The page contains empty recommendation containers and client-side recommendation templates that populate from runtime recommendation services. Because those recommendations are dynamic, order-sensitive, and may represent merchandising/personalization rather than intrinsic product attributes, recommendation-derived alternatives should remain a production extension rather than part of the final POC extraction contract.

## Strategy Decision

Use `requests + BeautifulSoup` as the primary implementation path.

Reasons:

- Required category and detail pages return HTTP 200 static HTML.
- Category pages include embedded product URLs and JSON-LD product records.
- Product detail pages include JSON-LD product schema with core fields.
- This avoids Playwright overhead during a 24-hour take-home and keeps the prototype easier to run.

Fallback path:

- If later extraction cannot recover a required field from static HTML, add a narrow browser-rendered fallback for affected pages only.
- Do not introduce browser automation as the default until static extraction is proven insufficient.

LLM fallback:

- Do not add live LLM fallback for the current POC because the required target-category fields are available through deterministic static HTML and JSON-LD.
- If production pages drift, add LLM fallback only as a gated recovery path for missing required fields, unknown page classification, irregular layouts, or selector repair suggestions.
- Validate any LLM-filled fields through the same schema and keep deterministic values as the source of truth where available.

Category scale-out:

- Do not implement full `/catalog/` discovery before final POC submission.
- For production, add a separate category discovery job that extracts category names and URLs from Safco catalog navigation, stores them in a category registry, and schedules each category independently with status, last-crawled timestamp, product-count delta, and failure reason.
- Keep the current `--category-file` path as the lightweight bridge from two default target categories to many production categories.

## Page Classification Markers

Planned page classifiers:

- Category/listing page:
  - URL contains `/catalog/`.
  - title contains a category name.
  - contains category navigation and embedded product/list JSON-LD.
- Product/detail page:
  - URL contains `/product/`.
  - contains one JSON-LD object with `@type = Product`.
  - often contains `magentoStorefrontEvents.context.setProduct`.
- Unknown page:
  - no `/catalog/` or `/product/` URL pattern.
  - no product or list structured data.

## Assumptions and Limitations

- Prices and availability are treated as publicly visible only if returned in unauthenticated static HTML.
- Product variations may require additional parsing from grouped-product scripts or a later browser/API fallback.
- The first `Product` found in JSON-LD does not necessarily match the visually/current first product shown on the category page. The rendered category grid is driven by Algolia rather than direct static anchors: `safco_prod_default_products` with `categories.level1:Dental Supplies /// <category name>` and `type_id:grouped` returns the family-card order. For Sutures & surgical products this returns 56 hits, with Surgifoam, Regenafill Bone Graft Plug, and Ossify Cortical Bone Sheet as the first three visible products. Dental Exam Gloves returns 101 grouped hits, so Algolia discovery must paginate.
- Algolia discovery is the best current fast path because it matches rendered category families and exposes clear pagination. Static HTTP fallback is more auditable and independent of the search index, but it finds fewer products and may not preserve storefront order.
- A short live comparison on June 4, 2026 used Dental Exam Gloves with `--limit 3`, `--request-delay 0.1`, and clean output directories. Algolia discovery found Aquasoft, BeeSure SuperSlim Nitrile, and Microflex Ultraform in 1.562 seconds. Static HTTP discovery found Compac Nitrile, Crave, and Alasta Pro in 3.875 seconds. Detail extraction time was similar after discovery, so the meaningful strategy difference is category URL discovery speed and listing-order fidelity.
- Runtime benchmarking is not required for the POC, but the prototype now records discovery/detail timings in terminal output and crawl reports. Production monitoring should capture discovery elapsed time, discovery method, discovered URL count, and fallback usage per category.
- Unit or pack size is best-effort text parsed from visible descriptions and specification bullets. Some surgical products expose use cases rather than package quantities at the family level, so this field can be null.
- Alternative products are empty when recommendation containers are rendered client-side without static product links. Recommendation-derived alternatives should be treated as a production extension because they require calling or replaying runtime recommendation services and deciding which recommendation units count as product alternatives.
- The prototype should keep the default per-category scrape limit enabled.
- The scraper should use conservative delays and retries; Phase 2 made only a small number of exploratory requests.
- The site may change selectors or structured data shape; extraction should log missing fields instead of hiding failures.

Later targets:

- Keep static HTML JSON-LD and anchor discovery as a fallback. Current evidence shows it finds useful product URLs, but it is slower for discovery on the tested category and does not match the Algolia-backed rendered listing order.
- Grouped product variants are extracted when exposed through static Magento `window.masterData`. Some pages may still hide grouped item state behind client-only rendering or API calls, so variants remain best-effort and a later browser/API fallback may still be needed for missed pages.
- Add a production-only alternative-products job that captures recommendation units such as value options, related products, frequently bought together, and trending products with explicit source labels. Store those as structured recommendation edges rather than flattening them into the core Product Record unless the business definition of "alternative product" is made explicit.
- Add category-discovery coverage for the wider `/catalog/` hierarchy after the final POC, using a registry and queue rather than hardcoding every category.
- Keep stable latest output filenames for reviewer use, and add run-scoped historical snapshots only as an optional production enhancement.

# Playwright product catalog exercises

Use [Product search](product-search.md) and [Cursor pagination](pagination.md) as practice prompts. This directory also contains a small reference implementation and Playwright tests. The app is served on localhost, and Playwright intercepts every product API request.

From this directory, use Node.js 22 or later:

```powershell
npm ci
npx playwright install chromium
npm test
```

The tests read the original 1,000-row synthetic product CSV locally. They use deterministic product subsets to reach the last cursor, and explicit responses to exercise empty results, HTTP 503, and a network abort. Tests require neither Kaggle credentials nor a live API. [Playwright API mocking](https://playwright.dev/docs/mock)

## Fixture provenance

The unmodified [ecommerce_dataset.csv](fixtures/ecommerce_dataset.csv) comes from version 1 of Kenzabz8's synthetic E-Commerce Product Sales Dataset, published December 3, 2025. The publisher labels it Apache 2.0. The CSV contains product ID, name, category, price, units sold, rating, and stock availability. The tests use IDs and names for matching and assertion. [Kaggle dataset](https://www.kaggle.com/datasets/kenzabz8/e-commerce-product-sales-dataset-1000-rows) · [Apache 2.0 license](fixtures/LICENSE-APACHE-2.0.txt)

CSV SHA-256: `3d662c45f6c179cbe3c37111527b9a477ec48ffed0acee85fb04f7190b470295`

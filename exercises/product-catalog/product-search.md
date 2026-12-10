# Mock product search success, empty results, and failures

Build a search form backed by `GET /api/products?q=<term>`. A response contains an `items` array and a nullable `nextCursor`. Use the [Kaggle product fixture](fixtures/ecommerce_dataset.csv) to fulfill matching requests by product name. Register the Playwright route before opening the page.

- Hold a successful response until the test asserts the loading message. Release it and verify the expected product names and IDs in order.
- Return HTTP 200 with an empty array for a query that matches no products. Clear the previous results and show the empty state.
- Mock HTTP 503 and a network abort in separate tests. Show an error and a Retry button. On retry, verify the same query is sent and matching results replace the error.

[Run the reference tests](README.md)

# Test cursor pagination with query-aware route stubs

Build a Load more list backed by `GET /api/products`. The first request sends the search term and obtains items plus a nullable `nextCursor`. Later requests also send the returned cursor. Use a small ordered subset of the [Kaggle product fixture](fixtures/ecommerce_dataset.csv), with two rows per page.

- Assert the initial and subsequent request URLs and verify each product appears once in fixture order.
- Stop offering Load more when the response has `nextCursor: null`.
- Make page two fail with HTTP 503. Keep page one visible and show Retry. Verify that retry sends the same cursor and appends the recovered page exactly once.

[Run the reference tests](README.md)

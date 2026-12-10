import { readFileSync } from 'node:fs';
import { parse } from 'csv-parse/sync';
import { expect, test } from '@playwright/test';

const fixture = new URL('../fixtures/ecommerce_dataset.csv', import.meta.url);
const products = parse(readFileSync(fixture), { columns: true, bom: true });
const cameras = products.filter(product => product.product_name === 'Camera');

function labels(items) {
  return items.map(item => item.product_name + ' #' + item.product_id);
}

async function mockProducts(page, { catalog = products, beforeResponse, pageSize = 3 } = {}) {
  const requests = [];
  await page.route('**/api/products?*', async route => {
    const params = new URL(route.request().url()).searchParams;
    const query = params.get('q');
    const cursor = params.get('cursor');
    const request = { query, cursor };
    requests.push(request);
    if (await beforeResponse?.(route, request)) return;

    const matches = catalog.filter(product => product.product_name.toLowerCase().includes(query.toLowerCase()));
    const offset = cursor === null ? 0 : Number(cursor);
    if (cursor !== null && (!Number.isInteger(offset) || offset <= 0 || offset >= matches.length || offset % pageSize)) {
      await route.fulfill({ status: 400, json: { error: 'Invalid cursor' } });
      return;
    }
    const items = matches.slice(offset, offset + pageSize);
    const nextCursor = offset + pageSize < matches.length ? String(offset + pageSize) : null;
    await route.fulfill({ json: { items, nextCursor } });
  });
  await page.goto('/');
  return requests;
}

async function search(page, query) {
  await page.getByRole('searchbox', { name: 'Product name' }).fill(query);
  await page.getByRole('button', { name: 'Search', exact: true }).click();
}

function rows(page) {
  return page.getByRole('list', { name: 'Products' }).getByRole('listitem');
}

test('shows loading and then matching Kaggle products', async ({ page }) => {
  const release = Promise.withResolvers();
  const requests = await mockProducts(page, { beforeResponse: async () => { await release.promise; } });
  await search(page, 'Camera');
  try {
    await expect(page.getByRole('status')).toHaveText('Loading products…');
    await expect(rows(page)).toHaveCount(0);
  } finally {
    release.resolve();
  }
  await expect(rows(page)).toHaveText(labels(cameras.slice(0, 3)));
  expect(requests).toEqual([{ query: 'Camera', cursor: null }]);
});

test('shows a dedicated empty state for a successful empty response', async ({ page }) => {
  await mockProducts(page);
  await search(page, 'Camera');
  await expect(rows(page)).toHaveCount(3);
  await search(page, 'no-product-matches-this');
  await expect(page.getByRole('status')).toHaveText('No products found.');
  await expect(rows(page)).toHaveCount(0);
  await expect(page.getByRole('alert')).toBeHidden();
  await expect(page.getByRole('button', { name: 'Load more' })).toBeHidden();
});

for (const failure of ['HTTP 503', 'network abort']) {
  test('search recovers from ' + failure, async ({ page }) => {
    let first = true;
    const requests = await mockProducts(page, {
      beforeResponse: async route => {
        if (!first) return false;
        first = false;
        if (failure === 'HTTP 503') await route.fulfill({ status: 503, json: { error: 'Unavailable' } });
        else await route.abort('failed');
        return true;
      },
    });
    await search(page, 'Camera');
    await expect(page.getByRole('alert')).toHaveText('Could not load products.');
    await expect(page.getByRole('status')).toBeEmpty();
    await expect(rows(page)).toHaveCount(0);
    await page.getByRole('button', { name: 'Retry' }).click();
    await expect(rows(page)).toHaveText(labels(cameras.slice(0, 3)));
    await expect(page.getByRole('alert')).toBeHidden();
    expect(requests).toEqual([{ query: 'Camera', cursor: null }, { query: 'Camera', cursor: null }]);
  });
}

test('appends each page once and hides Load more after the last cursor', async ({ page }) => {
  const subset = cameras.slice(0, 5);
  const requests = await mockProducts(page, { catalog: subset, pageSize: 2 });
  await search(page, 'Camera');
  await expect(rows(page)).toHaveText(labels(subset.slice(0, 2)));
  const more = page.getByRole('button', { name: 'Load more' });
  await more.click();
  await expect(rows(page)).toHaveText(labels(subset.slice(0, 4)));
  await more.click();
  await expect(rows(page)).toHaveText(labels(subset));
  await expect(more).toBeHidden();
  expect(requests).toEqual([
    { query: 'Camera', cursor: null }, { query: 'Camera', cursor: '2' }, { query: 'Camera', cursor: '4' },
  ]);
});

test('retains loaded rows and retries the same cursor after pagination fails', async ({ page }) => {
  const subset = cameras.slice(0, 4);
  let failed = false;
  const requests = await mockProducts(page, {
    catalog: subset,
    pageSize: 2,
    beforeResponse: async (route, { cursor }) => {
      if (cursor !== '2' || failed) return false;
      failed = true;
      await route.fulfill({ status: 503, json: { error: 'Unavailable' } });
      return true;
    },
  });
  await search(page, 'Camera');
  await expect(rows(page)).toHaveText(labels(subset.slice(0, 2)));
  await page.getByRole('button', { name: 'Load more' }).click();
  await expect(page.getByRole('alert')).toHaveText('Could not load products.');
  await expect(rows(page)).toHaveText(labels(subset.slice(0, 2)));
  await page.getByRole('button', { name: 'Retry' }).click();
  await expect(rows(page)).toHaveText(labels(subset));
  await expect(page.getByRole('alert')).toBeHidden();
  await expect(page.getByRole('button', { name: 'Load more' })).toBeHidden();
  expect(requests).toEqual([
    { query: 'Camera', cursor: null }, { query: 'Camera', cursor: '2' }, { query: 'Camera', cursor: '2' },
  ]);
});

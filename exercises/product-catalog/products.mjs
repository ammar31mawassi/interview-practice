const search = document.querySelector('#search');
const submit = search.querySelector('button');
const input = document.querySelector('#query');
const status = document.querySelector('#status');
const error = document.querySelector('#error');
const results = document.querySelector('#results');
const more = document.querySelector('#more');
const retry = document.querySelector('#retry');

let failedRequest;
let nextPage;

async function load(request) {
  const { query, cursor } = request;
  const url = new URL('/api/products', location.origin);
  url.searchParams.set('q', query);
  if (cursor !== null) url.searchParams.set('cursor', cursor);

  submit.disabled = true;
  more.hidden = true;
  retry.hidden = true;
  error.hidden = true;
  status.textContent = 'Loading products…';
  try {
    const response = await fetch(url);
    if (!response.ok) throw new Error('Product request failed');
    const { items, nextCursor } = await response.json();
    if (cursor === null) results.replaceChildren();
    for (const product of items) {
      const row = document.createElement('li');
      row.textContent = [product.product_name, '#' + product.product_id].join(' ');
      results.append(row);
    }
    nextPage = { query, cursor: nextCursor };
    more.hidden = nextCursor === null;
    status.textContent = results.children.length ? '' : 'No products found.';
  } catch {
    failedRequest = request;
    status.textContent = '';
    error.textContent = 'Could not load products.';
    error.hidden = false;
    retry.hidden = false;
  } finally {
    submit.disabled = false;
  }
}

search.addEventListener('submit', event => {
  event.preventDefault();
  if (submit.disabled) return;
  results.replaceChildren();
  void load({ query: input.value.trim(), cursor: null });
});
more.addEventListener('click', () => void load(nextPage));
retry.addEventListener('click', () => void load(failedRequest));

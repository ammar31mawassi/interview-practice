import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';

const page = await readFile(new URL('./index.html', import.meta.url));
const script = await readFile(new URL('./products.mjs', import.meta.url));

createServer((request, response) => {
  if (request.method === 'GET' && request.url === '/') {
    response.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }).end(page);
  } else if (request.method === 'GET' && request.url === '/products.mjs') {
    response.writeHead(200, { 'Content-Type': 'text/javascript; charset=utf-8' }).end(script);
  } else {
    response.writeHead(404).end();
  }
}).listen(4173, '127.0.0.1');

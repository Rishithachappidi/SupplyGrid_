import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { expect, test } from '@playwright/test';

const paths = {
  '/SupplyGrid.html': 'text/html',
  '/web/dashboard.css': 'text/css',
  '/web/dashboard.js': 'text/javascript',
  '/demo/results.json': 'application/json',
};
let server;
let baseURL = process.env.SUPPLYGRID_BASE_URL;

test.beforeAll(async () => {
  if (baseURL) return;
  const assets = new Map();
  for (const [path, type] of Object.entries(paths)) {
    assets.set(path, { type, body: await readFile(new URL(`../..${path}`, import.meta.url)) });
  }
  server = createServer((request, response) => {
    const asset = assets.get(request.url);
    if (!asset) return response.writeHead(404).end();
    response.writeHead(200, { 'content-type': asset.type }).end(asset.body);
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  baseURL = `http://127.0.0.1:${server.address().port}/`;
});

test.afterAll(async () => {
  if (!server) return;
  server.closeAllConnections();
  await new Promise(resolve => server.close(resolve));
});

function openDashboard(page) {
  return page.goto(new URL('SupplyGrid.html', baseURL).href);
}

test('switches scenario and replays the selected event', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await openDashboard(page);
  await expect(page.getByRole('heading', { name: 'Disruption control tower' })).toBeVisible();
  await expect(page.locator('#objective')).toHaveText('$20.00');
  await page.getByLabel(/Extended disruption/).check();
  await expect(page.locator('#objective')).toHaveText('$134.00');
  await expect(page.locator('#assumptions')).toContainText('16 additional units short');
  await expect(page.locator('#protected')).toHaveText('5');
  await page.getByLabel('Warehouse event').selectOption('severe');
  await page.getByRole('button', { name: 'Apply stock loss' }).click();
  await expect(page.getByRole('row', { name: /Modeled cost/ })).toContainText('$362.00');
  await expect(page.locator('#event-detail')).toContainText('went from 10 to 4 units');
  await expect(page.locator('#event-detail')).toContainText('failed its audit');
  await page.getByText('Revised actions', { exact: true }).click();
  await expect(page.locator('#revised-actions')).toBeVisible();
  await page.getByLabel(/Rush orders/).check();
  await expect(page.getByRole('row', { name: /Modeled cost/ })).toContainText('—');
  await page.getByRole('button', { name: 'Apply stock loss' }).click();
  await expect(page.locator('#event-detail')).toContainText('remains feasible');
  expect(errors).toEqual([]);
});

test('is usable on a narrow viewport', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await openDashboard(page);
  await expect(page.getByRole('heading', { name: 'Choose a disruption' })).toBeVisible();
  await page.getByLabel(/Partial capacity/).check();
  await expect(page.locator('#objective')).toHaveText('$130.00');
  await expect(page.locator('#assumptions')).toContainText('0 additional units short');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  await page.getByRole('button', { name: 'Apply stock loss' }).click();
  await expect(page.getByRole('row', { name: /Modeled cost/ })).toContainText('$152.00');
});

test('shows a results link when the demo data is unavailable', async ({ page }) => {
  await page.route('**/demo/results.json', route => route.fulfill({ status: 503, body: 'Unavailable' }));
  await openDashboard(page);
  await expect(page.getByRole('status')).toContainText('scenario results could not be loaded');
  await expect(page.getByRole('link', { name: 'Open the saved results' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Apply stock loss' })).toBeHidden();
});

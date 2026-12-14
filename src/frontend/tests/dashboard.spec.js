import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { expect, test } from '@playwright/test';

const paths = {
  '/index.html': 'text/html',
  '/SupplyGrid.html': 'text/html',
  '/assets/dashboard.css': 'text/css',
  '/assets/dashboard.js': 'text/javascript',
  '/demo/results.json': 'application/json',
  '/data/forecast_baselines_v2.json': 'application/json',
};
const projectPath = '/SupplyGrid_';
let server;
let baseURL = process.env.SUPPLYGRID_BASE_URL;

test.beforeAll(async () => {
  if (baseURL) return;
  const assets = new Map();
  for (const [path, type] of Object.entries(paths)) {
    assets.set(path, { type, body: await readFile(new URL(`../../../build/site${path}`, import.meta.url)) });
  }
  server = createServer((request, response) => {
    const pathname = new URL(request.url, 'http://localhost').pathname;
    if (!pathname.startsWith(`${projectPath}/`)) return response.writeHead(404).end();
    const path = pathname.slice(projectPath.length);
    const asset = assets.get(path === '/' ? '/index.html' : path);
    if (!asset) return response.writeHead(404).end();
    response.writeHead(200, { 'content-type': asset.type }).end(asset.body);
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  baseURL = `http://127.0.0.1:${server.address().port}${projectPath}/`;
});

test.afterAll(async () => {
  if (!server) return;
  server.closeAllConnections();
  await new Promise(resolve => server.close(resolve));
});

function openDashboard(page) {
  return page.goto(baseURL);
}

test('replays the opening stock loss and shows the decision evidence', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openDashboard(page);
  const preview = page.locator('#scenario-preview');
  const button = preview.getByRole('button', { name: 'Replay stock loss' });
  await expect(button).toBeInViewport();
  await expect(preview.locator('#preview-initial')).toContainText('$20.00');
  await expect(preview.locator('#preview-initial')).toContainText('2 of 2 orders protected');

  await button.click();
  await expect(preview.locator('#preview-revised')).toContainText('$164.00');
  await expect(preview.locator('#preview-revised')).toContainText('1 of 2 orders protected');
  await expect(preview.locator('#preview-event')).toContainText('Order O102 lost coverage.');
  await expect(page.getByLabel('Warehouse event')).toHaveValue('severe');
  await preview.getByRole('link', { name: 'See cost and order details' }).click();
  await expect(page).toHaveURL(/#replan$/);

  const evidence = page.locator('#replay-evidence');
  await expect(evidence.locator('#replay-stock')).toContainText('needed 7 units from W102');
  await expect(evidence.locator('#removed-transfers')).toContainText('Transfer 4 units for O102');
  const costs = evidence.getByRole('table', { name: 'Where the modeled cost comes from' });
  await expect(costs.getByRole('row', { name: /Stock transfer transport/ })).toContainText('$9.00');
  await expect(costs.getByRole('row', { name: /Remaining order penalties/ })).toContainText('$155.00');
  await expect(costs.getByRole('row', { name: /Total/ })).toContainText('$164.00');

  await preview.getByRole('button', { name: 'Reset replay' }).click();
  await expect(preview.locator('#preview-revised')).toBeHidden();
  await expect(evidence).toBeHidden();
  await expect(page.locator('#comparison')).toContainText('Pending');
});

test('switches scenario and replays the selected event', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await openDashboard(page);
  await expect(page.getByRole('heading', { name: 'Compare recovery plans after a supplier outage' })).toBeVisible();
  await expect(page.locator('#objective')).toHaveText('$20.00');
  await page.getByLabel(/Extended disruption/).check();
  await expect(page.locator('#objective')).toHaveText('$134.00');
  await expect(page.locator('#assumptions')).toContainText('16 additional units short');
  await expect(page.locator('#protected')).toHaveText('5');
  await page.getByLabel('Warehouse event').selectOption('severe');
  await page.getByRole('button', { name: 'Apply stock loss' }).click();
  await expect(page.getByRole('row', { name: /Modeled cost/ })).toContainText('$362.00');
  await expect(page.locator('#preview-revised')).toContainText('$362.00');
  await expect(page.locator('#event-detail')).toContainText('went from 10 to 4 units');
  await expect(page.locator('#event-detail')).toContainText('failed its audit');
  await page.getByText('Revised actions', { exact: true }).click();
  await expect(page.locator('#revised-actions')).toBeVisible();
  await page.getByLabel(/Rush orders/).check();
  await expect(page.getByRole('row', { name: /Modeled cost/ })).toContainText('Pending');
  await expect(page.locator('#replay-evidence')).toBeHidden();
  await page.getByRole('button', { name: 'Apply stock loss' }).click();
  await expect(page.locator('#event-detail')).toContainText('remains feasible');
  await expect(page.locator('#removed-transfer-details')).toBeHidden();
  expect(errors).toEqual([]);
});

test('is usable on a narrow viewport', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await openDashboard(page);
  await expect(page.getByRole('heading', { name: 'Choose a disruption' })).toBeVisible();
  await page.getByLabel(/Partial capacity/).check();
  await expect(page.locator('#objective')).toHaveText('$130.00');
  await expect(page.locator('#assumptions')).toContainText('0 additional units short');
  for (const width of [320, 360, 768]) {
    await page.setViewportSize({ width, height: 800 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  await page.setViewportSize({ width: 360, height: 800 });
  await page.getByRole('button', { name: 'Apply stock loss' }).click();
  await expect(page.getByRole('row', { name: /Modeled cost/ })).toContainText('$152.00');
  const outcome = page.locator('#event-outcome');
  await expect(outcome).toBeInViewport();
  await expect(outcome).toContainText('$152.00');
  await expect(outcome).toContainText('5 of 5');
  await expect(outcome).toContainText('Passed');
});

test('shows a results link when the demo data is unavailable', async ({ page }) => {
  await page.route('**/demo/results.json', route => route.fulfill({ status: 503, body: 'Unavailable' }));
  await openDashboard(page);
  await expect(page.locator('#status')).toContainText('scenario results could not be loaded');
  await expect(page.getByRole('link', { name: 'Open the saved results' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Apply stock loss' })).toBeHidden();
  await expect(page.locator('#scenario-preview')).toBeHidden();
  await expect(page.getByRole('link', { name: 'Trace the affected orders' })).toHaveAttribute('href', '#lab');
  await expect(page.locator('#forecast-bars')).toBeVisible();
});

test('compares policies and published forecasts with alternate metrics', async ({ page }) => {
  await openDashboard(page);
  const policies = page.locator('#policies');
  const forecast = page.locator('#forecast-bars');
  await expect(policies.getByText('$20.00')).toHaveCount(2);
  await page.getByRole('group', { name: 'Policy comparison metric' }).getByText('Orders protected').click();
  await expect(policies.locator('li').filter({ hasText: 'Optimized plan' }).locator('strong')).toHaveText('2');
  await page.getByLabel(/Extended disruption/).check();
  await expect(policies.locator('li').filter({ hasText: 'Optimized plan' }).locator('strong')).toHaveText('5');
  await expect(forecast.locator('li').filter({ hasText: 'Frozen XGBoost' })).toContainText('0.121');
  await page.getByText('ROC-AUC', { exact: true }).click();
  await expect(forecast.locator('li').filter({ hasText: 'Frozen XGBoost' })).toContainText('0.571');
  await expect(forecast.locator('li').filter({ hasText: 'Prevalence baseline' })).toContainText('0.500');
  await expect(page.locator('#forecast-scale')).toContainText('0–1.00');
});

test('opens the project map and preserves bookmarks from the old dashboard URL', async ({ page }) => {
  await page.goto(new URL('SupplyGrid.html?from=bookmark#replan', baseURL).href);
  await expect(page).toHaveURL(new URL('?from=bookmark#replan', baseURL).href);
  await expect(page.getByRole('heading', { name: 'Replan after stock loss' })).toBeVisible();
  await page.getByRole('link', { name: 'View project map' }).click();
  await expect(page).toHaveURL(/#project$/);
  const risk = page.locator('#stage-risk');
  await risk.getByText('Inputs and output').focus();
  await page.keyboard.press('Enter');
  await expect(risk.getByText(/dated supplier signals/i)).toBeVisible();
  await page.getByRole('link', { name: 'Trace the affected orders' }).click();
  await expect(page).toHaveURL(/#network$/);
});

test('keeps replay available if the forecast data cannot load', async ({ page }) => {
  await page.route('**/data/forecast_baselines_v2.json', route => route.fulfill({ status: 503, body: 'Unavailable' }));
  await openDashboard(page);
  await expect(page.locator('#forecast-status')).toContainText('forecast comparison could not be loaded');
  await expect(page.locator('#objective')).toHaveText('$20.00');
});

test('supports keyboard scenario selection, skip navigation, and reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await openDashboard(page);
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Skip to main content' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('main')).toBeFocused();
  expect(await page.locator('html').evaluate(element => getComputedStyle(element).scrollBehavior)).toBe('auto');

  const selected = page.getByRole('radio', { name: /Rush orders/ });
  await selected.focus();
  await expect(selected).toBeFocused();
  expect(await selected.evaluate(element => getComputedStyle(element.nextElementSibling).outlineWidth)).toBe('2px');
  await page.keyboard.press('ArrowDown');
  await expect(page.getByRole('radio', { name: /Extended disruption/ })).toBeChecked();
  await expect(page.locator('#preview-case')).toHaveText('Extended disruption');
  await expect(page.locator('#preview-initial')).toContainText('$134.00');

  await page.getByRole('link', { name: 'Compare all recovery policies' }).click();
  await expect(page).toHaveURL(/#plan$/);
  const brokenAnchors = await page.locator('a[href^="#"]').evaluateAll(links =>
    links.map(link => link.hash.slice(1)).filter(id => !id || !document.getElementById(id)));
  expect(brokenAnchors).toEqual([]);
});

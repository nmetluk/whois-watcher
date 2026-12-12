import { test, expect, sdk, assertSdkBoot } from './fixture';
import type { Harness, Identity, Snapshot } from './fixture';
import type { Page, TestInfo } from '@playwright/test';
import { writeFile } from 'node:fs/promises';
import { messages as ru } from '../src/locales/ru';
import { messages as en } from '../src/locales/en';

type Messages = typeof ru | typeof en;
function messages(info: TestInfo): Messages { return info.project.name === 'ru' ? ru : en; }
function snapshot(app: Harness, identity: Identity, other = false) {
  return app.command<Snapshot>('snapshot', {
    telegramId: other ? identity.otherTelegramId : identity.telegramId,
    invalidTelegramId: identity.invalidTelegramId,
  });
}
async function home(page: Page, app: Harness, m: Messages, sdkTimeout = 10_000) {
  const responses: number[] = [];
  const observed = (response: import('@playwright/test').Response) => {
    if (new URL(response.url()).pathname === '/api/webapp/portfolio') responses.push(response.status());
  };
  page.on('response', observed);
  try {
    await page.goto(app.origin + '/app/');
    await assertSdkBoot(page, sdkTimeout);
    await expect.poll(() => responses[0], { message: 'initial_portfolio_api_not_successful' }).toBe(200);
    await expect(page.getByRole('button', { name: m.addDomainTitle, exact: true })).toBeVisible();
  } finally { page.off('response', observed); }
}
async function add(page: Page, app: Harness, m: Messages, domain: string) {
  await page.getByRole('button', { name: m.addDomainTitle, exact: true }).click();
  await page.getByLabel(m.domainLabel, { exact: true }).fill(domain);
  const response = page.waitForResponse(r => r.url() === app.origin + '/api/webapp/add' && r.request().method() === 'POST');
  await page.getByRole('button', { name: m.addDomainTitle, exact: true }).click();
  expect([200, 201]).toContain((await response).status());
  await expect(page.getByText(domain, { exact: true })).toBeVisible();
}
async function more(page: Page, m: Messages, target: string) {
  await page.locator('.tg-tabbar').getByRole('button', { name: m.tabMore, exact: true }).click();
  await page.locator('.tg-settings-menu').filter({ hasText: target }).click();
}
async function domains(page: Page, m: Messages) {
  await page.locator('.tg-tabbar').getByRole('button', { name: m.tabDomains, exact: true }).click();
}
async function back(page: Page, m: Messages) { await page.getByRole('button', { name: m.back, exact: true }).first().click(); }
async function browserApi(page: Page, path: string, method = 'GET', body?: object) {
  return page.evaluate(async ({ path, method, body }) => {
    const host = window as Window & { Telegram?: { WebApp?: { initData?: string } } };
    const signature = host.Telegram?.WebApp?.initData;
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (signature) headers['X-Telegram-Init-Data'] = signature;
    const response = await fetch('/api/webapp' + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
    return { status: response.status, body: await response.json() as unknown };
  }, { path, method, body });
}

test('mobile /app/ shows the real initial portfolio after assets and API', async ({ appPage: page, browser, app, identity }, info) => {
  const m = messages(info);
  await home(page, app, m);
  await expect(page.getByText(m.portfolioEmpty, { exact: true })).toBeVisible();
  await expect(page.locator('.tg-tabbar')).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  expect(await page.locator('.tg-screen').evaluate(el => getComputedStyle(el).display)).toBe('flex');
  expect((await snapshot(app, identity)).domains).toEqual([]);
  console.log('Browser:', browser.version(), 'mobile viewport390x844', 'real API/PG/Redis initial screen');
  await page.screenshot({ path: info.outputPath('initial-mobile.png') });
});

test('startup guard rejects an HTML page with the real SDK tag removed', async ({ appPage: page, app }, info) => {
  let removed = false;
  await page.route(app.origin + '/app/', async route => {
    const response = await route.fetch();
    const html = await response.text();
    const tag = /<script src="https:\/\/telegram\.org\/js\/telegram-web-app\.js"><\/script>/g;
    expect(html.match(tag), 'control requires exactly one real SDK tag').toHaveLength(1);
    removed = true;
    await route.fulfill({ response, body: html.replace(tag, '') });
  });
  await expect(home(page, app, messages(info), 1000)).rejects.toThrow('sdk_script_not_requested');
  expect(removed).toBe(true);
  expect(await page.evaluate(() => Boolean((window as Window & { Telegram?: unknown }).Telegram))).toBe(false);
  expect((await browserApi(page, '/settings')).status).toBe(401);
});

test('startup guard rejects removal of the actual compiled ready call', async ({ appPage: page, app }, info) => {
  let removed = 0;
  await page.route(app.origin + '/app/assets/*.js', async route => {
    const response = await route.fetch();
    const body = await response.text();
    const call = /\b[$\w]+\.ready\?\.\(\),/g;
    const matches = body.match(call);
    if (matches) {
      expect(matches, 'control requires one actual initTelegram ready call').toHaveLength(1);
      removed += matches.length;
    }
    await route.fulfill({ response, body: body.replace(call, '') });
  });
  await expect(home(page, app, messages(info), 1000)).rejects.toThrow('sdk_ready_not_called');
  expect(removed).toBe(1);
  // SDK script and signed API still work; rejection is specifically missing ready.
  expect((await browserApi(page, '/settings')).status).toBe(200);
});

test('add, duplicate, reload and reopen the saved domain card', async ({ appPage: page, app, identity }, info) => {
  const m = messages(info), domain = `tracked-${identity.suffix}.example.com`;
  await home(page, app, m);
  await add(page, app, m, domain);
  expect((await snapshot(app, identity)).domains.map(d => d.domain)).toEqual([domain]);
  await page.reload();
  await page.getByText(domain, { exact: true }).click();
  await expect(page.locator('.tg-htitle')).toHaveText(domain);
  await expect(page.getByRole('region', { name: m.groupMembership })).toBeVisible();
  await back(page, m);
  await add(page, app, m, domain);
  const saved = await snapshot(app, identity);
  expect(saved.domains).toHaveLength(1);
  expect(saved.domains[0].domain).toBe(domain);
  expect(saved.requests.filter(r => r.method === 'POST' && r.path === '/api/webapp/add').map(r => r.status)).toEqual([201, 200]);
});

test('user settings and false domain preference persist across full reloads', async ({ appPage: page, app, identity }, info) => {
  const m = messages(info), domain = `settings-${identity.suffix}.example.com`;
  await home(page, app, m); await add(page, app, m, domain);
  await more(page, m, m.settingsTitle);
  await page.getByLabel(m.notifyHourLabel, { exact: true }).fill('0');
  await page.getByLabel(m.timezoneLabel, { exact: true }).fill('UTC');
  await page.getByRole('button', { name: m.save, exact: true }).click();
  await expect(page.getByText(m.settingsSaved, { exact: true })).toBeVisible();
  let saved = await snapshot(app, identity);
  expect(saved.user.notifyHour).toBe(0); expect(saved.user.timezone).toBe('UTC');
  // Saved EN wins over the browser SDK's RU language, including after reload.
  expect(saved.user.language).toBe(info.project.name);
  await page.reload(); await more(page, m, m.settingsTitle);
  await expect(page.getByLabel(m.notifyHourLabel, { exact: true })).toHaveValue('0');
  await expect(page.getByLabel(m.timezoneLabel, { exact: true })).toHaveValue('UTC');
  await back(page, m); await domains(page, m);
  await page.getByText(domain, { exact: true }).click();
  await page.getByRole('checkbox', { name: m.notify_expiry, exact: true }).uncheck();
  await page.getByRole('button', { name: m.save, exact: true }).click();
  await expect(page.getByText(m.settingsSaved, { exact: true })).toBeVisible();
  saved = await snapshot(app, identity); expect(saved.domains[0].notify_expiry).toBe(false);
  await page.reload(); await page.locator('.tg-drow-name').filter({ hasText: domain }).click();
  await expect(page.getByRole('checkbox', { name: m.notify_expiry, exact: true })).not.toBeChecked();
  expect((await snapshot(app, identity)).domains[0].notify_expiry).toBe(false);
});

test('real CSV File survives 503 and manual retry; counters agree with saved portfolio', async ({ appPage: page, app, identity }, info) => {
  const m = messages(info), existing = `existing-${identity.suffix}.example.com`, fresh = `import-${identity.suffix}.example.net`;
  await home(page, app, m); await add(page, app, m, existing);
  await more(page, m, m.transferTitle);
  const path = info.outputPath('portfolio.csv');
  await writeFile(path, `\uFEFFdomain,note\n${existing},"memo\u2028unexpected.example.com"\n${fresh},"synthetic"\n`, { mode: 0o600 });
  await page.getByLabel(m.transferFile, { exact: true }).setInputFiles(path);
  await app.command('fault', { telegramId: identity.telegramId, enabled: true });
  await page.getByRole('button', { name: m.transferImport, exact: true }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.getByText(/portfolio\.csv/)).toBeVisible();
  expect(await page.locator('input[type=file]').evaluate(el => (el as HTMLInputElement).files?.[0]?.name)).toBe('portfolio.csv');
  expect((await snapshot(app, identity)).domains.map(d => d.domain)).toEqual([existing]);
  await app.command('fault', { telegramId: identity.telegramId, enabled: false });
  const response = page.waitForResponse(r => new URL(r.url()).pathname === '/api/webapp/import' && r.request().method() === 'POST');
  await page.getByRole('button', { name: m.transferImport, exact: true }).click();
  expect((await response).status()).toBe(200);
  const summary = page.getByRole('region', { name: m.transferResult });
  await expect(summary.getByText(`${m.transferPendingAdded}: 1`, { exact: true })).toBeVisible();
  await expect(summary.getByText(`${m.transferExisting}: 1`, { exact: true })).toBeVisible();
  await expect(summary.getByText(`${m.transferTotal}: 2`, { exact: true })).toBeVisible();
  const saved = await snapshot(app, identity);
  expect(saved.domains.map(d => d.domain).sort()).toEqual([existing, fresh].sort());
  expect(saved.requests.filter(r => r.method === 'POST' && r.path === '/api/webapp/import').map(r => r.status)).toEqual([503, 200]);
  await page.reload();
  await expect(page.getByText(existing, { exact: true })).toBeVisible();
  await expect(page.getByText(fresh, { exact: true })).toBeVisible();
});

test('group membership filters the portfolio and detaching keeps the domain', async ({ appPage: page, app, identity }, info) => {
  const m = messages(info), domain = `grouped-${identity.suffix}.example.com`, outside = `outside-${identity.suffix}.example.net`, name = `Client ${identity.suffix}`;
  await home(page, app, m); await add(page, app, m, domain); await add(page, app, m, outside);
  await more(page, m, m.groupsLabel);
  await page.getByRole('button', { name: m.groupCreate, exact: true }).click();
  await page.getByLabel(m.groupName, { exact: true }).fill(name);
  await page.getByRole('button', { name: m.groupSave, exact: true }).click();
  await expect(page.getByRole('button', { name: `${m.groupEdit} ${name}`, exact: true })).toBeVisible();
  await back(page, m); await domains(page, m);
  await page.getByText(domain, { exact: true }).click();
  let panel = page.getByRole('region', { name: m.groupMembership });
  const attached = page.waitForResponse(r => r.request().method() === 'POST' && /\/domain\/\d+\/groups$/.test(new URL(r.url()).pathname));
  await panel.getByRole('checkbox', { name: new RegExp(name) }).click();
  expect((await attached).status()).toBe(200);
  await expect(panel.getByRole('checkbox', { name: new RegExp(name) })).toBeChecked();
  let saved = await snapshot(app, identity);
  expect(saved.memberships).toEqual([[saved.domains[0].id, saved.groups[0].id]]);
  await panel.getByRole('button', { name: `${m.groupOpen} ${name}`, exact: true }).click();
  await expect(page.getByRole('button', { name: m.groupRemoveFilter, exact: true })).toBeVisible();
  await expect(page.getByText(domain, { exact: true })).toBeVisible();
  await expect(page.getByText(outside, { exact: true })).toHaveCount(0);
  await page.getByText(domain, { exact: true }).click();
  panel = page.getByRole('region', { name: m.groupMembership });
  const detached = page.waitForResponse(r => r.request().method() === 'DELETE' && /\/domain\/\d+\/groups\/\d+$/.test(new URL(r.url()).pathname));
  await panel.getByRole('checkbox', { name: new RegExp(name) }).click();
  expect((await detached).status()).toBe(200);
  await expect(panel.getByRole('checkbox', { name: new RegExp(name) })).not.toBeChecked();
  saved = await snapshot(app, identity);
  expect(saved.memberships).toEqual([]); expect(saved.domains).toHaveLength(2);
  await panel.getByRole('button', { name: `${m.groupOpen} ${name}`, exact: true }).click();
  await expect(page.getByText(m.portfolioNoMatches, { exact: true })).toBeVisible();
  await page.getByRole('button', { name: m.groupRemoveFilter, exact: true }).click();
  await expect(page.getByText(domain, { exact: true })).toBeVisible();
  await expect(page.getByText(outside, { exact: true })).toBeVisible();
});

test('Wishlist add/remove is independent of the tracked subscription', async ({ appPage: page, app, identity }, info) => {
  const m = messages(info), domain = `wish-${identity.suffix}.example.com`;
  await home(page, app, m); await add(page, app, m, domain);
  await more(page, m, 'Wishlist');
  await page.getByLabel(m.wishName, { exact: true }).fill(domain);
  await page.getByRole('button', { name: m.wishAdd, exact: true }).click();
  await expect(page.getByText(m.wishAdded, { exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: domain, exact: true })).toBeVisible();
  await expect(page.getByText(m.wishUnknown, { exact: true })).toBeVisible();
  let saved = await snapshot(app, identity);
  expect(saved.wishlist).toEqual([domain]); expect(saved.domains).toHaveLength(1);
  await page.getByRole('button', { name: `${m.wishDelete} ${domain}`, exact: true }).click();
  await page.getByRole('dialog', { name: m.wishConfirm }).getByRole('button', { name: m.wishDelete, exact: true }).click();
  await expect(page.getByText(m.wishEmpty, { exact: true })).toBeVisible();
  saved = await snapshot(app, identity);
  expect(saved.wishlist).toEqual([]); expect(saved.domains[0].domain).toBe(domain);
  await page.reload(); await expect(page.getByText(domain, { exact: true })).toBeVisible();
  await more(page, m, 'Wishlist'); await expect(page.getByText(m.wishEmpty, { exact: true })).toBeVisible();
});

test('real auth, ownership and input-preserving manual retry have no extra writes', async ({ appPage: page, browser, app, identity }, info) => {
  const m = messages(info), domain = `retry-${identity.suffix}.example.com`;
  await home(page, app, m);
  await page.getByRole('button', { name: m.addDomainTitle, exact: true }).click();
  await page.getByLabel(m.domainLabel, { exact: true }).fill(domain);
  await app.command('fault', { telegramId: identity.telegramId, enabled: true });
  await page.getByRole('button', { name: m.addDomainTitle, exact: true }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.getByLabel(m.domainLabel, { exact: true })).toHaveValue(domain);
  expect((await snapshot(app, identity)).domains).toEqual([]);
  await app.command('fault', { telegramId: identity.telegramId, enabled: false });
  await page.getByRole('button', { name: m.addDomainTitle, exact: true }).click();
  await expect(page.getByText(domain, { exact: true })).toBeVisible();
  const before = await snapshot(app, identity);
  expect(before.domains).toHaveLength(1);
  expect(before.requests.filter(r => r.method === 'POST' && r.path === '/api/webapp/add').map(r => r.status)).toEqual([503, 201]);
  const foreign = await browser.newContext();
  try {
    const other = await foreign.newPage();
    const observed = await sdk(other, identity.other, app.origin);
    await home(other, app, m);
    await expect(other.getByText(m.portfolioEmpty, { exact: true })).toBeVisible();
    expect((await browserApi(other, `/domain/${before.domains[0].id}`)).status).toBe(404);
    expect((await browserApi(other, `/domain/${before.domains[0].id}/settings`, 'PATCH', { notify_expiry: false })).status).toBe(404);
    expect((await snapshot(app, identity, true)).domains).toEqual([]);
    expect(observed.unexpected).toEqual([]); expect(observed.pageErrors).toEqual([]);
  } finally { await foreign.close(); }
  for (const signature of ['', identity.forged, identity.expired]) {
    const context = await browser.newContext();
    try {
      const denied = await context.newPage();
      const observed = await sdk(denied, signature, app.origin);
      await denied.goto(app.origin + '/app/');
      await assertSdkBoot(denied);
      const response = await browserApi(denied, '/settings');
      expect(response.status).toBe(401);
      expect(observed.unexpected).toEqual([]); expect(observed.pageErrors).toEqual([]);
    } finally { await context.close(); }
  }
  const after = await snapshot(app, identity);
  expect(after.domains).toEqual(before.domains);
  expect(after.invalidUserCreated).toBe(false);
});

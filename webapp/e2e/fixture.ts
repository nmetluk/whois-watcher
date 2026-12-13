import { test as base, expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { createInterface } from 'node:readline';
import { dirname, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

export interface Identity {
  owner: string; other: string; expired: string; forged: string;
  telegramId: number; otherTelegramId: number; invalidTelegramId: number; suffix: string;
}
export interface Snapshot {
  user: { id: number; language: string; timezone: string; notifyHour: number };
  domains: { id: number; domain: string; notify_expiry: boolean; is_muted: boolean }[];
  wishlist: string[]; groups: { id: number; name: string }[]; memberships: [number, number][];
  invalidUserCreated: boolean; networkAttempts: number;
  requests: { method: string; path: string; status: number }[];
}
interface Ready { ready: true; origin: string }
interface Reply { id: number; ok: boolean; result: unknown; error?: string }
export interface Harness {
  origin: string;
  command<T>(op: string, values?: Record<string, unknown>): Promise<T>;
}
const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');

export const test = base.extend<{ identity: Identity; appPage: Page }, { app: Harness }>({
  app: [async ({ browserName }, provide) => {
    expect(browserName).toBe('chromium');
    const env: NodeJS.ProcessEnv = {};
    for (const name of ['PATH', 'POSTGRES_HOST', 'POSTGRES_PORT', 'POSTGRES_USER', 'POSTGRES_PASSWORD',
      'POSTGRES_DB', 'REDIS_HOST', 'REDIS_PORT', 'RUNNER_TRACKING_ID', 'SYSTEMROOT']) {
      if (process.env[name] !== undefined) env[name] = process.env[name];
    }
    env.WEBAPP_E2E = '1';
    env.BOT_TOKEN = '123456:' + randomBytes(32).toString('base64url');
    env.WEBHOOK_BASE_URL = 'https://synthetic.invalid';
    env.WEBHOOK_SECRET = randomBytes(24).toString('base64url');
    env.ENVIRONMENT = 'development';
    const python = resolve(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
    const child = spawn(python, ['-u', '-m', 'tests.integration.webapp_e2e_server'], {
      cwd: root, env, stdio: ['pipe', 'pipe', 'pipe'],
    });
    let next = 0, stderr = '', readyComplete = false;
    const pending = new Map<number, { resolve: (value: unknown) => void; reject: (error: Error) => void }>();
    let readyResolve: (value: Ready) => void;
    let readyReject: (error: Error) => void;
    const ready = new Promise<Ready>((resolve, reject) => { readyResolve = resolve; readyReject = reject; });
    child.stderr.on('data', (data: Buffer) => { stderr = (stderr + data.toString()).slice(-8192); });
    const lines = createInterface({ input: child.stdout });
    lines.on('line', (line: string) => {
      let message: Ready | Reply;
      try { message = JSON.parse(line) as Ready | Reply; }
      catch { readyReject(new Error('invalid fixture protocol')); child.kill('SIGTERM'); return; }
      if ('ready' in message) { readyResolve(message); return; }
      const request = pending.get(message.id);
      if (!request) return; // A timed-out request cannot complete a later operation.
      pending.delete(message.id);
      if (message.ok) request.resolve(message.result);
      else request.reject(new Error(message.error || 'fixture failed'));
    });
    const exited = new Promise<number | null>(resolve => child.once('exit', code => {
      let safe = stderr;
      for (const key of ['POSTGRES_PASSWORD', 'BOT_TOKEN', 'WEBHOOK_SECRET']) {
        const secret = env[key]; if (secret) safe = safe.replaceAll(secret, '<redacted>');
      }
      const error = new Error(`E2E fixture exited (${code}); startup stderr: ${safe}`);
      readyReject(error); pending.forEach(value => value.reject(error)); resolve(code);
    }));
    const app: Harness = {
      origin: '',
      command<T>(op: string, values: Record<string, unknown> = {}) {
        return new Promise<T>((resolve, reject) => {
          const id = ++next;
          const timer = setTimeout(() => { pending.delete(id); reject(new Error('fixture command timeout')); }, 10_000);
          pending.set(id, {
            resolve: value => { clearTimeout(timer); resolve(value as T); },
            reject: error => { clearTimeout(timer); reject(error); },
          });
          child.stdin.write(JSON.stringify({ id, op, ...values }) + '\n');
        });
      },
    };
    try {
      const timer = setTimeout(() => readyReject(new Error('fixture startup timeout')), 30_000);
      const started = await ready.finally(() => clearTimeout(timer));
      readyComplete = true;
      app.origin = started.origin;
      expect(new URL(app.origin).hostname).toBe('127.0.0.1');
      await provide(app);
    } finally {
      if (child.exitCode === null) {
        try {
          if (readyComplete) {
            const result = await app.command<{ networkAttempts: number }>('stop');
            expect(result.networkAttempts).toBe(0);
          }
        } finally {
          child.stdin.end();
          if (!readyComplete) child.kill('SIGTERM');
          const grace = new AbortController();
          const stopped = await Promise.race([exited.then(() => true), delay(15_000, false, { signal: grace.signal })]);
          grace.abort();
          if (!stopped) {
            child.kill('SIGKILL');
            await exited;
            expect(stopped, 'fixture shutdown exceeded grace; own child terminated').toBe(true);
          }
        }
      }
      const code = await exited;
      if (readyComplete) expect(code).toBe(0);
      lines.close();
    }
  }, { scope: 'worker' }],
  appPage: async ({ page, app, identity }, provide) => {
    const observed = await sdk(page, identity.owner, app.origin);
    await provide(page);
    expect(observed.unexpected).toEqual([]);
    expect(observed.pageErrors).toEqual([]);
  },
  identity: async ({ app }, provide, info) => {
    const identity = await app.command<Identity>('seed', { language: info.project.name });
    await provide(identity);
    const snapshot = await app.command<Snapshot>('snapshot', { telegramId: identity.telegramId, invalidTelegramId: identity.invalidTelegramId });
    expect(snapshot.networkAttempts).toBe(0);
  },
});
export { expect };

interface SdkEvidence { executed: boolean; readyCalls: number }
const sdkRequests = new WeakMap<Page, { count: number }>();

// Called by the response body of the REAL SDK script request, never addInitScript.
function installSdk(initData: string) {
  const back = new Set<() => void>(), theme = new Set<() => void>();
  const evidence: SdkEvidence = { executed: true, readyCalls: 0 };
  Object.assign(window, { __wwSdkEvidence: evidence, Telegram: { WebApp: {
    initData, initDataUnsafe: { user: { language_code: 'ru' } }, colorScheme: 'light',
    ready() { evidence.readyCalls += 1; }, expand() {}, enableClosingConfirmation() {},
    onEvent(name: string, fn: () => void) { if (name === 'themeChanged') theme.add(fn); },
    offEvent(name: string, fn: () => void) { if (name === 'themeChanged') theme.delete(fn); },
    BackButton: { show() {}, hide() {}, onClick(fn: () => void) { back.add(fn); }, offClick(fn: () => void) { back.delete(fn); } },
    MainButton: { hide() {} }, HapticFeedback: { notificationOccurred() {}, impactOccurred() {} },
  } } });
}

export async function assertSdkBoot(page: Page, timeout = 10_000) {
  await expect.poll(() => sdkRequests.get(page)?.count ?? 0,
    { timeout, message: 'sdk_script_not_requested' }).toBeGreaterThan(0);
  await expect.poll(() => page.evaluate(() => (window as Window & { __wwSdkEvidence?: SdkEvidence }).__wwSdkEvidence?.executed ?? false),
    { timeout, message: 'sdk_script_not_executed' }).toBe(true);
  await expect.poll(() => page.evaluate(() => (window as Window & { __wwSdkEvidence?: SdkEvidence }).__wwSdkEvidence?.readyCalls ?? 0),
    { timeout, message: 'sdk_ready_not_called' }).toBeGreaterThan(0);
}

export async function sdk(page: Page, signed: string, origin: string) {
  const unexpected: string[] = [];
  const pageErrors: string[] = [];
  const requested = { count: 0 };
  sdkRequests.set(page, requested);
  page.on('pageerror', error => pageErrors.push(error.name));
  await page.context().route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.href === 'https://telegram.org/js/telegram-web-app.js') {
      requested.count += 1;
      await route.fulfill({ contentType: 'application/javascript',
        body: `(${installSdk.toString()})(${JSON.stringify(signed)});` });
    } else if (url.origin === origin) await route.continue();
    else { unexpected.push(url.origin); await route.abort(); }
  });
  return { unexpected, pageErrors };
}

import { createServer } from 'node:http';
import { promisify } from 'node:util';
import { execFile } from 'node:child_process';
import { withBrowserServer, runTests } from './browser-server.mjs';
import { chromium } from 'playwright-core';

async function smoke({ endpoint, signal }) {
  const server = createServer((_request, response) => {
    response.writeHead(200, { 'Content-Type': 'text/html' });
    response.end('<!doctype html><h1>Owned browser loopback proof</h1>');
  });
  server.listen(0, '127.0.0.1');
  await new Promise(resolve => server.once('listening', resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  let browser;
  try {
    browser = await chromium.connect(endpoint, { timeout: 10_000, exposeNetwork: '<loopback>', headers: { Host: '127.0.0.1:3000' } });
    const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const unexpected = [];
    await context.route('**/*', async route => {
      if (new URL(route.request().url()).origin === origin) await route.continue();
      else { unexpected.push('external_request'); await route.abort(); }
    });
    const page = await context.newPage();
    const response = await page.goto(origin, { timeout: 15_000 });
    await page.getByRole('heading', { name: 'Owned browser loopback proof', exact: true }).waitFor({ timeout: 10_000 });
    const png = await page.screenshot({ timeout: 10_000 });
    if (signal.aborted || response.status() !== 200 || unexpected.length ||
        !png.subarray(0, 8).equals(Buffer.from('89504e470d0a1a0a', 'hex'))) throw new Error('browser_smoke_failed');
    console.log(`Browser smoke SUCCESS: Chromium${browser.version()}, host=${process.env.RUNNER_NAME || 'local'}, HTTP200/mobile/PNG/loopback`);
  } finally {
    try { if (browser) await browser.close(); }
    finally { await new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve())); }
  }
}

try {
  if (process.argv.slice(2).some(arg => !['--smoke', '--smoke-cancel-control'].includes(arg))) throw new Error('unknown_browser_mode');
  if (process.argv.includes('--smoke-cancel-control')) {
    await withBrowserServer(async value => {
      await smoke(value);
      // Actual delivery barrier, no replacement of the original signal handler.
      let timer;
      const delivered = new Promise((resolve, reject) => {
        value.signal.addEventListener('abort', resolve, { once: true });
        timer = setTimeout(() => reject(new Error('controlled_signal_not_delivered')), 5000);
      });
      process.kill(process.pid, 'SIGTERM');
      await delivered.finally(() => clearTimeout(timer));
      console.log('Browser controlled SIGTERM delivered before cleanup');
      // Return normally: only the controller's real cancellation guard may fail.
    });
  } else if (process.argv.includes('--smoke')) await withBrowserServer(smoke);
  else {
    // Same E2E type check before heavy image work; the normal native command stays available.
    await promisify(execFile)(process.execPath, ['node_modules/typescript/bin/tsc', '-p', 'tsconfig.e2e.json'], { timeout: 30_000 });
    await withBrowserServer(runTests);
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}

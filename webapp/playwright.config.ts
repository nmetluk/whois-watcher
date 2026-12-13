import { defineConfig } from '@playwright/test';

const endpoint = process.env.WW_E2E_WS_ENDPOINT;
if (endpoint) {
  const url = new URL(endpoint);
  if (url.protocol !== 'ws:' || url.hostname !== '127.0.0.1' || !url.port ||
      url.username || url.password || url.search || url.hash ||
      !/^\/[a-f0-9]{64}$/.test(url.pathname)) throw new Error('invalid_private_browser_endpoint');
}

export default defineConfig({
  testDir: './e2e', testMatch: '**/*.e2e.ts', workers: 1, retries: 0,
  timeout: 45_000, expect: { timeout: 10_000 },
  reporter: [['list']], outputDir: './test-results',
  use: { connectOptions: endpoint ? { wsEndpoint: endpoint, exposeNetwork: '<loopback>', headers: { Host: '127.0.0.1:3000' } } : undefined,
    browserName: 'chromium', viewport: { width: 390, height: 844 },
    isMobile: true, hasTouch: true, trace: 'off', video: 'off', screenshot: 'only-on-failure' },
  projects: [{ name: 'ru', use: { locale: 'ru-RU' } }, { name: 'en', use: { locale: 'en-US' } }],
});

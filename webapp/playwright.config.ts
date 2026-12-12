import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e', testMatch: '**/*.e2e.ts', workers: 1, retries: 0,
  timeout: 45_000, expect: { timeout: 10_000 },
  reporter: [['list']], outputDir: './test-results',
  use: { browserName: 'chromium', viewport: { width: 390, height: 844 },
    isMobile: true, hasTouch: true, trace: 'off', video: 'off', screenshot: 'only-on-failure' },
  projects: [{ name: 'ru', use: { locale: 'ru-RU' } }, { name: 'en', use: { locale: 'en-US' } }],
});

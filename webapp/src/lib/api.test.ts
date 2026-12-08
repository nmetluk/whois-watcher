import { afterEach, expect, it, vi } from 'vitest';
import { addDomain } from './api';

afterEach(() => vi.unstubAllGlobals());

it('sends a real POST with Telegram auth and validates the normalized response', async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: true, domain: 'example.com', status: 'added_pending' }), { status: 201 }));
  vi.stubGlobal('fetch', fetcher);
  vi.stubGlobal('Telegram', { WebApp: { initData: 'synthetic-test-data' } });
  const result = await addDomain('EXAMPLE.COM');
  expect(result.domain).toBe('example.com');
  expect(fetcher).toHaveBeenCalledWith('/api/webapp/add', expect.objectContaining({
    method: 'POST', body: JSON.stringify({ domain: 'EXAMPLE.COM' }),
    headers: expect.objectContaining({ 'X-Telegram-Init-Data': 'synthetic-test-data' }),
  }));
});

it('does not treat an unknown HTTP 200 payload as success', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 })));
  await expect(addDomain('example.com')).rejects.toThrow('invalid_response');
});

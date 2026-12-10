import { beforeEach, expect, it, vi } from 'vitest';
import { bulkAction } from './api';

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn());
  vi.stubGlobal('Telegram', { WebApp: { initData: 'synthetic-init-data' } });
});
const result = (action: string, processed = 0) => ({ ok: true, action, processed, errors: [] });
const respond = (body: unknown, status = 200) => vi.mocked(fetch).mockResolvedValueOnce(
  new Response(new TextEncoder().encode(JSON.stringify(body)), { status, headers: { 'Content-Type': 'application/json' } }),
);
it('sends authenticated typed payloads and preserves actual zero/duplicates/empty', async () => {
  respond(result('delete'));
  expect(await bulkAction('delete', [1, 1, 2])).toEqual(result('delete'));
  expect(fetch).toHaveBeenLastCalledWith('/api/webapp/bulk', expect.objectContaining({
    body: JSON.stringify({ action: 'delete', ids: [1, 1, 2] }),
    headers: expect.objectContaining({ 'X-Telegram-Init-Data': 'synthetic-init-data' }),
  }));
  respond(result('add_to_group', 1));
  expect((await bulkAction('add_to_group', [1, 2], { group_id: 7 })).processed).toBe(1);
  expect(JSON.parse(vi.mocked(fetch).mock.calls[1][1]!.body as string)).toEqual({ action: 'add_to_group', ids: [1, 2], group_id: 7 });
  respond(result('add_to_group'));
  expect((await bulkAction('add_to_group', [], { group_id: 7 })).processed).toBe(0);
});
it('rejects malformed success bytes instead of inventing a count', async () => {
  for (const body of [null, [], {}, { ...result('delete'), ok: false }, result('add_to_group'), result('delete', -1), result('delete', 1.5), result('delete', 2), { ...result('delete'), processed: '0' }, { ...result('delete'), errors: ['leak'] }]) {
    respond(body);
    await expect(bulkAction('delete', [1, 1])).rejects.toThrow('invalid_response');
  }
  vi.mocked(fetch).mockResolvedValueOnce(new Response('not json', { status: 200 }));
  await expect(bulkAction('delete', [1])).rejects.toThrow();
});
it.each([[400, 'invalid_ids'], [413, 'batch_too_large'], [404, 'not_found'], [503, 'bulk_failed']])(
  'passes controlled %i to the existing error path', async (status, error) => {
    respond({ error }, status);
    await expect(bulkAction('delete', [1])).rejects.toMatchObject({ status, message: error });
  },
);
it('extra cannot overwrite action/ids, even from an untyped caller', async () => {
  // @ts-expect-error Deliberately malformed external caller boundary.
  await expect(bulkAction('delete', [1], { action: 'add_to_group', ids: [2] })).rejects.toThrow('invalid_payload');
  expect(fetch).not.toHaveBeenCalled();
});

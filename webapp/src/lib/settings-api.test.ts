import { afterEach, expect, it, vi } from 'vitest';
import { fetchSettings, updateSettings, fetchDomainSettings, updateDomainSettings } from './api';
import { userSettings, domainSettings } from '../test/settings';

afterEach(() => vi.unstubAllGlobals());
const response = (data: unknown) => new Response(JSON.stringify(data), { status: 200 });

it('uses matching user names and serializes hour zero without readonly data', async () => {
  const value = userSettings(); value.notifyHour = 0;
  const fetcher = vi.fn().mockResolvedValue(response(value));
  vi.stubGlobal('fetch', fetcher);
  vi.stubGlobal('Telegram', { WebApp: { initData: 'synthetic-settings-auth' } });
  expect((await updateSettings({ notifyHour: 0 })).notifyHour).toBe(0);
  expect(fetcher).toHaveBeenCalledWith('/api/webapp/settings', expect.objectContaining({ method: 'POST', body: '{"notifyHour":0}', headers: expect.objectContaining({ 'X-Telegram-Init-Data': 'synthetic-settings-auth' }) }));
});

it('keeps explicit false/null in the scoped PATCH JSON', async () => {
  const value = domainSettings(); value.settings.is_muted = false; value.settings.notify_days = null;
  const fetcher = vi.fn().mockResolvedValue(response(value));
  vi.stubGlobal('fetch', fetcher);
  const patch = { is_muted: false, notify_days: null, subdomain_check_interval_override: null };
  await updateDomainSettings(23, patch);
  expect(fetcher).toHaveBeenCalledWith('/api/webapp/domain/23/settings', expect.objectContaining({ method: 'PATCH', body: JSON.stringify(patch) }));
});

it.each([{ ok: true }, { ...userSettings(), notifyHour: '9' }, { ...userSettings(), profile: { name: 'fake' } }])('rejects malformed or legacy-only user settings', async value => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response(value)));
  await expect(fetchSettings()).rejects.toThrow('invalid_response');
});

it('rejects a string boolean rather than displaying a fake saved toggle', async () => {
  const value = domainSettings();
  const invalid = { ...value, settings: { ...value.settings, is_muted: 'false' } };
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response(invalid)));
  await expect(fetchDomainSettings(23)).rejects.toThrow('invalid_response');
});

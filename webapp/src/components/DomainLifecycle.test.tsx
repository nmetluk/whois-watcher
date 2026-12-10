import { afterEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { DomainSettingsPanel } from './DomainSettingsPanel';
import { DomainGroupsPanel } from './DomainGroupsPanel';
import { domainSettings } from '../test/settings';
import { setSavedLanguage } from '../locales';
import { messages as ru } from '../locales/ru';
import { messages as en } from '../locales/en';

const json = (value: unknown) => new Response(JSON.stringify(value));
function deferred() {
  let resolve!: (value: Response) => void, reject!: (reason: unknown) => void;
  const promise = new Promise<Response>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}
afterEach(() => vi.unstubAllGlobals());

it.each(['ru', 'en'] as const)('new domain settings own pending/draft/error while the old save fails (%s)', async language => {
  setSavedLanguage(language); const m = language === 'ru' ? ru : en;
  const oldSave = deferred();
  const fetcher = vi.fn(async (path: string, init: RequestInit) => {
    expect(new Headers(init.headers).get('X-Telegram-Init-Data')).toBe('synthetic');
    if (init.method === 'PATCH') return oldSave.promise;
    const id = path.includes('/23/') ? 23 : 24;
    const value = domainSettings();
    return json({ ...value, domainId: id, settings: { ...value.settings, is_muted: id === 23 } });
  });
  vi.stubGlobal('Telegram', { WebApp: { initData: 'synthetic', initDataUnsafe: { user: { language_code: language === 'ru' ? 'en' : 'ru' } } } });
  vi.stubGlobal('fetch', fetcher);
  const view = render(<DomainSettingsPanel domainId={23} />);
  fireEvent.click(await screen.findByLabelText(m.is_muted));
  fireEvent.click(screen.getByRole('button', { name: m.save }));
  await waitFor(() => expect(fetcher.mock.calls.some(([, init]) => init.method === 'PATCH')).toBe(true));
  view.rerender(<DomainSettingsPanel domainId={24} />);
  const current = await screen.findByLabelText<HTMLInputElement>(m.is_muted);
  expect(current.checked).toBe(false); expect(current.closest('fieldset')!.disabled).toBe(false);
  fireEvent.click(current); // New draft must survive the old request's completion.
  await act(async () => oldSave.reject(new Error('old save failed')));
  expect(screen.getByLabelText<HTMLInputElement>(m.is_muted).checked).toBe(true);
  expect(screen.queryByRole('alert')).toBeNull();
  expect(screen.queryByText(m.settingsSaved)).toBeNull();
});

it.each(['ru', 'en'] as const)('membership reload from an old identity cannot affect the new domain (%s)', async language => {
  setSavedLanguage(language); const m = language === 'ru' ? ru : en;
  const oldRead = deferred(); let oldReads = 0;
  const group = { id: 8, name: 'Actual group', kind: 'client', color: null, icon: null, count: 2 };
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit) => {
    if (path.endsWith('/groups') && init.method === 'POST') return json({ ok: true, domain_id: 23, group_id: 8, attached: true });
    if (path === '/api/webapp/groups') return json({ groups: [group] });
    if (path.endsWith('/23') && ++oldReads > 1) return oldRead.promise;
    return json({ id: path.endsWith('/23') ? 23 : 24, groups: path.endsWith('/23') ? [] : [8] });
  }));
  const view = render(<DomainGroupsPanel id={23} />);
  fireEvent.click(await screen.findByRole('checkbox'));
  await waitFor(() => expect(oldReads).toBe(2)); // The post-write reload is in flight.
  view.rerender(<DomainGroupsPanel id={24} />);
  const current = await screen.findByRole<HTMLInputElement>('checkbox');
  expect(current.checked).toBe(true); expect(current.disabled).toBe(false);
  await act(async () => oldRead.resolve(json({ id: 23, groups: [] })));
  expect(screen.getByRole<HTMLInputElement>('checkbox').checked).toBe(true);
  expect(screen.queryByRole('alert')).toBeNull();
  expect(screen.getByRole('heading', { name: m.groupMembership })).toBeTruthy();
});

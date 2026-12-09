import { beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import App from './App';
import { addDomain, fetchPortfolio, fetchSettings, updateSettings, type UserSettings } from './lib/api';
import { messages } from './locales/ru';
import { messages as en } from './locales/en';
import { userSettings } from './test/settings';

vi.mock('./lib/api', async importOriginal => ({
  ...await importOriginal<typeof import('./lib/api')>(),
  addDomain: vi.fn(),
  fetchPortfolio: vi.fn(),
  fetchSettings: vi.fn(),
  updateSettings: vi.fn(),
}));

beforeEach(() => {
  vi.stubGlobal('Telegram', undefined);
  vi.mocked(addDomain).mockReset();
  vi.mocked(fetchPortfolio).mockReset();
  vi.mocked(fetchSettings).mockReset().mockResolvedValue(userSettings());
  vi.mocked(updateSettings).mockReset().mockResolvedValue(userSettings());
});

it.each(['list', 'menu'] as const)('adds from %s and fetches the updated portfolio', async entry => {
  vi.mocked(fetchPortfolio)
    .mockResolvedValueOnce({ items: [], total: 0 })
    .mockResolvedValueOnce({ items: [{ id: 1, name: 'example.com', unicode: 'example.com', noData: true }], total: 1 });
  vi.mocked(addDomain).mockResolvedValue({ ok: true, domain: 'example.com', status: 'added_pending' });
  render(<App />);
  await screen.findByText('Доменов нет');
  if (entry === 'menu') {
    fireEvent.click(screen.getByRole('button', { name: /Ещё/ }));
    fireEvent.click(screen.getByText(messages.addDomainTitle));
  } else {
    fireEvent.click(screen.getByRole('button', { name: messages.addDomainTitle }));
  }
  fireEvent.change(screen.getByLabelText(messages.domainLabel), { target: { value: 'EXAMPLE.COM' } });
  fireEvent.click(screen.getByRole('button', { name: messages.addDomainTitle }));
  await screen.findByText('example.com');
  expect(addDomain).toHaveBeenCalledExactlyOnceWith('EXAMPLE.COM');
  await waitFor(() => expect(fetchPortfolio).toHaveBeenCalledTimes(2));
  expect(screen.queryByLabelText(messages.domainLabel)).toBeNull();
  expect(screen.getByRole('button', { name: /Домены/ }).className).toContain('active');
});


it('does not replace a confirmed language with a late startup settings response', async () => {
  let finishBootstrap!: (value: UserSettings) => void;
  let stored = userSettings();
  vi.mocked(fetchPortfolio).mockResolvedValue({ items: [], total: 0 });
  vi.mocked(fetchSettings)
    .mockImplementationOnce(() => new Promise(resolve => { finishBootstrap = resolve; }))
    .mockImplementation(async () => structuredClone(stored));
  vi.mocked(updateSettings).mockImplementation(async patch => { stored = { ...stored, ...patch }; return structuredClone(stored); });
  render(<App />);
  await screen.findByText('Доменов нет');
  fireEvent.click(screen.getByRole('button', { name: messages.tabMore }));
  fireEvent.click(screen.getByRole('button', { name: new RegExp(messages.settingsTitle) }));
  fireEvent.change(await screen.findByLabelText(messages.languageLabel), { target: { value: 'en' } });
  fireEvent.click(screen.getByRole('button', { name: messages.save }));
  await screen.findByText(en.settingsSaved);
  await act(async () => { finishBootstrap(userSettings()); });
  expect(screen.getByLabelText<HTMLSelectElement>(en.languageLabel).value).toBe('en');
  expect(screen.getByRole('button', { name: en.back })).toBeTruthy();
});

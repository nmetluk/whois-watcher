import { beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { SettingsScreen } from './SettingsScreen';
import { MoreScreen } from './MoreScreen';
import { AddScreen } from './AddScreen';
import { fetchSettings, updateSettings, type UserSettings } from '../lib/api';
import { userSettings } from '../test/settings';
import { setSavedLanguage } from '../locales';
import { messages as ru } from '../locales/ru';
import { messages as en } from '../locales/en';

vi.mock('../lib/api', async importOriginal => ({ ...await importOriginal<typeof import('../lib/api')>(), fetchSettings: vi.fn(), updateSettings: vi.fn() }));
const fetchPrefs = vi.mocked(fetchSettings), update = vi.mocked(updateSettings);
let stored: UserSettings;
beforeEach(() => {
  stored = userSettings();
  fetchPrefs.mockReset().mockImplementation(async () => structuredClone(stored));
  update.mockReset().mockImplementation(async patch => { stored = { ...stored, ...patch }; return structuredClone(stored); });
  vi.stubGlobal('Telegram', { WebApp: { initDataUnsafe: { user: { language_code: 'en' } } } });
});

it('loads persisted language over device, sends only changes, then reloads actual values', async () => {
  const view = render(<SettingsScreen />);
  expect(screen.getByRole('status').textContent).toBe(en.loading);
  const zone = await screen.findByLabelText<HTMLInputElement>(ru.timezoneLabel);
  expect(screen.getByLabelText<HTMLInputElement>(ru.notifyHourLabel).value).toBe('9');
  expect(update).not.toHaveBeenCalled();
  fireEvent.change(zone, { target: { value: 'Europe/Moscow' } });
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaved);
  expect(update).toHaveBeenCalledExactlyOnceWith({ timezone: 'Europe/Moscow' });
  expect(fetchPrefs).toHaveBeenCalledTimes(2);
  view.unmount();
  render(<SettingsScreen />);
  expect((await screen.findByLabelText<HTMLInputElement>(ru.timezoneLabel)).value).toBe('Europe/Moscow');
});

it('saves WHOIS/SSL days, hour zero and interval, and confirms selected language', async () => {
  const view = render(<SettingsScreen />);
  await screen.findByLabelText(ru.languageLabel);
  for (const [label, value] of [[ru.notifyHourLabel, '0'], [ru.whoisDaysLabel, '7, 1'], [ru.sslDaysLabel, '3, 1'], [ru.intervalLabel, '12']]) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
  fireEvent.change(screen.getByLabelText(ru.languageLabel), { target: { value: 'en' } });
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(en.settingsSaved);
  expect(update).toHaveBeenCalledWith({ language: 'en', notifyHour: 0, notifyDays: [7, 1], notifySslDays: [3, 1], subdomainIntervalDays: 12 });
  view.unmount();
  setSavedLanguage(null);
  vi.stubGlobal('Telegram', { WebApp: { initDataUnsafe: { user: { language_code: 'ru' } } } });
  render(<SettingsScreen />);
  expect((await screen.findByLabelText<HTMLSelectElement>(en.languageLabel)).value).toBe('en');
  render(<AddScreen onAdded={vi.fn()} toast={vi.fn()} />);
  expect(screen.getByLabelText(en.domainLabel)).toBeTruthy();
});

it('does not send defaults on load failure and retries', async () => {
  fetchPrefs.mockRejectedValueOnce(new Error('offline'));
  render(<SettingsScreen />);
  expect((await screen.findByRole('alert')).textContent).toBe(en.settingsLoadFailed);
  expect(screen.queryByLabelText(en.timezoneLabel)).toBeNull();
  expect(update).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: en.retry }));
  await screen.findByLabelText(ru.timezoneLabel);
});

it('keeps unsaved input on save failure and offers a real retry', async () => {
  update.mockRejectedValueOnce(new Error('offline'));
  render(<SettingsScreen />);
  fireEvent.change(await screen.findByLabelText(ru.timezoneLabel), { target: { value: 'Europe/Moscow' } });
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaveFailed);
  expect(screen.queryByText(ru.settingsSaved)).toBeNull();
  expect(screen.getByLabelText<HTMLInputElement>(ru.timezoneLabel).value).toBe('Europe/Moscow');
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaved);
  expect(stored.timezone).toBe('Europe/Moscow');
});

it('requires confirmation read after a successful write', async () => {
  render(<SettingsScreen />);
  fireEvent.change(await screen.findByLabelText(ru.timezoneLabel), { target: { value: 'Europe/Moscow' } });
  fetchPrefs.mockRejectedValueOnce(new Error('read unavailable'));
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaveFailed);
  expect(screen.queryByText(ru.settingsSaved)).toBeNull();
});

it('blocks repeat submit while pending', async () => {
  let finish!: (value: UserSettings) => void;
  update.mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  render(<SettingsScreen />);
  const zone = await screen.findByLabelText(ru.timezoneLabel);
  fireEvent.change(zone, { target: { value: 'Europe/Moscow' } });
  const form = zone.closest('form')!;
  fireEvent.submit(form); fireEvent.submit(form);
  expect(update).toHaveBeenCalledTimes(1);
  expect(screen.getByRole('button', { name: ru.saving }).closest('fieldset')!.disabled).toBe(true);
  await act(async () => { stored.timezone = 'Europe/Moscow'; finish(stored); });
  await screen.findByText(ru.settingsSaved);
});

it('shows actual profile/counts and no fabricated fallback on retry failure', async () => {
  const view = render(<MoreScreen go={vi.fn()} toast={vi.fn()} theme="light" setTheme={vi.fn()} />);
  await screen.findByText('Actual Owner');
  expect(screen.getByText('@owner')).toBeTruthy();
  expect(screen.getByText(`${ru.domainsCountLabel}: 1234`)).toBeTruthy();
  expect(screen.getByText(`${ru.wishlistCountLabel}: 456`)).toBeTruthy();
  view.unmount();
  fetchPrefs.mockRejectedValueOnce(new Error('offline'));
  render(<MoreScreen go={vi.fn()} toast={vi.fn()} theme="light" setTheme={vi.fn()} />);
  await screen.findByRole('alert');
  expect(screen.queryByText('@user')).toBeNull();
  expect(screen.queryByText(`${ru.domainsCountLabel}: 0`)).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: ru.retry }));
  await screen.findByText('Actual Owner');
});

it('does not invent a name/username when those profile fields are absent', async () => {
  stored.profile.firstName = stored.profile.lastName = stored.profile.username = null;
  render(<MoreScreen go={vi.fn()} toast={vi.fn()} theme="light" setTheme={vi.fn()} />);
  await screen.findByText(`${ru.domainsCountLabel}: 1234`);
  expect(screen.queryByText(/@/)).toBeNull();
});

it('rejects invalid client days before sending any patch', async () => {
  render(<SettingsScreen />);
  const days = await screen.findByLabelText(ru.whoisDaysLabel);
  fireEvent.change(days, { target: { value: '1, 0' } });
  fireEvent.submit(days.closest('form')!);
  await screen.findByText(ru.invalidSettings);
  expect(update).not.toHaveBeenCalled();
});

it('shows server validation as a field error while preserving the timezone', async () => {
  update.mockRejectedValueOnce(new Error('invalid_settings'));
  render(<SettingsScreen />);
  fireEvent.change(await screen.findByLabelText(ru.timezoneLabel), { target: { value: 'Bad/Zone' } });
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.invalidSettings);
  expect(screen.getByLabelText<HTMLInputElement>(ru.timezoneLabel).value).toBe('Bad/Zone');
  expect(screen.queryByText(ru.settingsSaved)).toBeNull();
});

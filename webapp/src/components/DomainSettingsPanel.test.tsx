import { beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { DomainSettingsPanel } from './DomainSettingsPanel';
import { fetchDomainSettings, updateDomainSettings, type DomainSettings } from '../lib/api';
import { DOMAIN_BOOLEAN_FIELDS } from '../lib/settings-contract';
import { domainSettings } from '../test/settings';
import { setSavedLanguage } from '../locales';
import { messages as ru } from '../locales/ru';
import { messages as en } from '../locales/en';

vi.mock('../lib/api', async importOriginal => ({ ...await importOriginal<typeof import('../lib/api')>(), fetchDomainSettings: vi.fn(), updateDomainSettings: vi.fn() }));
const fetchPrefs = vi.mocked(fetchDomainSettings), update = vi.mocked(updateDomainSettings);
let stored: DomainSettings;
function recompute() {
  stored.effective = { notify_days: stored.settings.notify_days ?? [30, 7, 1], notify_ssl_days: stored.settings.notify_ssl_days_override ?? [14, 7, 3, 1], subdomain_check_interval_days: stored.settings.subdomain_check_interval_override ?? 7 };
}
beforeEach(() => {
  setSavedLanguage('ru');
  vi.stubGlobal('Telegram', { WebApp: { initDataUnsafe: { user: { language_code: 'en' } } } });
  stored = domainSettings();
  fetchPrefs.mockReset().mockImplementation(async () => structuredClone(stored));
  update.mockReset().mockImplementation(async (_id, patch) => { Object.assign(stored.settings, patch); recompute(); return structuredClone(stored); });
});

it.each(DOMAIN_BOOLEAN_FIELDS)('shows and persists the actual %s toggle without sending unrelated flags', async field => {
  const view = render(<DomainSettingsPanel domainId={23} />);
  fireEvent.click(await screen.findByLabelText(ru[field]));
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaved);
  expect(update).toHaveBeenCalledExactlyOnceWith(23, { [field]: false });
  expect(fetchPrefs).toHaveBeenCalledTimes(2);
  view.unmount();
  render(<DomainSettingsPanel domainId={23} />);
  expect((await screen.findByLabelText<HTMLInputElement>(ru[field])).checked).toBe(false);
});

it.each([
  ['notify_days', ru.whoisDaysLabel], ['subdomain_check_interval_override', ru.intervalLabel],
] as const)('resets %s explicitly to null and reads the inherited value back', async (field, label) => {
  render(<DomainSettingsPanel domainId={23} />);
  const inherit = await screen.findByLabelText(`${ru.inherited}: ${label}`);
  expect((inherit as HTMLInputElement).checked).toBe(false);
  fireEvent.click(inherit);
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaved);
  expect(update).toHaveBeenCalledExactlyOnceWith(23, { [field]: null });
  expect(screen.getByLabelText<HTMLInputElement>(label).disabled).toBe(true);
  expect(stored.settings[field]).toBeNull();
});

it('sets SSL override and resets it to the user default', async () => {
  render(<DomainSettingsPanel domainId={23} />);
  const inherit = await screen.findByLabelText<HTMLInputElement>(`${ru.inherited}: ${ru.sslDaysLabel}`);
  fireEvent.click(inherit);
  fireEvent.change(screen.getByLabelText(ru.sslDaysLabel), { target: { value: '10, 3' } });
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaved);
  expect(update).toHaveBeenLastCalledWith(23, { notify_ssl_days_override: [10, 3] });
  fireEvent.click(screen.getByLabelText(`${ru.inherited}: ${ru.sslDaysLabel}`));
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaved);
  expect(update).toHaveBeenLastCalledWith(23, { notify_ssl_days_override: null });
  expect(screen.getByLabelText<HTMLInputElement>(ru.sslDaysLabel).disabled).toBe(true);
});

it('does not render defaults on failed load and retries with the real settings', async () => {
  fetchPrefs.mockRejectedValueOnce(new Error('offline'));
  render(<DomainSettingsPanel domainId={23} />);
  await screen.findByText(ru.domainSettingsLoadFailed);
  expect(screen.queryByLabelText(ru.is_muted)).toBeNull();
  expect(update).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: ru.retry }));
  await screen.findByLabelText(ru.is_muted);
});

it('does not claim persistence after a failed patch and can retry', async () => {
  update.mockRejectedValueOnce(new Error('offline'));
  render(<DomainSettingsPanel domainId={23} />);
  fireEvent.click(await screen.findByLabelText(ru.is_muted));
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaveFailed);
  expect(stored.settings.is_muted).toBe(true);
  expect(screen.queryByText(ru.settingsSaved)).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaved);
  expect(stored.settings.is_muted).toBe(false);
  expect(stored.settings.notify_expiry).toBe(true);
});

it('requires a confirmation GET even when PATCH returned success', async () => {
  render(<DomainSettingsPanel domainId={23} />);
  fireEvent.click(await screen.findByLabelText(ru.is_muted));
  fetchPrefs.mockRejectedValueOnce(new Error('unconfirmed'));
  fireEvent.click(screen.getByRole('button', { name: ru.save }));
  await screen.findByText(ru.settingsSaveFailed);
  expect(screen.queryByText(ru.settingsSaved)).toBeNull();
});

it('blocks repeat submit while saving', async () => {
  let finish!: (value: DomainSettings) => void;
  update.mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  render(<DomainSettingsPanel domainId={23} />);
  const checkbox = await screen.findByLabelText(ru.is_muted);
  fireEvent.click(checkbox);
  fireEvent.submit(checkbox.closest('form')!); fireEvent.submit(checkbox.closest('form')!);
  expect(update).toHaveBeenCalledTimes(1);
  await act(async () => { stored.settings.is_muted = false; finish(stored); });
  await screen.findByText(ru.settingsSaved);
});

it('renders the saved English locale despite the Russian device language', async () => {
  setSavedLanguage('en');
  vi.stubGlobal('Telegram', { WebApp: { initDataUnsafe: { user: { language_code: 'ru' } } } });
  render(<DomainSettingsPanel domainId={23} />);
  await screen.findByLabelText(en.mute_ip_same_ns);
  expect(screen.getByRole('button', { name: en.save })).toBeTruthy();
});

it('rejects a noninteger interval without patching or losing the input', async () => {
  render(<DomainSettingsPanel domainId={23} />);
  const interval = await screen.findByLabelText<HTMLInputElement>(ru.intervalLabel);
  fireEvent.change(interval, { target: { value: '1.5' } });
  fireEvent.submit(interval.closest('form')!);
  await screen.findByText(ru.invalidSettings);
  expect(update).not.toHaveBeenCalled();
  expect(interval.value).toBe('1.5');
});

import { StrictMode } from 'react';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import App from './App';
import { messages as ru } from './locales/ru';
import { messages as en } from './locales/en';
import { portfolioWire, trackedItem } from './test/portfolio';
import { domainSettings, userSettings } from './test/settings';

function sdkDouble() {
  const themes = new Set<() => void>();
  const backs = new Set<() => void>();
  const sdk = {
    colorScheme: 'dark', initData: 'synthetic',
    onEvent(event: string, callback: () => void) { if (event === 'themeChanged') themes.add(callback); },
    offEvent(event: string, callback: () => void) { if (event === 'themeChanged') themes.delete(callback); },
    BackButton: {
      visible: false,
      show() { this.visible = true; },
      hide() { this.visible = false; },
      onClick(callback: () => void) { backs.add(callback); },
      offClick(callback: () => void) { backs.delete(callback); },
    },
  };
  return { sdk, themes, backs,
    theme(value: string) { sdk.colorScheme = value; for (const callback of [...themes]) callback(); },
    back() { for (const callback of [...backs]) callback(); },
  };
}

beforeEach(() => {
  vi.stubGlobal('Telegram', undefined);
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const path = new URL(String(input), 'http://localhost').pathname;
    if (path.endsWith('/settings')) return Response.json(userSettings());
    if (path.endsWith('/groups')) return Response.json({ groups: [] });
    if (path.endsWith('/portfolio')) return Response.json(portfolioWire());
    throw new Error(`unexpected request ${path}`);
  }));
});

it('owns exactly one theme subscription through StrictMode, unmount and remount', async () => {
  const double = sdkDouble();
  vi.stubGlobal('Telegram', { WebApp: double.sdk });
  const view = render(<StrictMode><App /></StrictMode>);
  await screen.findByText('Доменов нет');
  expect(double.themes.size).toBe(1);
  expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
  act(() => double.theme('light'));
  expect(document.documentElement.getAttribute('data-theme')).toBe('light');
  const stale = [...double.themes];
  view.unmount();
  expect(double.themes.size).toBe(0);
  act(() => { double.theme('dark'); stale.forEach(callback => callback()); });
  expect(document.documentElement.getAttribute('data-theme')).toBe('light');
  const next = render(<StrictMode><App /></StrictMode>);
  await screen.findByText('Доменов нет');
  expect(double.themes.size).toBe(1);
  expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
  next.unmount();
  expect(double.themes.size).toBe(0);
});

it.each([ru, en])('owns native BackButton across navigation and unmount ($tabDomains)', async messages => {
  const double = sdkDouble();
  vi.stubGlobal('Telegram', { WebApp: double.sdk });
  vi.mocked(fetch).mockImplementation(async (input: RequestInfo | URL) => {
    if (String(input).endsWith('/settings')) return Response.json({ ...userSettings(), language: messages === en ? 'en' : 'ru' });
    if (String(input).endsWith('/groups')) return Response.json({ groups: [] });
    return Response.json(portfolioWire());
  });
  const view = render(<StrictMode><App /></StrictMode>);
  await screen.findByRole('button', { name: messages.addDomainTitle });
  expect(double.backs.size).toBe(0);
  expect(double.sdk.BackButton.visible).toBe(false);
  for (let index = 0; index < 2; index++) {
    fireEvent.click(screen.getByRole('button', { name: messages.addDomainTitle }));
    expect(screen.getByLabelText(messages.domainLabel)).toBeTruthy();
    expect(double.backs.size).toBe(1);
    expect(double.sdk.BackButton.visible).toBe(true);
    act(() => double.back());
    await screen.findByRole('button', { name: messages.addDomainTitle });
    expect(double.backs.size).toBe(0);
    expect(double.sdk.BackButton.visible).toBe(false);
  }
  fireEvent.click(screen.getByRole('button', { name: messages.tabMore }));
  fireEvent.click(screen.getByText(messages.addDomainTitle));
  expect(double.backs.size).toBe(1);
  const stale = [...double.backs];
  view.unmount();
  expect(double.backs.size).toBe(0);
  expect(double.sdk.BackButton.visible).toBe(false);
  act(() => { double.back(); stale.forEach(callback => callback()); });
  expect(screen.queryByLabelText(messages.domainLabel)).toBeNull();
});

it.each([ru, en])('keeps domain/card/back/tab navigation while removing native callbacks ($tabDomains)', async messages => {
  const double = sdkDouble();
  const domain = trackedItem(23, { name: 'sdk.example.com', unicode: 'sdk.example.com' });
  vi.stubGlobal('Telegram', { WebApp: double.sdk });
  vi.mocked(fetch).mockImplementation(async (input: RequestInfo | URL) => {
    const path = new URL(String(input), 'http://localhost').pathname;
    if (path.endsWith('/domain/23/settings')) return Response.json(domainSettings());
    if (path.endsWith('/settings')) return Response.json({ ...userSettings(), language: messages === en ? 'en' : 'ru' });
    if (path.endsWith('/groups')) return Response.json({ groups: [] });
    if (path.endsWith('/domain/23')) return Response.json(domain);
    if (path.endsWith('/portfolio')) return Response.json(portfolioWire([domain]));
    throw new Error(`unexpected request ${path}`);
  });
  const view = render(<StrictMode><App /></StrictMode>);
  await screen.findByRole('button', { name: messages.addDomainTitle });
  fireEvent.click(await screen.findByText('sdk.example.com'));
  expect(screen.getByRole('button', { name: messages.back })).toBeTruthy();
  expect(double.backs.size).toBe(1);
  const old = [...double.backs];
  act(() => double.back());
  await screen.findByRole('button', { name: messages.addDomainTitle });
  expect(double.backs.size).toBe(0);
  fireEvent.click(screen.getByRole('button', { name: messages.tabMore }));
  expect(screen.getByRole('button', { name: messages.tabMore }).className).toContain('active');
  act(() => old.forEach(callback => callback()));
  expect(screen.getByRole('button', { name: messages.tabMore }).className).toContain('active');
  expect(double.sdk.BackButton.visible).toBe(false);
  view.unmount();
  expect(double.themes.size).toBe(0); expect(double.backs.size).toBe(0);
});

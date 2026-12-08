import { beforeEach, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import App from './App';
import { addDomain, fetchPortfolio, fetchSettings } from './lib/api';
import { messages } from './locales/ru';

vi.mock('./lib/api', async importOriginal => ({
  ...await importOriginal<typeof import('./lib/api')>(),
  addDomain: vi.fn(),
  fetchPortfolio: vi.fn(),
  fetchSettings: vi.fn(),
}));

beforeEach(() => {
  vi.stubGlobal('Telegram', undefined);
  vi.mocked(addDomain).mockReset();
  vi.mocked(fetchPortfolio).mockReset();
  vi.mocked(fetchSettings).mockResolvedValue({ name: 'Test', handle: '@test' });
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

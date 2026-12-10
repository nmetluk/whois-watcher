import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { AddScreen } from './AddScreen';
import { setSavedLanguage } from '../locales';
import { addDomain } from '../lib/api';
import { messages } from '../locales/ru';
import type { AddDomainResponse } from '../lib/api';

vi.mock('../lib/api', () => ({ addDomain: vi.fn() }));
const add = vi.mocked(addDomain);

beforeEach(() => {
  add.mockReset();
  vi.stubGlobal('Telegram', undefined);
});

function form() {
  const onAdded = vi.fn();
  const toast = vi.fn();
  const rendered = render(<AddScreen onAdded={onAdded} toast={toast} />);
  const input = screen.getByLabelText<HTMLInputElement>(messages.domainLabel);
  const button = screen.getByRole<HTMLButtonElement>('button', { name: messages.addDomainTitle });
  return { onAdded, toast, input, button, unmount: rendered.unmount, submit: () => fireEvent.submit(input.closest('form')!) };
}

describe('Add domain form', () => {
  it('does not send an empty domain', () => {
    const view = form();
    expect(view.button.disabled).toBe(true);
    view.submit();
    expect(add).not.toHaveBeenCalled();
  });

  it.each(['added', 'added_pending', 'already_tracked'] as const)('handles %s as a real success', async status => {
    add.mockResolvedValue({ ok: true, domain: 'example.com', status });
    const view = form();
    fireEvent.change(view.input, { target: { value: ' EXAMPLE.COM ' } });
    view.submit();
    await waitFor(() => expect(view.onAdded).toHaveBeenCalledOnce());
    expect(add).toHaveBeenCalledWith('EXAMPLE.COM');
    const template = status === 'added_pending' ? messages.domainAddedPending
      : status === 'already_tracked' ? messages.domainAlreadyTracked : messages.domainAdded;
    expect(view.toast).toHaveBeenCalledWith(template.replace('{domain}', 'example.com'), 'check_circle');
  });

  it('blocks duplicate submits while waiting for the server', async () => {
    let complete!: (result: AddDomainResponse) => void;
    add.mockImplementation(() => new Promise(resolve => { complete = resolve; }));
    const view = form();
    fireEvent.change(view.input, { target: { value: 'пример.рф' } });
    view.submit();
    view.submit();
    expect(add).toHaveBeenCalledOnce();
    expect(view.onAdded).not.toHaveBeenCalled();
    expect(view.input.disabled).toBe(true);
    expect(screen.getByRole<HTMLButtonElement>('button').disabled).toBe(true);
    complete({ ok: true, domain: 'xn--e1afmkfd.xn--p1ai', status: 'added_pending' });
    await waitFor(() => expect(view.onAdded).toHaveBeenCalledOnce());
  });

  it.each([
    ['invalid_domain', 400, messages.invalidDomain],
    ['limit_reached', 409, messages.domainLimitReached],
    ['queue_unavailable', 503, messages.queueUnavailable],
    ['unauthorized', 401, messages.telegramRequired],
    ['Failed to fetch', 0, messages.addDomainFailed],
  ])('keeps input on %s and allows retry', async (code, status, message) => {
    add.mockRejectedValueOnce(Object.assign(new Error(code), { status }));
    const view = form();
    fireEvent.change(view.input, { target: { value: 'example.com' } });
    view.submit();
    expect((await screen.findByRole('alert')).textContent).toBe(message);
    expect(view.input.value).toBe('example.com');
    expect(view.button.disabled).toBe(false);
    expect(view.onAdded).not.toHaveBeenCalled();
    expect(view.toast).not.toHaveBeenCalled();
    add.mockResolvedValueOnce({ ok: true, domain: 'example.com', status: 'added' });
    view.submit();
    await waitFor(() => expect(view.onAdded).toHaveBeenCalledOnce());
  });

  it('renders English when requested by the Telegram client', () => {
    vi.stubGlobal('Telegram', { WebApp: { initDataUnsafe: { user: { language_code: 'en' } } } });
    render(<AddScreen onAdded={vi.fn()} toast={vi.fn()} />);
    expect(screen.getByLabelText('Domain name')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Add domain' })).toBeTruthy();
  });

  it('does not navigate a user back after they leave the pending form', async () => {
    let complete!: (result: AddDomainResponse) => void;
    add.mockImplementation(() => new Promise(resolve => { complete = resolve; }));
    const view = form();
    fireEvent.change(view.input, { target: { value: 'example.com' } });
    view.submit();
    view.unmount();
    await act(async () => {
      complete({ ok: true, domain: 'example.com', status: 'added_pending' });
    });
    expect(view.onAdded).not.toHaveBeenCalled();
    expect(view.toast).not.toHaveBeenCalled();
  });
});

it('uses the confirmed saved language when it differs from the device', () => {
  vi.stubGlobal('Telegram', { WebApp: { initDataUnsafe: { user: { language_code: 'en' } } } });
  setSavedLanguage('ru');
  render(<AddScreen onAdded={vi.fn()} toast={vi.fn()} />);
  expect(screen.getByLabelText(messages.domainLabel)).toBeTruthy();
});
it.each(['ru','en'] as const)('keeps input on ambiguous commit in %s and only retries manually',async lang=>{
 const {ApiError}=await import('../lib/api-error');const {messages:en}=await import('../locales/en');
 setSavedLanguage(lang);const m=lang==='ru'?messages:en;
 add.mockRejectedValueOnce(new ApiError(503,'commit_unknown',null));
 const onAdded=vi.fn(),toast=vi.fn();render(<AddScreen onAdded={onAdded} toast={toast}/>);
 const input=screen.getByLabelText<HTMLInputElement>(m.domainLabel);fireEvent.change(input,{target:{value:'sub.example.com'}});
 fireEvent.click(screen.getByRole('button',{name:m.addDomainTitle}));
 expect((await screen.findByRole('alert')).textContent).toBe(m.commitUnknown);
 expect(input.value).toBe('sub.example.com');expect(onAdded).not.toHaveBeenCalled();expect(toast).not.toHaveBeenCalled();expect(add).toHaveBeenCalledTimes(1);
 add.mockResolvedValueOnce({ok:true,status:'already_tracked',domain:'sub.example.com'});
 fireEvent.click(screen.getByRole('button',{name:m.addDomainTitle}));await waitFor(()=>expect(onAdded).toHaveBeenCalledOnce());
});

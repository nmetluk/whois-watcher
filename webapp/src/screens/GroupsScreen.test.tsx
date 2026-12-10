import { portfolioPage } from '../test/portfolio';
import type { PortfolioPage } from '../lib/portfolio-contract';
import { beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { GroupsScreen } from './GroupsScreen';
import { DomainGroupsPanel } from '../components/DomainGroupsPanel';
import { ListScreen } from './ListScreen';
import { setSavedLanguage } from '../locales';
import { messages as ru } from '../locales/ru';
import { messages as en } from '../locales/en';
import { fetchDomain, fetchPortfolio } from '../lib/api';
import { createGroup, deleteGroup, fetchGroups, setMembership, updateGroup } from '../lib/groups';
import type { Group } from '../lib/groups';
vi.mock('../lib/groups', async original => ({ ...await original<typeof import('../lib/groups')>(), fetchGroups: vi.fn(), createGroup: vi.fn(), updateGroup: vi.fn(), deleteGroup: vi.fn(), setMembership: vi.fn() }));
vi.mock('../lib/api', async original => ({ ...await original<typeof import('../lib/api')>(), fetchDomain: vi.fn(), fetchPortfolio: vi.fn() }));
let stored: Group[], members: number[];
const first = (): Group => ({ id: 10, name: 'Client A', kind: 'client', color: 'a1', icon: 'label', count: 0 });
beforeEach(() => {
  vi.resetAllMocks(); stored = [first()]; members = [];
  vi.mocked(fetchGroups).mockImplementation(async () => structuredClone(stored));
  vi.mocked(createGroup).mockImplementation(async patch => { const g = { id: 11, color: null, icon: null, count: 0, ...patch }; stored.push(g); return structuredClone(g); });
  vi.mocked(updateGroup).mockImplementation(async (id, patch) => { const g = stored.find(g => g.id === id)!; Object.assign(g, patch); return structuredClone(g); });
  vi.mocked(deleteGroup).mockImplementation(async id => { stored = stored.filter(g => g.id !== id); });
  vi.mocked(fetchDomain).mockImplementation(async id => ({ id: Number(id), name: 'example.com', groups: [...members] }));
  vi.mocked(setMembership).mockImplementation(async (_id, gid, enabled) => { members = enabled ? [gid] : []; stored[0].count = enabled ? 1 : 0; });
  vi.mocked(fetchPortfolio).mockResolvedValue(portfolioPage());
});

it.each(['ru', 'en'] as const)('creates, renames, resets nullable fields and reloads in %s', async lang => {
  setSavedLanguage(lang); const m = lang === 'ru' ? ru : en;
  const view = render(<GroupsScreen onOpen={vi.fn()} />);
  expect(screen.getByRole('status').textContent).toBe(m.groupLoading);
  await screen.findByText('Client A');
  fireEvent.click(screen.getByRole('button', { name: m.groupCreate }));
  fireEvent.change(screen.getByLabelText(m.groupName), { target: { value: 'Personal' } });
  fireEvent.change(screen.getByLabelText(m.groupKind), { target: { value: 'personal' } });
  fireEvent.click(screen.getByRole('button', { name: m.groupSave }));
  await screen.findByText('Personal');
  expect(createGroup).toHaveBeenCalledWith({ name: 'Personal', kind: 'personal', color: null, icon: null });
  fireEvent.click(screen.getByRole('button', { name: m.groupEdit + ' Client A' }));
  fireEvent.change(screen.getByLabelText(m.groupName), { target: { value: 'Renamed' } });
  fireEvent.change(screen.getByLabelText(m.groupColor), { target: { value: '' } });
  fireEvent.change(screen.getByLabelText(m.groupIcon), { target: { value: '' } });
  fireEvent.click(screen.getByRole('button', { name: m.groupSave }));
  await screen.findByText('Renamed');
  expect(updateGroup).toHaveBeenCalledWith(10, { name: 'Renamed', color: null, icon: null });
  view.unmount(); render(<GroupsScreen onOpen={vi.fn()} />);
  await screen.findByText('Renamed'); expect(screen.getByText('Personal')).toBeTruthy();
});

it('requires confirmation and cancel never sends a delete', async () => {
  render(<GroupsScreen onOpen={vi.fn()} />); await screen.findByText('Client A');
  fireEvent.click(screen.getByRole('button', { name: ru.groupDelete + ' Client A' }));
  fireEvent.click(screen.getByRole('button', { name: ru.groupCancel }));
  expect(deleteGroup).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: ru.groupDelete + ' Client A' }));
  fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: ru.groupDelete }));
  await screen.findByText(ru.groupEmpty); expect(deleteGroup).toHaveBeenCalledExactlyOnceWith(10);
});

it('retries load and keeps a failed form available for retry', async () => {
  vi.mocked(fetchGroups).mockRejectedValueOnce(new Error());
  vi.mocked(createGroup).mockRejectedValueOnce(new Error());
  render(<GroupsScreen onOpen={vi.fn()} />);
  await screen.findByText(ru.groupError); fireEvent.click(screen.getByRole('button', { name: ru.groupRetry }));
  await screen.findByText('Client A'); fireEvent.click(screen.getByRole('button', { name: ru.groupCreate }));
  fireEvent.change(screen.getByLabelText(ru.groupName), { target: { value: 'Retry' } });
  fireEvent.click(screen.getByRole('button', { name: ru.groupSave }));
  await screen.findByText(ru.groupWriteError);
  expect(screen.getByLabelText<HTMLInputElement>(ru.groupName).value).toBe('Retry');
  fireEvent.click(screen.getByRole('button', { name: ru.groupSave })); await screen.findByText('Retry');
});

it('rejects empty names and blocks duplicate writes while pending', async () => {
  let finish!: (value: Group) => void;
  vi.mocked(createGroup).mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  render(<GroupsScreen onOpen={vi.fn()} />); await screen.findByText('Client A');
  fireEvent.click(screen.getByRole('button', { name: ru.groupCreate })); fireEvent.click(screen.getByRole('button', { name: ru.groupSave }));
  await screen.findByText(ru.groupNameError); expect(createGroup).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText(ru.groupName), { target: { value: 'Pending' } });
  fireEvent.click(screen.getByRole('button', { name: ru.groupSave }));
  expect(screen.getByRole<HTMLButtonElement>('button', { name: ru.groupPending }).matches(':disabled')).toBe(true);
  fireEvent.click(screen.getByRole('button', { name: ru.groupPending })); expect(createGroup).toHaveBeenCalledTimes(1);
  await act(async () => finish(first()));
});

it('uses a fallback for unknown legacy icons and preserves them unless reset', async () => {
  stored[0].icon = 'unknown_legacy';
  render(<GroupsScreen onOpen={vi.fn()} />); await screen.findByText('Client A');
  expect(screen.queryByText('unknown_legacy')).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: ru.groupEdit + ' Client A' }));
  expect(screen.getByLabelText<HTMLSelectElement>(ru.groupIcon).value).toBe('unknown_legacy');
  fireEvent.click(screen.getByRole('button', { name: ru.groupSave }));
  await waitFor(() => expect(updateGroup).toHaveBeenCalledWith(10, expect.objectContaining({icon:'unknown_legacy'})));
});

it('persists membership and counts through reload and detach', async () => {
  const view = render(<DomainGroupsPanel id={23} />);
  const checkbox = await screen.findByRole<HTMLInputElement>('checkbox'); expect(checkbox.checked).toBe(false);
  fireEvent.click(checkbox);
  await waitFor(() => expect(screen.getByRole<HTMLInputElement>('checkbox').checked).toBe(true));
  expect(setMembership).toHaveBeenCalledWith(23, 10, true);
  view.unmount(); render(<DomainGroupsPanel id={23} />);
  expect((await screen.findByRole<HTMLInputElement>('checkbox')).checked).toBe(true);
  fireEvent.click(screen.getByRole('checkbox'));
  await waitFor(() => expect(screen.getByRole<HTMLInputElement>('checkbox').checked).toBe(false));
  expect(stored[0].count).toBe(0); expect(setMembership).toHaveBeenLastCalledWith(23,10,false);
});

it('does not optimistically change membership after failure, supports retry', async () => {
  vi.mocked(setMembership).mockRejectedValueOnce(new Error());
  render(<DomainGroupsPanel id={23} />); fireEvent.click(await screen.findByRole('checkbox'));
  await screen.findByText(ru.groupWriteError); expect(screen.getByRole<HTMLInputElement>('checkbox').checked).toBe(false);
  fireEvent.click(screen.getByRole('checkbox')); await waitFor(() => expect(screen.getByRole<HTMLInputElement>('checkbox').checked).toBe(true));
});

it('ignores a stale group-filter response', async () => {
  let finish!: (result: PortfolioPage) => void;
  vi.mocked(fetchPortfolio).mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  const clear = vi.fn();
  const view = render(<ListScreen group={first()} onClearGroup={clear} onAdd={vi.fn()} onOpenDomain={vi.fn()} />);
  view.rerender(<ListScreen group={null} onClearGroup={clear} onAdd={vi.fn()} onOpenDomain={vi.fn()} />);
  await screen.findByText(ru.portfolioEmpty);
  await act(async () => finish(portfolioPage([],900)));
  expect(screen.queryByText(/900/)).toBeNull(); expect(clear).not.toHaveBeenCalled();
});

it('clears a deleted selected group on 404', async () => {
  vi.mocked(fetchPortfolio).mockRejectedValue(Object.assign(new Error(), {status:404}));
  const clear = vi.fn(); render(<ListScreen group={first()} onClearGroup={clear} onAdd={vi.fn()} onOpenDomain={vi.fn()} />);
  await waitFor(() => expect(clear).toHaveBeenCalledWith(true));
});

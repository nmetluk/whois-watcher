import { StrictMode } from 'react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import App from './App';
import { ListScreen } from './screens/ListScreen';
import { removeDomain } from './lib/api';
import { messages as ru } from './locales/ru';
import { messages as en } from './locales/en';
import { userSettings, domainSettings } from './test/settings';
import { portfolioFixtures, portfolioWire, requestFromUrl, trackedItem } from './test/portfolio';
import { statistics } from './test/reads';
import type { Group } from './lib/groups';

let language: 'ru' | 'en' = 'ru', total = 251, addedName = '';
let groups: Group[] = [];
let reply: (url: URL) => Promise<Response>;
const calls = vi.fn();
const json = (value: unknown, status = 200) => new Response(new TextEncoder().encode(JSON.stringify(value)), { status, headers: { 'Content-Type': 'application/json' } });
function normal(url: URL): Promise<Response> {
  const query = requestFromUrl(url), offset = query.offset ?? 0;
  if (query.filter === 'wish') return Promise.resolve(json(portfolioFixtures.wish_legacy.response));
  const items = offset >= total ? [] : [trackedItem(offset + 1, { ...(addedName ? { name: addedName, unicode: addedName } : {}), groups: query.group ? [query.group] : [] })];
  return Promise.resolve(json(portfolioWire(items, total, query)));
}
function deferred() { let resolve!: (value: Response) => void; const promise = new Promise<Response>(done => { resolve = done; }); return { promise, resolve }; }
beforeEach(() => {
  language = 'ru'; total = 251; groups = []; addedName = ''; calls.mockReset(); reply = normal;
  vi.stubGlobal('Telegram', { WebApp: { initData: 'synthetic-init-data', initDataUnsafe: { user: { language_code: 'en' } } } });
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit) => {
    calls(path, init); const url = new URL(path, 'https://local.example'), route = url.pathname;
    if (route === '/api/webapp/portfolio') return reply(url);
    if (route === '/api/webapp/settings') return json({ ...userSettings(), language, profile: { ...userSettings().profile, domainsCount: total } });
    if (route === '/api/webapp/groups') return json({ groups });
    if (route === '/api/webapp/dashboard') return json(statistics(total, 4));
    if (route === '/api/webapp/wishlist') return json(portfolioFixtures.wish_legacy.response);
    if (route === '/api/webapp/add') { addedName = (JSON.parse(init.body as string).domain as string).toLowerCase(); total++; return json({ ok: true, domain: addedName, status: 'added_pending' }, 201); }
    const match = route.match(/^\/api\/webapp\/domain\/(\d+)(\/settings)?$/);
    if (match) {
      const id = Number(match[1]);
      if (init.method === 'DELETE') { total--; return json({ ok: true, removed: id, domain: `page-${id}.com` }); }
      if (match[2]) return json({ ...domainSettings(), domainId: id });
      return json({ ...trackedItem(id), groups: groups.map(group => group.id), subdomains: [] });
    }
    return json({ error: 'not_found' }, 404);
  }));
});
afterEach(() => vi.unstubAllGlobals());
const portfolioCalls = () => calls.mock.calls.filter(([path]) => String(path).startsWith('/api/webapp/portfolio')).map(([path]) => new URL(String(path), 'https://local.example'));

it('rejects malformed200 at App fetch boundary instead of showing an empty portfolio', async () => {
  reply = async () => json({}); render(<App />);
  await screen.findByRole('alert'); await screen.findByText(ru.portfolioError);
  expect(screen.queryByText(ru.portfolioEmpty)).toBeNull();
  expect(screen.queryByText(ru.portfolioNoMatches)).toBeNull();
  expect(screen.queryByRole('navigation', { name: ru.portfolioPages })).toBeNull();
  expect(screen.queryByText('invalid_response')).toBeNull();
  reply = normal; fireEvent.click(screen.getByRole('button', { name: ru.groupRetry }));
  await screen.findByText('page-1.com'); expect(portfolioCalls()).toHaveLength(2);
});
it.each(['ru', 'en'] as const)('uses saved %s error/retry and accepts genuine empty without fake counts', async lang => {
  language = lang; const m = lang === 'ru' ? ru : en;
  vi.stubGlobal('Telegram', { WebApp: { initDataUnsafe: { user: { language_code: lang === 'ru' ? 'en' : 'ru' } } } });
  reply = async () => json({ items: [], total: 0, limit: 50, offset: 0 });
  render(<App />); await screen.findByText(m.portfolioError);
  expect(screen.queryByText(m.portfolioEmpty)).toBeNull();
  total = 0; reply = normal; fireEvent.click(screen.getByRole('button', { name: m.groupRetry }));
  await screen.findByText(m.portfolioEmpty);
  expect(screen.getByRole('navigation', { name: m.portfolioPages }).textContent).toContain('/ 0');
});
it.each([null, [], { items: null }, { items: [], total: '0' }, 'not json'])('shows a real error for malformed200 %j', async value => {
  reply = async () => value === 'not json' ? new Response('broken upstream', {status:200}) : json(value);
  render(<App />); await screen.findByText(ru.portfolioError);
  expect(screen.queryByText(ru.portfolioEmpty)).toBeNull(); expect(screen.queryByText(ru.portfolioNoMatches)).toBeNull();
});
it.each(['ru', 'en'] as const)('retains matching query/filter/sort/group/page/back/scroll through error and retry in %s', async lang => {
  language = lang; const m = lang === 'ru' ? ru : en;
  groups = [{ id: 11, name: 'Actual group', count: total, color: null, icon: null, kind: 'personal' }];
  render(<App />); await screen.findByText('page-1.com'); await screen.findByLabelText(m.portfolioSearch);
  for (const offset of [50,100,150,200]) { fireEvent.click(screen.getByRole('button',{name:m.portfolioNext})); await screen.findByText(`page-${offset+1}.com`); }
  expect(portfolioCalls().at(-1)!.searchParams.get('offset')).toBe('200');
  fireEvent.click(screen.getByRole('button', {name:m.tabMore}));
  fireEvent.click(screen.getByRole('button', {name:new RegExp(m.groupsLabel)}));
  fireEvent.click(await screen.findByRole('button', {name:m.groupOpen})); await screen.findByText('page-1.com');
  fireEvent.change(screen.getByLabelText(m.portfolioSearch), {target:{value:'needle'}});
  fireEvent.click(screen.getByRole('button', {name:m.portfolioFilters[2]}));
  fireEvent.change(screen.getByLabelText(m.portfolioSort), {target:{value:'health'}});
  await screen.findByText('page-1.com'); fireEvent.click(screen.getByRole('button', {name:m.portfolioNext})); await screen.findByText('page-51.com');
  const body = document.querySelector('.tg-body') as HTMLElement; body.scrollTop = 370;
  fireEvent.click(screen.getByText('page-51.com'));
  await waitFor(()=>expect(calls.mock.calls.some(([path])=>path==='/api/webapp/domain/51')).toBe(true));
  // The fake total would trigger past-last-page correction if used before validation.
  reply = async url => json({...portfolioWire([trackedItem(51)],1,requestFromUrl(url)),total:0});
  const before = portfolioCalls().length; fireEvent.click(screen.getByRole('button',{name:m.back}));
  await screen.findByText(m.portfolioError);
  expect(screen.getByLabelText<HTMLInputElement>(m.portfolioSearch).value).toBe('needle');
  expect(screen.getByLabelText<HTMLSelectElement>(m.portfolioSort).value).toBe('health');
  expect(screen.getByText('Actual group')).toBeTruthy();
  expect(screen.queryByText(m.portfolioNoMatches)).toBeNull();
  expect(screen.queryByText(m.groupCount+': 0')).toBeNull();
  expect(portfolioCalls().slice(before)).toHaveLength(1);
  const last = portfolioCalls().at(-1)!;
  expect(Object.fromEntries(last.searchParams)).toMatchObject({q:'needle',filter:'crit',sort:'health',group:'11',offset:'50',limit:'50'});
  reply = normal; fireEvent.click(screen.getByRole('button',{name:m.groupRetry})); await screen.findByText('page-51.com');
  await waitFor(()=>expect(body.scrollTop).toBe(370));
  expect(portfolioCalls().at(-1)!.search).toBe(last.search);
});
it('corrects the past-last page only after a validated response following removal', async()=>{
  total = 51; render(<App/>); await screen.findByText('page-1.com');
  fireEvent.click(screen.getByRole('button',{name:ru.portfolioNext})); await screen.findByText('page-51.com');
  fireEvent.click(screen.getByText('page-51.com')); await act(async()=>{ await removeDomain(51); });
  fireEvent.click(screen.getByRole('button',{name:ru.back})); await screen.findByText('page-1.com');
  expect(portfolioCalls().at(-1)!.searchParams.get('offset')).toBe('0');
  expect(screen.getByRole('button',{name:ru.portfolioNext}).hasAttribute('disabled')).toBe(true);
  expect(screen.getByRole('navigation',{name:ru.portfolioPages}).textContent).toContain('/ 50');
});
it('updates actual page counters after add and dashboard links use matching views', async()=>{
  total = 0; render(<App/>); await screen.findByText(ru.portfolioEmpty);
  fireEvent.click(screen.getByRole('button',{name:ru.addDomainTitle}));
  fireEvent.change(screen.getByLabelText(ru.domainLabel),{target:{value:'ADDED.EXAMPLE.COM'}});
  fireEvent.click(screen.getByRole('button',{name:ru.addDomainTitle})); await screen.findByText('added.example.com');
  expect(screen.getByRole('navigation',{name:ru.portfolioPages}).textContent).toContain('/ 1');
  fireEvent.click(screen.getByRole('button',{name:ru.tabDashboard}));
  fireEvent.click(await screen.findByRole('button',{name:ru.dashboardSSL+' 1'})); await screen.findByText('added.example.com');
  expect(portfolioCalls().at(-1)!.searchParams.get('filter')).toBe('ssl_near');
});
it('preserves DENIC unknown and routes negative Wishlist ids away from tracked settings/detail', async()=>{
  render(<App/>); await screen.findByText('page-1.com');
  fireEvent.click(screen.getByRole('button',{name:'Wishlist'})); await screen.findByText('denic.example.de');
  fireEvent.click(screen.getByText('denic.example.de')); await screen.findByRole('heading',{name:ru.wishTitle});
  expect(calls.mock.calls.some(([path])=>String(path).includes('/domain/-'))).toBe(false);
  expect(screen.queryByText(ru.wishFree)).toBeNull();
});
it('ignores late malformed and late successful payloads after a newer view', async()=>{
  const old=deferred(),older=deferred();
  reply=async url=>url.searchParams.get('q')==='old'?old.promise:url.searchParams.get('q')==='older'?older.promise:normal(url);
  render(<App/>);await screen.findByText('page-1.com');const search=screen.getByLabelText(ru.portfolioSearch);
  fireEvent.change(search,{target:{value:'old'}});fireEvent.change(search,{target:{value:'older'}});fireEvent.change(search,{target:{value:'new'}});
  await screen.findByText('page-1.com');
  await act(async()=>{old.resolve(json({}));older.resolve(json(portfolioWire([trackedItem(999)],1,{q:'older'})));});
  expect(screen.queryByText('page-999.com')).toBeNull();expect(screen.queryByRole('alert')).toBeNull();
});
it('does not call loaded/page/scroll callbacks after unmount or malformed payload', async()=>{
  const pending=deferred(),loaded=vi.fn(),changed=vi.fn();reply=async()=>pending.promise;
  const view=render(<ListScreen state={{query:'old',filter:'all',sort:'expiry',offset:50}} onStateChange={changed} onLoaded={loaded} onAdd={vi.fn()} onOpenDomain={vi.fn()}/>);
  view.unmount();await act(async()=>pending.resolve(json(portfolioWire([],0,{q:'old',offset:50}))));
  expect(loaded).not.toHaveBeenCalled();expect(changed).not.toHaveBeenCalled();
});

it('does not correct page or call loaded for a current malformed response', async()=>{
  const loaded=vi.fn(),changed=vi.fn();
  reply=async()=>json({...portfolioWire([trackedItem(51)],1,{offset:50}),total:0});
  render(<ListScreen state={{query:'',filter:'all',sort:'expiry',offset:50}} onStateChange={changed} onLoaded={loaded} onAdd={vi.fn()} onOpenDomain={vi.fn()}/>);
  await screen.findByText(en.portfolioError);
  expect(loaded).not.toHaveBeenCalled();expect(changed).not.toHaveBeenCalled();
});

it.each(['ru', 'en'] as const)('StrictMode discards the first request and keeps a retry after unmount (%s)', async lang => {
  language = lang; const m = lang === 'ru' ? ru : en;
  const first = deferred(), afterUnmount = deferred(); let requests = 0;
  reply = async url => ++requests === 1 ? first.promise : normal(url);
  const view = render(<StrictMode><App /></StrictMode>);
  await screen.findByText('page-1.com'); await screen.findByLabelText(m.portfolioSearch);
  await act(async () => first.resolve(json({}))); // Old malformed200 must never hide current data.
  expect(screen.queryByRole('alert')).toBeNull();
  reply = async () => json({}, 503);
  fireEvent.change(screen.getByLabelText(m.portfolioSearch), { target: { value: 'retained' } });
  await screen.findByText(m.portfolioError);
  expect(screen.getByLabelText<HTMLInputElement>(m.portfolioSearch).value).toBe('retained');
  reply = () => afterUnmount.promise;
  fireEvent.click(screen.getByRole('button', { name: m.groupRetry }));
  await screen.findByText(m.portfolioLoading);
  view.unmount();
  await act(async () => afterUnmount.resolve(json(portfolioWire([trackedItem(999)], 1, { q: 'retained' }))));
  reply = normal; render(<App />); await screen.findByText('page-1.com');
  expect(screen.queryByText('page-999.com')).toBeNull();
  expect(screen.queryByRole('alert')).toBeNull();
});

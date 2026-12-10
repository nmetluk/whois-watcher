import { portfolioPage, trackedItem, wishlistItem } from './test/portfolio';
vi.mock('./lib/wishlist', async original => ({...await original<typeof import('./lib/wishlist')>(),fetchWishlist:vi.fn(),addWish:vi.fn(),removeWish:vi.fn()}));
import { fetchGroups } from './lib/groups';
vi.mock('./lib/groups', async importOriginal => ({ ...await importOriginal<typeof import('./lib/groups')>(), fetchGroups: vi.fn(), setMembership: vi.fn() }));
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
  fetchDomain: vi.fn(),
  fetchDomainSettings: vi.fn(),
  fetchPortfolio: vi.fn(),
  fetchSettings: vi.fn(),
  updateSettings: vi.fn(),
}));

beforeEach(() => {
  vi.mocked(fetchGroups).mockReset().mockResolvedValue([]);
  vi.stubGlobal('Telegram', undefined);
  vi.mocked(addDomain).mockReset();
  vi.mocked(fetchPortfolio).mockReset();
  vi.mocked(fetchSettings).mockReset().mockResolvedValue(userSettings());
  vi.mocked(updateSettings).mockReset().mockResolvedValue(userSettings());
});

it.each(['list', 'menu'] as const)('adds from %s and fetches the updated portfolio', async entry => {
  vi.mocked(fetchPortfolio)
    .mockResolvedValueOnce(portfolioPage())
    .mockResolvedValueOnce(portfolioPage([trackedItem(1, {name:'example.com',unicode:'example.com'})]));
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
  vi.mocked(fetchPortfolio).mockResolvedValue(portfolioPage());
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

it('opens groups from the menu, filters portfolio and reloads membership in the card', async () => {
  const { fetchDomain, fetchDomainSettings } = await import('./lib/api');
  const { setMembership } = await import('./lib/groups');
  let member = true;
  const group = { id: 10, name: 'Portfolio group', kind: 'client' as const, color: 'a1', icon: 'label', count: 1 };
  vi.mocked(fetchGroups).mockImplementation(async () => [{...group, count:member ? 1 : 0}]);
  const domain = () => trackedItem(23, {name:'grouped.example', unicode:'grouped.example', groups:member ? [10] : []});
  vi.mocked(fetchPortfolio).mockImplementation(async params => portfolioPage(params?.group && !member ? [] : [domain()], params?.group && !member ? 0 : 1, params));
  vi.mocked(fetchDomain).mockImplementation(async () => domain());
  vi.mocked(fetchDomainSettings).mockRejectedValue(new Error());
  vi.mocked(setMembership).mockImplementation(async (_did, _gid, enabled) => { member = enabled; });
  render(<App />); await screen.findByText('grouped.example');
  fireEvent.click(screen.getByRole('button', {name:messages.tabMore}));
  fireEvent.click(screen.getByRole('button', {name:new RegExp(messages.groupsLabel)}));
  await screen.findByText('Portfolio group');
  fireEvent.click(screen.getByRole('button', {name:messages.groupOpen}));
  await waitFor(() => expect(fetchPortfolio).toHaveBeenLastCalledWith(expect.objectContaining({group:10})));
  fireEvent.click(await screen.findByText('grouped.example'));
  const checkbox = await screen.findByRole<HTMLInputElement>('checkbox'); expect(checkbox.checked).toBe(true);
  fireEvent.click(checkbox);
  await waitFor(() => expect(screen.getByRole<HTMLInputElement>('checkbox').checked).toBe(false));
  fireEvent.click(screen.getByRole('button', {name:messages.groupOpen+' Portfolio group'}));
  await screen.findByText(messages.portfolioNoMatches);
  expect(screen.getByRole('button', {name:messages.groupRemoveFilter})).toBeTruthy();
  fireEvent.click(screen.getByRole('button', {name:messages.groupRemoveFilter}));
  await screen.findByText('grouped.example');
  expect(fetchPortfolio).toHaveBeenLastCalledWith(expect.objectContaining({group:undefined}));
});

it('runs Wishlist from the menu, refreshes profile and never opens tracked APIs for a wish id', async () => {
  const {fetchWishlist,addWish,removeWish}=await import('./lib/wishlist');
  const {fetchDomain,fetchDomainSettings}=await import('./lib/api');
  vi.mocked(fetchDomain).mockReset();vi.mocked(fetchDomainSettings).mockReset();
  const stored: import('./lib/wishlist').Wish[]=[];
  vi.mocked(fetchWishlist).mockImplementation(async()=>({items:[...stored],total:stored.length,limit:50,offset:0}));
  vi.mocked(addWish).mockImplementation(async name=>{stored.push({...wishlistItem(-7,name,{registrableDomain:name,isSubdomain:false}),addedAt:"2026-12-10T12:00:00+00:00"});return{ok:true,domain:name,status:'added'};});
  vi.mocked(removeWish).mockImplementation(async name=>{stored.splice(0);return {ok:true,domain:name,removed:true};});
  vi.mocked(fetchSettings).mockImplementation(async()=>{const settings=userSettings();settings.profile.wishlistCount=stored.length;return settings;});
  vi.mocked(fetchPortfolio).mockImplementation(async params=>portfolioPage(params?.filter==='wish'?stored.map(w=>wishlistItem(w.id,w.name,w)):[],stored.length,params));
  render(<App/>);await screen.findByText(messages.portfolioEmpty);
  fireEvent.click(screen.getByRole('button',{name:messages.tabMore}));fireEvent.click(await screen.findByRole('button',{name:/Wishlist/}));
  await screen.findByText(messages.wishEmpty);fireEvent.change(screen.getByLabelText(messages.wishName),{target:{value:'wish.example.com'}});fireEvent.click(screen.getByRole('button',{name:messages.wishAdd}));
  await screen.findByRole('heading',{name:'wish.example.com'});fireEvent.click(screen.getByRole('button',{name:messages.back}));await screen.findByRole('button',{name:/Wishlist.*1/});
  fireEvent.click(screen.getByRole('button',{name:messages.tabDomains}));fireEvent.click(screen.getByRole('button',{name:'Wishlist'}));
  fireEvent.click(await screen.findByText('wish.example.com'));await screen.findByRole('heading',{name:'wish.example.com'});
  expect(fetchDomain).not.toHaveBeenCalled();expect(fetchDomainSettings).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:messages.wishDelete+' wish.example.com'}));
  const {within}=await import('@testing-library/react');fireEvent.click(within(screen.getByRole('dialog')).getByRole('button',{name:messages.wishDelete}));await screen.findByText(messages.wishEmpty);
});

it('imports a real File from the menu and downloads actual authenticated CSV bytes',async()=>{
 const {messages:m}=await import('./locales/ru');
 vi.stubGlobal('Telegram',{WebApp:{initData:'test-init-data'}});
 vi.mocked(fetchPortfolio).mockResolvedValue(portfolioPage());vi.mocked(fetchSettings).mockResolvedValue(userSettings());
 const create=vi.fn<(_blob: Blob) => string>(()=> 'blob:export');vi.stubGlobal('URL',Object.assign(URL,{createObjectURL:create,revokeObjectURL:vi.fn()}));
 const click=vi.spyOn(HTMLAnchorElement.prototype,'click').mockImplementation(()=>{});
 vi.stubGlobal('fetch',vi.fn(async(path,init)=>{
  expect(init.headers['X-Telegram-Init-Data']).toBe('test-init-data');
  if(path==='/api/webapp/import'){expect(init.body).toBeInstanceOf(FormData);expect(init.body.get('file').name).toBe('actual.csv');return new Response(JSON.stringify({ok:true,added:0,added_pending:1,already_tracked:0,limit_reached:0,invalid:0,duplicates_in_file:0,imported:1,total:1,errors:[]}));}
  if(path==='/api/webapp/export')return new Response('\ufeffdomain,note\nexample.com,note\n',{headers:{'Content-Type':'text/csv','Content-Disposition':'attachment; filename="domains_2026-12-09.csv"'}});
  throw new Error('unexpected path');
 }));
 render(<App/>);await screen.findByText(m.portfolioEmpty);fireEvent.click(screen.getByRole('button',{name:m.tabMore}));fireEvent.click(screen.getByRole('button',{name:new RegExp(m.transferTitle)}));
 fireEvent.change(screen.getByLabelText(m.transferFile),{target:{files:[new File(['example.com'],'actual.csv',{type:'text/csv'})]}});fireEvent.click(screen.getByRole('button',{name:m.transferImport}));await screen.findByRole('heading',{name:m.transferResult});
 fireEvent.click(screen.getByRole('button',{name:m.transferExport}));await screen.findByText(m.transferDownloadStarted);const blob=create.mock.calls[0][0] as unknown as Blob;expect(await blob.text()).toContain('example.com');expect(click).toHaveBeenCalledTimes(1);click.mockRestore();
});
it.each(['ru','en'] as const)('keeps App add view after commit_unknown in %s until explicit retry',async lang=>{
 const {ApiError}=await import('./lib/api-error');const m=lang==='ru'?messages:en;
 vi.mocked(fetchSettings).mockResolvedValue({...userSettings(),language:lang});
 vi.mocked(fetchPortfolio).mockResolvedValue(portfolioPage());
 vi.mocked(addDomain).mockRejectedValueOnce(new ApiError(503,'commit_unknown',null));
 render(<App/>);await screen.findByText(m.portfolioEmpty);
 fireEvent.click(screen.getByRole('button',{name:m.addDomainTitle}));
 const input=screen.getByLabelText<HTMLInputElement>(m.domainLabel);fireEvent.change(input,{target:{value:'sub.example.com'}});
 fireEvent.click(screen.getByRole('button',{name:m.addDomainTitle}));
 expect((await screen.findByRole('alert')).textContent).toBe(m.commitUnknown);expect(input.value).toBe('sub.example.com');
 expect(addDomain).toHaveBeenCalledTimes(1);expect(fetchPortfolio).toHaveBeenCalledTimes(1);
 vi.mocked(addDomain).mockResolvedValueOnce({ok:true,status:'already_tracked',domain:'sub.example.com'});
 fireEvent.click(screen.getByRole('button',{name:m.addDomainTitle}));await waitFor(()=>expect(fetchPortfolio).toHaveBeenCalledTimes(2));
});

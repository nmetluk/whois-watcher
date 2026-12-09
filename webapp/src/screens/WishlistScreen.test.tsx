import { beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, within } from '@testing-library/react';
import { WishlistScreen } from './WishlistScreen';
import { addWish, fetchWishlist, removeWish } from '../lib/wishlist';
import type { Wish } from '../lib/wishlist';
import { setSavedLanguage } from '../locales';
import { messages as ru } from '../locales/ru';
import { messages as en } from '../locales/en';
vi.mock('../lib/wishlist', async original => ({...await original<typeof import('../lib/wishlist')>(), addWish:vi.fn(),fetchWishlist:vi.fn(),removeWish:vi.fn()}));
let stored: Wish[];
const wish = (name='example.com',id=-1): Wish => ({id,name,unicode:name,registrableDomain:'example.com',isSubdomain:name!=='example.com',isWishlist:true,noData:true,isRegistered:null,registrar:null,expires:null,addedAt:'2026-12-09',lastCheck:null,lookupError:false});
beforeEach(() => {
  vi.resetAllMocks(); stored=[];
  vi.mocked(fetchWishlist).mockImplementation(async (offset=0,limit=50) => ({items:structuredClone(stored.slice(offset,offset+limit)),total:stored.length,limit,offset}));
  vi.mocked(addWish).mockImplementation(async name => { const duplicate=stored.some(w=>w.name===name); if(!duplicate) stored.unshift(wish(name)); return {ok:true,domain:name,status:duplicate?'already_wishlist':'added'}; });
  vi.mocked(removeWish).mockImplementation(async name => {stored=stored.filter(w=>w.name!==name);return {ok:true,domain:name,removed:true};});
});
it.each(['ru','en'] as const)('adds, persists, confirms duplicate, cancels and removes in %s', async lang => {
  setSavedLanguage(lang); const m=lang==='ru'?ru:en;
  const view=render(<WishlistScreen/>); await screen.findByText(m.wishEmpty);
  fireEvent.change(screen.getByLabelText(m.wishName),{target:{value:'sub.example.com'}}); fireEvent.click(screen.getByRole('button',{name:m.wishAdd}));
  await screen.findByText(m.wishAdded); await screen.findByRole('heading',{name:'sub.example.com'});
  expect(screen.getByText(new RegExp(m.wishParent))).toBeTruthy(); expect(screen.getByText(m.wishUnknown)).toBeTruthy();
  view.unmount(); render(<WishlistScreen/>); await screen.findByRole('heading',{name:'sub.example.com'});
  fireEvent.change(screen.getByLabelText(m.wishName),{target:{value:'sub.example.com'}}); fireEvent.click(screen.getByRole('button',{name:m.wishAdd}));
  await screen.findByText(m.wishDuplicate); expect(stored.length).toBe(1);
  fireEvent.click(await screen.findByRole('button',{name:m.wishDelete+' sub.example.com'})); fireEvent.click(screen.getByRole('button',{name:m.groupCancel})); expect(removeWish).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:m.wishDelete+' sub.example.com'})); fireEvent.click(within(screen.getByRole('dialog')).getByRole('button',{name:m.wishDelete}));
  await screen.findByText(m.wishEmpty); expect(removeWish).toHaveBeenCalledExactlyOnceWith('sub.example.com');
});
it.each([['limit_reached','wishLimit'],['queue_unavailable','wishQueue'],['invalid_domain','wishInvalid'],['auth','telegramRequired']] as const)('keeps form on %s and never claims success',async (code,key) => {
  vi.mocked(addWish).mockRejectedValue(Object.assign(new Error(code),{status:code==='auth'?401:503}));
  render(<WishlistScreen/>); await screen.findByText(ru.wishEmpty);
  fireEvent.change(screen.getByLabelText(ru.wishName),{target:{value:'example.com'}}); fireEvent.click(screen.getByRole('button',{name:ru.wishAdd}));
  await screen.findByText(ru[key]); expect(screen.getByLabelText<HTMLInputElement>(ru.wishName).value).toBe('example.com'); expect(screen.queryByText(ru.wishAdded)).toBeNull();
});
it('retries failed load and failed add',async () => {
  vi.mocked(fetchWishlist).mockRejectedValueOnce(new Error()); vi.mocked(addWish).mockRejectedValueOnce(new Error('failure'));
  render(<WishlistScreen/>); await screen.findByText(ru.wishLoadError); fireEvent.click(screen.getByRole('button',{name:ru.groupRetry})); await screen.findByText(ru.wishEmpty);
  fireEvent.change(screen.getByLabelText(ru.wishName),{target:{value:'example.com'}}); fireEvent.click(screen.getByRole('button',{name:ru.wishAdd}));
  await screen.findByText(ru.wishWriteError); fireEvent.click(screen.getByRole('button',{name:ru.wishAdd})); await screen.findByText(ru.wishAdded);
});
it('blocks duplicate pending writes',async () => {
  let finish!: (value:Awaited<ReturnType<typeof addWish>>) => void;
  vi.mocked(addWish).mockImplementation(()=>new Promise(resolve=>{finish=resolve;}));
  render(<WishlistScreen/>); await screen.findByText(ru.wishEmpty);
  fireEvent.change(screen.getByLabelText(ru.wishName),{target:{value:'example.com'}}); fireEvent.click(screen.getByRole('button',{name:ru.wishAdd}));
  const button=screen.getByRole('button',{name:ru.wishPending});expect(button.matches(':disabled')).toBe(true);fireEvent.click(button);expect(addWish).toHaveBeenCalledTimes(1);
  await act(async()=>finish({ok:true,domain:'example.com',status:'added'}));
});
it('keeps a failed delete confirmation for retry',async()=>{
  stored=[wish()];vi.mocked(removeWish).mockRejectedValueOnce(new Error());render(<WishlistScreen/>);
  fireEvent.click(await screen.findByRole('button',{name:ru.wishDelete+' example.com'}));fireEvent.click(within(screen.getByRole('dialog')).getByRole('button',{name:ru.wishDelete}));
  await screen.findByText(ru.wishWriteError);expect(stored.length).toBe(1);fireEvent.click(within(screen.getByRole('dialog')).getByRole('button',{name:ru.wishDelete}));await screen.findByText(ru.wishEmpty);
});
it('pages through more than 200 records with an exact total',async()=>{
  stored=Array.from({length:205},(_,i)=>wish(`wish-${i}.example`,-i-1));render(<WishlistScreen/>);await screen.findByRole('heading',{name:'wish-0.example'});
  expect(screen.getByText(ru.wishTotal+': 205')).toBeTruthy();
  for(const name of ['wish-50.example','wish-100.example','wish-150.example','wish-200.example']) {fireEvent.click(screen.getByRole('button',{name:ru.wishNext}));await screen.findByRole('heading',{name});}
  expect(fetchWishlist).toHaveBeenLastCalledWith(200);expect(screen.getByRole<HTMLButtonElement>('button',{name:ru.wishNext}).disabled).toBe(true);
});
it('does not let an old request update a remounted screen',async()=>{
  let finish!: (value:Awaited<ReturnType<typeof fetchWishlist>>)=>void;
  vi.mocked(fetchWishlist).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
  const view=render(<WishlistScreen/>);view.unmount();render(<WishlistScreen/>);await screen.findByText(ru.wishEmpty);
  await act(async()=>finish({items:[wish('stale.example')],total:1,limit:50,offset:0}));expect(screen.queryByText('stale.example')).toBeNull();
});

it.each(['ru', 'en'] as const)('keeps DENIC and successful-but-ambiguous cache unknown in %s', async lang => {
  setSavedLanguage(lang); const m = lang === 'ru' ? ru : en;
  // DTO contract from the parser→cache→both GET regression: a successful
  // response can describe a registered domain without expiry or registrar.
  stored = [
    {...wish('example.de', -1), registrableDomain:'example.de', isSubdomain:false, noData:false, isRegistered:null, lastCheck:'2026-12-09T01:00:00+00:00'},
    {...wish('ambiguous.example.com', -2), noData:false, isRegistered:null, lastCheck:'2026-12-09T01:00:00+00:00'},
  ];
  render(<WishlistScreen/>);
  await screen.findByRole('heading', {name:'example.de'});
  expect(screen.getAllByText(m.wishUnknown)).toHaveLength(2);
  expect(screen.queryByText(m.wishFree)).toBeNull();
  expect(screen.queryByText(m.wishRegistered)).toBeNull();
});

import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { setSavedLanguage } from './locales';
import { messages as ru } from './locales/ru';
import { messages as en } from './locales/en';
import { ListScreen } from './screens/ListScreen';
import { DashboardScreen } from './screens/DashboardScreen';
import { StatsScreen } from './screens/StatsScreen';
import { CalendarScreen } from './screens/CalendarScreen';
import { AlertsScreen } from './screens/AlertsScreen';
import { MoreScreen } from './screens/MoreScreen';
import { SettingsScreen } from './screens/SettingsScreen';
import { GroupsScreen } from './screens/GroupsScreen';
import { WishlistScreen } from './screens/WishlistScreen';
import { ImportScreen } from './screens/ImportScreen';
import { AddScreen } from './screens/AddScreen';
import { DomainScreen } from './screens/DomainScreen';
import { DomainSettingsPanel } from './components/DomainSettingsPanel';
import { DomainGroupsPanel } from './components/DomainGroupsPanel';
import { portfolioWire, requestFromUrl, trackedItem } from './test/portfolio';
import { userSettings, domainSettings } from './test/settings';
import { statistics, calendar, journal } from './test/reads';
import { initialListState } from './lib/portfolio';
import App from './App';
const noop=()=>{};
const json=(value:unknown,status=200,headers:Record<string,string>={})=>new Response(JSON.stringify(value),{status,headers});
const limited=(status=429)=>json({error:status===429?'rate_limited':'rate_limit_unavailable'},status,{'Retry-After':'7'});
let language:'ru'|'en'='ru';
let intercept:(url:URL,init:RequestInit)=>Response|Promise<Response>|undefined;
const calls=vi.fn();
const group={id:11,name:'Real group',kind:'personal',color:null,icon:null,count:1};
function normal(url:URL,init:RequestInit):Response {
 const path=url.pathname.replace('/api/webapp','');
 if(path==='/portfolio')return json(portfolioWire([],0,requestFromUrl(url)));
 if(path==='/groups')return json(init.method==='POST'?{ok:true,group}:{groups:[group]});
 if(path==='/settings')return json({...userSettings(),language});
 if(path==='/domain/23/settings')return json(domainSettings());
 if(path==='/domain/23')return json({...trackedItem(23),groups:[]});
 if(path==='/domain/23/groups')return json({ok:true,domain_id:23,group_id:11,attached:true});
 if(path==='/dashboard'||path==='/statistics')return json(statistics(0,0));
 if(path==='/calendar')return json(calendar(url.searchParams.get('month')!,url.searchParams.get('day'),Number(url.searchParams.get('offset'))));
 if(path==='/alerts')return json(journal('all',0));
 if(path==='/wishlist')return json(init.method==='POST'?{ok:true,status:'added',domain:'example.com'}:{items:[],total:0,limit:50,offset:0});
 if(path==='/add')return json({ok:true,status:'added_pending',domain:'example.com'});
 if(path==='/import')return json({ok:true,added:0,added_pending:1,already_tracked:0,limit_reached:0,invalid:0,duplicates_in_file:0,imported:1,total:1,errors:[]});
 if(path==='/export')return new Response('\ufeffdomain\r\nexample.com\r\n',{headers:{'Content-Type':'text/csv','Content-Disposition':'attachment; filename="domains_2026-12-10.csv"'}});
 return json({error:'not found'},404);
}
beforeEach(()=>{
 language='ru';setSavedLanguage('ru');calls.mockReset();intercept=()=>undefined;
 vi.stubGlobal('Telegram',{WebApp:{initData:'synthetic-init-data',initDataUnsafe:{user:{language_code:'en'}}}});
 vi.stubGlobal('fetch',vi.fn((path:string,init:RequestInit={})=>{const url=new URL(path,'https://local.example');calls(url.pathname,init,url.search);return Promise.resolve(intercept(url,init)??normal(url,init));}));
});
afterEach(()=>vi.unstubAllGlobals());
const reads=[
 {name:'portfolio',path:'/portfolio',view:()=> <ListScreen onOpenDomain={noop} onAdd={noop}/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.groupRetry:en.groupRetry})},
 {name:'dashboard',path:'/dashboard',view:()=> <DashboardScreen onOpenDomain={noop} goToListWithFilter={noop}/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.retry:en.retry})},
 {name:'statistics',path:'/statistics',view:()=> <StatsScreen/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.retry:en.retry})},
 {name:'calendar',path:'/calendar',view:()=> <CalendarScreen onOpenDomain={noop}/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.retry:en.retry})},
 {name:'alerts',path:'/alerts',view:()=> <AlertsScreen onOpenDomain={noop}/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.retry:en.retry})},
 {name:'profile',path:'/settings',view:()=> <MoreScreen go={noop} toast={noop} theme="light" setTheme={noop}/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.retry:en.retry})},
 {name:'settings',path:'/settings',view:()=> <SettingsScreen/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.retry:en.retry})},
 {name:'groups',path:'/groups',view:()=> <GroupsScreen onOpen={noop}/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.groupRetry:en.groupRetry})},
 {name:'wishlist',path:'/wishlist',view:()=> <WishlistScreen/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.groupRetry:en.groupRetry})},
 {name:'domain preferences',path:'/domain/23/settings',view:()=> <DomainSettingsPanel domainId={23}/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.retry:en.retry})},
 {name:'domain groups',path:'/groups',view:()=> <DomainGroupsPanel id={23}/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.groupRetry:en.groupRetry})},
 {name:'domain refresh',path:'/domain/23',view:()=> <DomainScreen d={trackedItem(23)} toast={noop}/>,retry:()=>screen.getByRole('button',{name:language==='ru'?ru.retry:en.retry})},
];
it.each(reads.flatMap(test=>(['ru','en'] as const).map(lang=>({...test,lang}))))('$name preserves localized rate failure and manual retry in $lang',async test=>{
 language=test.lang;setSavedLanguage(language);const m=language==='ru'?ru:en;
 intercept=url=>url.pathname==='/api/webapp'+test.path?limited(503):undefined;
 const view=render(test.view());
 expect((await screen.findAllByRole('alert')).some(node=>node.textContent?.includes(m.rateUnavailable)&&node.textContent.includes('7'))).toBe(true);
 const count=calls.mock.calls.filter(([p])=>p==='/api/webapp'+test.path).length;
 await act(async()=>{await Promise.resolve();});
 expect(calls.mock.calls.filter(([p])=>p==='/api/webapp'+test.path)).toHaveLength(count);
 intercept=()=>undefined;
 await act(async()=>{if(test.name==='domain refresh')screen.getAllByRole('button',{name:m.retry}).forEach(button=>fireEvent.click(button));else fireEvent.click(test.retry());});
 await waitFor(()=>expect(screen.queryAllByRole('alert').some(node=>node.textContent?.includes(m.rateUnavailable))).toBe(false));
 expect(calls.mock.calls.filter(([p])=>p==='/api/webapp'+test.path).length).toBeGreaterThan(count);
 view.unmount();
});
it.each(['ru','en'] as const)('add and Wishlist keep input and retry only by explicit submit in %s',async lang=>{
 language=lang;setSavedLanguage(lang);const m=lang==='ru'?ru:en;
 for(const wish of [false,true]){
  const added=vi.fn(),toast=vi.fn();const view=render(wish?<WishlistScreen/>:<AddScreen onAdded={added} toast={toast}/>);
  const field=await screen.findByLabelText<HTMLInputElement>(wish?m.wishName:m.domainLabel);
  fireEvent.change(field,{target:{value:'example.com'}});
  const path=wish?'/wishlist':'/add';intercept=(url,init)=>url.pathname==='/api/webapp'+path&&init.method==='POST'?limited():undefined;
  fireEvent.click(screen.getByRole('button',{name:wish?m.wishAdd:m.addDomainTitle}));
  expect((await screen.findByRole('alert')).textContent).toContain(m.rateLimited);
  expect(field.value).toBe('example.com');expect(added).not.toHaveBeenCalled();expect(toast).not.toHaveBeenCalled();
  const count=calls.mock.calls.filter(([p,i])=>p==='/api/webapp'+path&&i.method==='POST').length;
  await act(async()=>{await Promise.resolve();});expect(calls.mock.calls.filter(([p,i])=>p==='/api/webapp'+path&&i.method==='POST')).toHaveLength(count);
  intercept=()=>undefined;fireEvent.click(screen.getByRole('button',{name:wish?m.wishAdd:m.addDomainTitle}));
  if(wish)await screen.findByText(m.wishAdded);else await waitFor(()=>expect(added).toHaveBeenCalledOnce());
  view.unmount();
 }
});
it.each(['ru','en'] as const)('import retains File and export does not invent a download after limiter failure in %s',async lang=>{
 language=lang;setSavedLanguage(lang);const m=lang==='ru'?ru:en;
 const click=vi.spyOn(HTMLAnchorElement.prototype,'click').mockImplementation(noop);
 const create=vi.fn(()=> 'blob:synthetic'),revoke=vi.fn();vi.stubGlobal('URL',Object.assign(URL,{createObjectURL:create,revokeObjectURL:revoke}));
 const view=render(<ImportScreen/>);const file=new File(['example.com'],'domains.csv',{type:'text/csv'});
 const input=screen.getByLabelText<HTMLInputElement>(m.transferFile);fireEvent.change(input,{target:{files:[file]}});
 intercept=url=>url.pathname==='/api/webapp/import'||url.pathname==='/api/webapp/export'?limited(503):undefined;
 fireEvent.click(screen.getByRole('button',{name:m.transferImport}));expect((await screen.findByRole('alert')).textContent).toContain(m.rateUnavailable);
 expect(input.files?.[0]).toBe(file);expect(screen.queryByText(m.transferResult)).toBeNull();expect(click).not.toHaveBeenCalled();
 intercept=()=>undefined;fireEvent.click(screen.getByRole('button',{name:m.transferImport}));await screen.findByText(m.transferResult);
 const sent=calls.mock.calls.filter(([p])=>p==='/api/webapp/import');expect(sent).toHaveLength(2);expect((sent[1][1].body as FormData).get('file')).toBe(file);
 intercept=url=>url.pathname==='/api/webapp/export'?limited():undefined;
 fireEvent.click(screen.getByRole('button',{name:m.transferExport}));expect((await screen.findByRole('alert')).textContent).toContain(m.rateLimited);expect(click).not.toHaveBeenCalled();expect(screen.queryByText(m.transferDownloadStarted)).toBeNull();
 intercept=()=>undefined;fireEvent.click(screen.getByRole('button',{name:m.transferExport}));await screen.findByText(m.transferDownloadStarted);expect(click).toHaveBeenCalledOnce();view.unmount();click.mockRestore();
});
it('portfolio preserves query/page on429, ignores late503 after a changed view and after unmount',async()=>{
 let resolve!:(r:Response)=>void;const late=new Promise<Response>(r=>{resolve=r;});
 intercept=url=>url.pathname.endsWith('/portfolio')?late:undefined;
 const props={onOpenDomain:noop,onAdd:noop};const state={...initialListState,query:'old.example',offset:100};
 const view=render(<ListScreen {...props} state={state}/>);
 const next={...state,query:'new.example',offset:0};intercept=url=>url.pathname.endsWith('/portfolio')?json(portfolioWire([],0,requestFromUrl(url))):undefined;
 view.rerender(<ListScreen {...props} state={next}/>);await screen.findByText(ru.portfolioNoMatches);
 await act(async()=>resolve(limited(503)));expect(screen.queryByRole('alert')).toBeNull();expect(screen.getByLabelText<HTMLInputElement>(ru.portfolioSearch).value).toBe('new.example');
 intercept=url=>url.pathname.endsWith('/portfolio')?limited():undefined;view.rerender(<ListScreen {...props} state={state}/>);
 await screen.findByRole('alert');expect(screen.getByLabelText<HTMLInputElement>(ru.portfolioSearch).value).toBe('old.example');
 const sent=calls.mock.calls.filter(([p])=>p.endsWith('/portfolio'));expect(sent.at(-1)?.[2]).toContain('offset=100');
 let finish!:(r:Response)=>void;intercept=url=>url.pathname.endsWith('/portfolio')?new Promise(r=>{finish=r;}):undefined;
 fireEvent.click(screen.getByRole('button',{name:ru.groupRetry}));view.unmount();await act(async()=>finish(limited(503)));expect(screen.queryByRole('alert')).toBeNull();
});
it.each(['ru','en'] as const)('App preserves saved locale and add input after rate failure in %s',async lang=>{
 language=lang;setSavedLanguage(null);const m=lang==='ru'?ru:en;render(<App/>);await screen.findByText(m.portfolioEmpty);
 fireEvent.click(screen.getByRole('button',{name:m.addDomainTitle}));const input=await screen.findByLabelText<HTMLInputElement>(m.domainLabel);
 fireEvent.change(input,{target:{value:'example.com'}});intercept=(url,init)=>url.pathname.endsWith('/add')&&init.method==='POST'?limited():undefined;
 fireEvent.click(screen.getByRole('button',{name:m.addDomainTitle}));expect((await screen.findByRole('alert')).textContent).toContain(m.rateLimited);expect(input.value).toBe('example.com');
});
it.each((['ru','en'] as const).flatMap(lang=>['settings','domain settings','group create','membership'].map(kind=>({lang,kind}))))('$kind keeps edited form state and no false success under429 in $lang',async({lang,kind})=>{
 language=lang;setSavedLanguage(lang);const m=lang==='ru'?ru:en;
 const view=render(kind==='settings'?<SettingsScreen/>:kind==='domain settings'?<DomainSettingsPanel domainId={23}/>:kind==='group create'?<GroupsScreen onOpen={noop}/>:<DomainGroupsPanel id={23}/>);
 let path='',submit:()=>void,assertDraft:()=>void;
 if(kind==='settings'){
  const field=await screen.findByLabelText<HTMLInputElement>(m.timezoneLabel);fireEvent.change(field,{target:{value:'Europe/Moscow'}});path='/settings';submit=()=>fireEvent.click(screen.getByRole('button',{name:m.save}));assertDraft=()=>expect(field.value).toBe('Europe/Moscow');
 }else if(kind==='domain settings'){
  const field=await screen.findByLabelText<HTMLInputElement>(m.is_muted);fireEvent.click(field);const draft=field.checked;path='/domain/23/settings';submit=()=>fireEvent.click(screen.getByRole('button',{name:m.save}));assertDraft=()=>expect(field.checked).toBe(draft);
 }else if(kind==='group create'){
  await screen.findByText('Real group');fireEvent.click(screen.getByRole('button',{name:m.groupCreate}));const field=screen.getByLabelText<HTMLInputElement>(m.groupName);fireEvent.change(field,{target:{value:'New real group'}});path='/groups';submit=()=>fireEvent.click(screen.getByRole('button',{name:m.groupSave}));assertDraft=()=>expect(field.value).toBe('New real group');
 }else{
  const field=await screen.findByRole<HTMLInputElement>('checkbox');path='/domain/23/groups';submit=()=>fireEvent.click(field);assertDraft=()=>expect(field.checked).toBe(false);
 }
 intercept=(url,init)=>url.pathname==='/api/webapp'+path&&init.method&&init.method!=='GET'?limited():undefined;
 submit();expect((await screen.findByRole('alert')).textContent).toContain(m.rateLimited);assertDraft();expect(screen.queryByText(m.settingsSaved)).toBeNull();
 const count=calls.mock.calls.filter(([p,i])=>p==='/api/webapp'+path&&i.method&&i.method!=='GET').length;
 await act(async()=>{await Promise.resolve();});expect(calls.mock.calls.filter(([p,i])=>p==='/api/webapp'+path&&i.method&&i.method!=='GET')).toHaveLength(count);
 intercept=()=>undefined;await act(async()=>submit());
 await waitFor(()=>expect(screen.queryByRole('alert')).toBeNull());expect(calls.mock.calls.filter(([p,i])=>p==='/api/webapp'+path&&i.method&&i.method!=='GET')).toHaveLength(count+1);
 view.unmount();
});
it('late mutation rate error after unmount never reports success or updates another screen',async()=>{
 let resolve!:(r:Response)=>void;const deferred=new Promise<Response>(r=>{resolve=r;});const added=vi.fn(),toast=vi.fn();
 intercept=url=>url.pathname.endsWith('/add')?deferred:undefined;
 const view=render(<AddScreen onAdded={added} toast={toast}/>);fireEvent.change(screen.getByLabelText(ru.domainLabel),{target:{value:'example.com'}});fireEvent.click(screen.getByRole('button',{name:ru.addDomainTitle}));view.unmount();await act(async()=>resolve(limited()));expect(added).not.toHaveBeenCalled();expect(toast).not.toHaveBeenCalled();expect(screen.queryByRole('alert')).toBeNull();
});

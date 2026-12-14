import {StrictMode} from 'react';
import {act,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {expect,it,vi} from 'vitest';
import App from './App';
import raw from './test/history-page.json?raw';
import {trackedItem,portfolioWire} from './test/portfolio';
import {userSettings,domainSettings} from './test/settings';
import {messages as ru} from './locales/ru';
import {messages as en} from './locales/en';
const wire=()=>JSON.parse(raw) as Record<string,unknown>;
const deferred=()=>{let resolve!:(value:Response)=>void;const promise=new Promise<Response>(accept=>{resolve=accept;});return {promise,resolve};};
function install(language:'ru'|'en',history:(url:URL)=>Promise<Response>,name='example.com') {
 const domain=trackedItem(23,{name,unicode:name});
 if(domain.freshness)domain.freshness={...domain.freshness,displayTimezone:'Asia/Tokyo'};
 const fetcher=vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{
  const url=new URL(String(input),'https://local.example');const path=url.pathname;
  expect(init?.method??'GET').toBe('GET');
  if(path.endsWith('/history')||path.endsWith('/export'))return history(url);
  if(path.endsWith('/domain/23/settings'))return Response.json(domainSettings());
  if(path.endsWith('/settings'))return Response.json({...userSettings(),language});
  if(path.endsWith('/portfolio'))return Response.json(portfolioWire([domain]));
  if(path.endsWith('/groups'))return Response.json({groups:[]});
  if(path.endsWith('/domain/23'))return Response.json(domain);
  throw new Error('unexpected path '+path);
 });
 vi.stubGlobal('Telegram',{WebApp:{initData:'synthetic-signed',initDataUnsafe:{user:{language_code:language==='ru'?'en':'ru'}}}});
 vi.stubGlobal('fetch',fetcher);return fetcher;
}
async function open(language:'ru'|'en',name='example.com') {
 const m=language==='ru'?ru:en;
 fireEvent.click(await screen.findByText(name));
 fireEvent.click(await screen.findByRole('button',{name:m.historyTitle}));
 return m;
}
it.each(['ru','en'] as const)('actual HTTP fixture→fetch→App history, saved locale/timezone and read-only reload (%s)',async language=>{
 const calls=install(language,async()=>Response.json(wire()));render(<StrictMode><App/></StrictMode>);
 const m=await open(language);await screen.findByText(m.historyKinds.a_changed);
 expect(screen.getByText(m.historyDelivery.awaiting)).toBeTruthy();expect(screen.getByText(m.historyQueue.pending)).toBeTruthy();
 expect(screen.getByText(m.historyCoverage)).toBeTruthy();expect(screen.getByText(m.historyFields.ns_unchanged)).toBeTruthy();expect(screen.getByText(m.historyYes)).toBeTruthy();
 expect(screen.getAllByText(/18:00/)).toHaveLength(2);expect(screen.getByText(/192.0.2.1/)).toBeTruthy();expect(screen.getByText(/192.0.2.2/)).toBeTruthy();
 const before=calls.mock.calls.filter(([url])=>String(url).endsWith('/history')).length;
 fireEvent.click(screen.getByRole('button',{name:m.historyReload}));await screen.findByText(m.historyKinds.a_changed);
 expect(calls.mock.calls.filter(([url])=>String(url).endsWith('/history')).length).toBe(before+1);
 expect(calls.mock.calls.every(([,init])=>(init?.method??'GET')==='GET')).toBe(true);
 expect(calls.mock.calls.some(([url])=>/check|refresh/.test(String(url)))).toBe(false);
});
it('malformed 200 and 429 are owned errors with manual retry, never fake empty/accepted',async()=>{
 let count=0;
 install('en',async()=>{count++;if(count===1)return Response.json({items:[]});if(count===2)return Response.json({error:'rate_limited'},{status:429,headers:{'Retry-After':'4'}});return Response.json({...wire(),items:[]});});
 render(<App/>);const m=await open('en');await screen.findByRole('alert');expect(screen.queryByText(m.historyEmpty)).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:m.retry}));await screen.findByText(new RegExp(m.rateLimited));expect(screen.queryByText(m.historyEmpty)).toBeNull();
 expect(count).toBe(2);fireEvent.click(screen.getByRole('button',{name:m.retry}));await screen.findByText(m.historyEmpty);expect(count).toBe(3);
});
it('page/filter state and late replies are fenced; unmounted export never downloads',async()=>{
 const late=deferred(),download=deferred();let filterRequest=false;
 install('en',async url=>{
  if(url.pathname.endsWith('/export'))return download.promise;
  if(url.searchParams.get('subsystem')==='ssl'){filterRequest=true;return late.promise;}
  if(url.searchParams.has('cursor'))return Response.json({...wire(),items:[]});
  return Response.json({...wire(),nextCursor:'YWJj'});
 });
 const save=vi.fn();vi.stubGlobal('URL',Object.assign(URL,{createObjectURL:save,revokeObjectURL:vi.fn()}));
 const view=render(<App/>);const m=await open('en');await screen.findByText(m.historyKinds.a_changed);
 fireEvent.click(screen.getByRole('button',{name:m.historyNext}));await screen.findByText(m.historyEmpty);
 fireEvent.click(screen.getByRole('button',{name:m.historyPrev}));await screen.findByText(m.historyKinds.a_changed);
 fireEvent.change(screen.getByRole('combobox',{name:m.historyAll}),{target:{value:'ssl'}});
 await waitFor(()=>expect(filterRequest).toBe(true));fireEvent.change(screen.getByRole('combobox',{name:m.historyAll}),{target:{value:''}});await screen.findByText(m.historyKinds.a_changed);
 await act(async()=>late.resolve(Response.json({...wire(),items:[]})));expect(screen.queryByText(m.historyEmpty)).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:m.historyExport}));view.unmount();
 await act(async()=>download.resolve(new Response('\ufeffversion\r\n',{headers:{'Content-Type':'text/csv','Content-Disposition':'attachment; filename="history_23.csv"','X-History-Has-More':'false'}})));
 expect(save).not.toHaveBeenCalled();
});
it('CSV parts preserve selection/cursor after error and require actual Blob before download',async()=>{
 const paths:string[]=[];let nextFails=true;
 install('en',async url=>{
  if(!url.pathname.endsWith('/export'))return Response.json(wire());
  paths.push(url.search);
  if(url.searchParams.has('partCursor')&&nextFails){nextFails=false;return Response.json({error:'rate_limit_unavailable'},{status:503,headers:{'Retry-After':'5'}});}
  return new Response('\ufeffversion,event_id\r\n1,synthetic\r\n',{headers:{'Content-Type':'text/csv','Content-Disposition':'attachment; filename="history_23_part.csv"','X-History-Has-More':url.searchParams.has('partCursor')?'false':'true',...(!url.searchParams.has('partCursor')?{'X-History-Next-Cursor':'YWJj'}:{})}});
 });
 const blobs:Blob[]=[];const urls=vi.fn((blob:Blob)=>{blobs.push(blob);return 'blob:synthetic';});
 vi.stubGlobal('URL',Object.assign(URL,{createObjectURL:urls,revokeObjectURL:vi.fn()}));const click=vi.spyOn(HTMLAnchorElement.prototype,'click').mockImplementation(()=>{});
 render(<App/>);const m=await open('en');await screen.findByText(m.historyKinds.a_changed);
 fireEvent.change(screen.getByLabelText(m.historyPartSize),{target:{value:'2'}});
 fireEvent.click(screen.getByRole('button',{name:m.historyExportParts}));await screen.findByText(new RegExp(m.historyPartMore));expect(urls).toHaveBeenCalledTimes(1);expect(await blobs[0].text()).toContain('1,synthetic');
 fireEvent.click(screen.getByRole('button',{name:m.historyExportNext}));await screen.findByRole('alert');expect(urls).toHaveBeenCalledTimes(1);expect(screen.getByLabelText<HTMLInputElement>(m.historyPartSize).value).toBe('2');
 fireEvent.click(screen.getByRole('button',{name:m.historyExportNext}));await screen.findByText(new RegExp(m.historyPartLast));expect(urls).toHaveBeenCalledTimes(2);
 expect(paths).toHaveLength(3);expect(paths[1]).toBe(paths[2]);expect(paths[1]).toContain('partLimit=2');expect(paths[1]).toContain('partCursor=YWJj');click.mockRestore();
});
it.each(['ru','en'] as const)('parent WHOIS history clearly identifies parent and no requested delivery (%s)',async language=>{
 const value=wire();value.original='child.example.com';const item=(value.items as Record<string,unknown>[])[0];
 item.subsystem='whois';item.kind='registrar';item.scope='registrable';item.source='whois';item.queueState='not_requested';item.deliveryState='not_requested';item.reason='parent_route_not_supported';
 (item.old as {values:object}).values={registrar:'A'};(item.new as {values:object}).values={registrar:'B'};(item.context as {values:object}).values={};
 install(language,async()=>Response.json(value),'child.example.com');render(<App/>);const m=await open(language,'child.example.com');await screen.findByText(m.historyKinds.registrar);
 expect(screen.getByText(new RegExp(m.historyParent))).toBeTruthy();expect(screen.getByText(m.historyDelivery.not_requested)).toBeTruthy();expect(screen.getByText(m.historyReasons.parent_route_not_supported)).toBeTruthy();
});

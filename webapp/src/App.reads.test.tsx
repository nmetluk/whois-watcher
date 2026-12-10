import { portfolioWire, requestFromUrl } from './test/portfolio';
import {beforeEach,afterEach,expect,it,vi} from 'vitest';
import {act,fireEvent,render,screen,waitFor} from '@testing-library/react';
import App from './App';
import {messages as ru} from './locales/ru';
import {messages as en} from './locales/en';
import {userSettings} from './test/settings';
import {statistics,calendar,journal} from './test/reads';
let language:'ru'|'en'='ru',total=251,wishes=3;
let respond:(url:URL,init:RequestInit)=>Promise<Response>;
const calls=vi.fn();
function json(value:unknown,status=200){return new Response(JSON.stringify(value),{status});}
function deferred<T>(){let resolve!:(value:T)=>void,reject!:(reason:unknown)=>void;const promise=new Promise<T>((a,b)=>{resolve=a;reject=b;});return{promise,resolve,reject};}
beforeEach(()=>{
 total=251;wishes=3;language='ru';calls.mockReset();vi.stubGlobal('Telegram',undefined);
 respond=async(url)=>{
  const path=url.pathname.split('/').pop(),offset=Number(url.searchParams.get('offset')??0);
  if(path==='settings')return json({...userSettings(),language,profile:{...userSettings().profile,domainsCount:total,wishlistCount:wishes}});
  if(path==='groups')return json({groups:[]});
  if(path==='portfolio')return json(portfolioWire([],0,requestFromUrl(url)));
  if(path==='statistics'||path==='dashboard')return json(statistics(total,wishes));
  if(path==='calendar')return json(calendar(url.searchParams.get('month')!,url.searchParams.get('day'),offset));
  if(path==='alerts')return json(journal((url.searchParams.get('filter')??'all') as 'all',offset));
  if(path==='777')return json({id:777,name:'owned-detail.example.com',unicode:'owned-detail.example.com',noData:true});
  if(path==='read')throw new Error('fake read must not be sent');
  return json({error:'not found'},404);
 };
 vi.stubGlobal('fetch',vi.fn((path:string,init:RequestInit)=>{calls(path,init);return respond(new URL(path,'https://example.com'),init);}));
});
afterEach(()=>vi.unstubAllGlobals());
it.each(['ru','en'] as const)('More→stats, reload counts and dashboard matching links in %s',async lang=>{
 language=lang;const m=lang==='ru'?ru:en;render(<App/>);await screen.findByText(m.portfolioEmpty);
 fireEvent.click(screen.getByRole('button',{name:m.tabMore}));await screen.findByText(m.domainsCountLabel+': 251');
 fireEvent.click(screen.getByRole('button',{name:new RegExp(m.statsLabel)}));await screen.findByRole('heading',{name:m.statsTitle});await screen.findByText(m.statsBudget);
 expect(screen.getAllByText('251').length).toBeGreaterThan(0);total=252;wishes=4;
 fireEvent.click(screen.getByRole('button',{name:m.back}));await screen.findByText(m.domainsCountLabel+': 252');await screen.findByText(m.wishlistCountLabel+': 4');
 fireEvent.click(screen.getByRole('button',{name:new RegExp(m.statsLabel)}));await screen.findByRole('heading',{name:m.statsTitle});expect((await screen.findAllByText('252')).length).toBeGreaterThan(0);
 fireEvent.click(screen.getByRole('button',{name:m.back}));fireEvent.click(screen.getByRole('button',{name:m.tabDashboard}));
 fireEvent.click(await screen.findByRole('button',{name:m.dashboardSSL+' 4'}));await screen.findByText(m.portfolioNoMatches);
 expect(calls.mock.calls.some(([p])=>new URL(p,'https://example.com').searchParams.get('filter')==='ssl_near')).toBe(true);
});
it.each(['ru','en'] as const)('calendar pages past100/day/UTC month→actual tracked id, no fake ICS in %s',async lang=>{
 language=lang;const m=lang==='ru'?ru:en;render(<App/>);await screen.findByText(m.portfolioEmpty);
 fireEvent.click(screen.getByRole('button',{name:m.tabCalendar}));await screen.findByText(/calendar-0.example.com/);
 const monthInput=screen.getByLabelText<HTMLInputElement>(m.calendarMonth),month=monthInput.value;
 expect(screen.getByText(m.calendarPlanned)).toBeTruthy();expect(screen.queryByRole('button',{name:/iCal/})).toBeNull();
 for(const offset of [50,100,150,200]){fireEvent.click(screen.getByRole('button',{name:m.portfolioNext}));await screen.findByText(new RegExp(`calendar-${offset}.example.com`));}
 fireEvent.click(screen.getByRole('button',{name:month+'-15: 205'}));await screen.findByText(/calendar-0.example.com/);
 expect(calls.mock.calls.some(([p])=>p.includes('day='+month+'-15')&&p.includes('offset=0'))).toBe(true);
 fireEvent.click(screen.getByRole('button',{name:/calendar-0.example.com/}));await waitFor(()=>expect(calls.mock.calls.some(([p])=>p==='/api/webapp/domain/777')).toBe(true));
});
it.each(['ru','en'] as const)('journal uses domainId, null rows have no link, categories/pages and no read action in %s',async lang=>{
 language=lang;const m=lang==='ru'?ru:en;render(<App/>);await screen.findByText(m.portfolioEmpty);fireEvent.click(screen.getByRole('button',{name:m.tabAlerts}));
 await screen.findByText('wish-only.example.com');expect(screen.queryByRole('button',{name:/wish-only/})).toBeNull();expect(screen.getByText(m.journalReadUnavailable)).toBeTruthy();
 fireEvent.click(screen.getByRole('button',{name:m.portfolioNext}));await waitFor(()=>expect(calls.mock.calls.some(([p])=>p.includes('/alerts?')&&p.includes('offset=50'))).toBe(true));await screen.findByText('wish-only.example.com');
 fireEvent.click(screen.getByRole('button',{name:m.journalCategories[2]}));await screen.findByText('own.example.com');
 fireEvent.click(screen.getByRole('button',{name:m.tabDomains+': own.example.com'}));await screen.findByText('owned-detail.example.com');
 expect(calls.mock.calls.some(([p])=>p==='/api/webapp/domain/777')).toBe(true);expect(calls.mock.calls.some(([p])=>p.includes('/domain/9999')||p.includes('/alerts/read')||p.includes('/domain/1/'))).toBe(false);
});
it('calendar ignores late old success/error and malformed response is retryable, not empty',async()=>{
 const base=respond,old=deferred<Response>();let initialMonth='';
 respond=async(url,init)=>{if(url.pathname.endsWith('/calendar')){const month=url.searchParams.get('month')!;if(!initialMonth){initialMonth=month;return old.promise;}return json(calendar(month));}return base(url,init);};
 render(<App/>);await screen.findByText(ru.portfolioEmpty);fireEvent.click(screen.getByRole('button',{name:ru.tabCalendar}));await waitFor(()=>expect(initialMonth).not.toBe(''));
 fireEvent.change(screen.getByLabelText(ru.calendarMonth),{target:{value:'2027-02'}});await screen.findByText(/calendar-0.example.com/);
 await act(async()=>old.resolve(json(calendar(initialMonth))));expect(screen.getByLabelText<HTMLInputElement>(ru.calendarMonth).value).toBe('2027-02');expect(screen.getByRole('button',{name:'2027-02-15: 205'})).toBeTruthy();
 respond=async(url,init)=>url.pathname.endsWith('/calendar')?json({}):base(url,init);
 fireEvent.change(screen.getByLabelText(ru.calendarMonth),{target:{value:'2027-03'}});await screen.findByRole('alert');expect(screen.queryByText(ru.calendarEmpty)).toBeNull();
 respond=async(url,init)=>url.pathname.endsWith('/calendar')?json({...calendar('2027-03'),agenda:[],heat:{},total:0}):base(url,init);
 fireEvent.click(screen.getByRole('button',{name:ru.retry}));await screen.findByText(ru.calendarEmpty);
});
it('late journal and ownership replies after navigation cannot open a different view',async()=>{
 const base=respond,stale=deferred<Response>(),ownership=deferred<Response>();
 respond=async(url,init)=>{if(url.pathname.endsWith('/alerts')&&url.searchParams.get('filter')==='ssl')return stale.promise;if(url.pathname.endsWith('/777'))return ownership.promise;return base(url,init);};
 render(<App/>);await screen.findByText(ru.portfolioEmpty);fireEvent.click(screen.getByRole('button',{name:ru.tabAlerts}));await screen.findByText('wish-only.example.com');
 fireEvent.click(screen.getByRole('button',{name:ru.journalCategories[2]}));fireEvent.click(screen.getByRole('button',{name:ru.journalCategories[1]}));await screen.findByText('own.example.com');await act(async()=>stale.reject(new Error('late error')));expect(screen.queryByRole('alert')).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:ru.tabDomains+': own.example.com'}));fireEvent.click(screen.getByRole('button',{name:ru.tabMore}));await screen.findByRole('heading',{name:ru.profileTitle});
 await act(async()=>ownership.resolve(json({id:777,name:'wrong-view.example.com',unicode:'wrong-view.example.com'})));expect(screen.queryByText('wrong-view.example.com')).toBeNull();
});
it('malformed statistics is an error, retry shows empty/unknown, unmounted old data stays ignored',async()=>{
 const base=respond,old=deferred<Response>();let requests=0;
 respond=async(url,init)=>url.pathname.endsWith('/statistics')?(++requests===1?old.promise:json({})):base(url,init);
 render(<App/>);await screen.findByText(ru.portfolioEmpty);fireEvent.click(screen.getByRole('button',{name:ru.tabMore}));
 fireEvent.click(await screen.findByRole('button',{name:new RegExp(ru.statsLabel)}));await screen.findByRole('status');
 fireEvent.click(screen.getByRole('button',{name:ru.back}));fireEvent.click(await screen.findByRole('button',{name:new RegExp(ru.statsLabel)}));await screen.findByRole('alert');expect(screen.queryByText(ru.statsEmpty)).toBeNull();
 respond=async(url,init)=>url.pathname.endsWith('/statistics')?json(statistics(0,3)):base(url,init);
 fireEvent.click(screen.getByRole('button',{name:ru.retry}));await screen.findByText(ru.statsEmpty);expect(screen.getByText(ru.statsUnknown)).toBeTruthy();
 await act(async()=>old.resolve(json(statistics(251,3))));expect(screen.queryByText('251')).toBeNull();expect(screen.getByText(ru.statsEmpty)).toBeTruthy();
});

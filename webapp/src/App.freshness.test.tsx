import {StrictMode} from 'react';
import {act,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {expect,it,vi} from 'vitest';
import App from './App';
import type {Freshness} from './lib/freshness';
import {messages as ru} from './locales/ru';
import {messages as en} from './locales/en';
import {portfolioFixtures,portfolioWire,trackedItem} from './test/portfolio';
import {userSettings,domainSettings} from './test/settings';
it.each(['ru','en'] as const)('cache reload owns pending/error/success and saved freshness/locale (%s)',async language=>{
 const m=language==='ru'?ru:en;
 const domain=trackedItem(23,{name:'child.example.com',unicode:'child.example.com'});
 const empty={target:domain.name,scope:'original' as const,lastSuccessAt:null,lastAttemptAt:null,nextCheckAt:null,state:'never' as const,schedule:'unknown' as const,work:'unknown' as const,error:null};
 domain.freshness={version:1,asOf:'2026-01-02T00:00:00Z',displayTimezone:'Europe/Berlin',whois:{target:'example.com',scope:'registrable',lastSuccessAt:'2026-01-01T00:00:00Z',lastAttemptAt:'2026-01-01T01:00:00Z',nextCheckAt:null,state:'stale',schedule:'not_scheduled',work:'pending',error:{code:'timeout'}},dns:empty,ssl:{...empty,lastAttemptAt:'2026-01-01T01:00:00Z',state:'negative',schedule:'not_scheduled'},email:{...empty,state:'unknown'}};
 let deliver!:(value:Response)=>void;let deferReads=false;
 const fetcher=vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{const path=new URL(String(input),'http://localhost').pathname;
 expect(init?.method??'GET').toBe('GET');
 if(path.endsWith('/domain/23/settings'))return Response.json(domainSettings());
 if(path.endsWith('/settings'))return Response.json({...userSettings(),language});
 if(path.endsWith('/portfolio'))return Response.json(portfolioWire([domain]));
 if(path.endsWith('/groups'))return Response.json({groups:[]});
 if(path.endsWith('/domain/23')){if(!deferReads)return Response.json(domain);return new Promise<Response>(resolve=>{deliver=resolve;});}
 throw new Error('unexpected path '+path);});
 vi.stubGlobal('Telegram',{WebApp:{initData:'synthetic',initDataUnsafe:{user:{language_code:language==='ru'?'en':'ru'}}}});vi.stubGlobal('fetch',fetcher);
 const view=render(<StrictMode><App/></StrictMode>);
 fireEvent.click(await screen.findByText(domain.name));
 await screen.findByRole('region',{name:m.freshnessTitle});
 await waitFor(()=>expect(screen.getByRole<HTMLButtonElement>('button',{name:m.freshnessReload}).disabled).toBe(false));
 expect(screen.getByText(m.freshnessPending)).toBeTruthy();expect(screen.getByText(m.freshnessStates.negative)).toBeTruthy();
 fireEvent.click(screen.getByRole('button',{name:'WHOIS'}));expect(screen.getByText(m.freshnessNoExpiry)).toBeTruthy();fireEvent.click(screen.getByRole('button',{name:'Обзор'}));
 deferReads=true;fireEvent.click(screen.getByRole('button',{name:m.freshnessReload}));
 expect(screen.getByRole<HTMLButtonElement>('button',{name:m.freshnessReload}).disabled).toBe(true);expect(screen.queryByText(m.freshnessLoaded)).toBeNull();
 await act(async()=>deliver(Response.json({error:'rate_limited'},{status:429,headers:{'Retry-After':'4'}})));
 await screen.findByRole('alert');expect(screen.queryByText(m.freshnessLoaded)).toBeNull();expect(screen.getByText(m.freshnessPending)).toBeTruthy();
 fireEvent.click(screen.getByRole('button',{name:m.retry}));
 await act(async()=>deliver(Response.json({...domain,freshness:{...domain.freshness,version:99}})));
 await screen.findByRole('alert');expect(screen.queryByText(m.freshnessLoaded)).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:m.freshnessReload}));
 await act(async()=>deliver(Response.json(domain)));await screen.findByText(m.freshnessLoaded);
 fireEvent.click(screen.getByRole('button',{name:m.freshnessReload}));view.unmount();await act(async()=>deliver(Response.json(domain)));expect(screen.queryByText(m.freshnessLoaded)).toBeNull();
});

it.each([-60000,60000])('renders actual successful HTTP DTO with device skew %s',async skew=>{
 const fixture=portfolioFixtures.fresh_success;
 const domain=(fixture.response as {items:{id:number;unicode:string;freshness:Freshness}[]}).items[0];
 const clock=vi.spyOn(Date,'now').mockReturnValue(Date.parse(domain.freshness.asOf)+skew);
 const fetcher=vi.fn(async(input:RequestInfo|URL)=>{
 const path=new URL(String(input),'http://localhost').pathname;
 if(path.endsWith('/domain/'+domain.id+'/settings'))return Response.json(domainSettings());
 if(path.endsWith('/settings'))return Response.json({...userSettings(),language:'en'});
 if(path.endsWith('/portfolio'))return Response.json(fixture.response);
 if(path.endsWith('/groups'))return Response.json({groups:[]});
 if(path.endsWith('/domain/'+domain.id))return Response.json(domain);
 throw new Error('unexpected path '+path);
 });
 vi.stubGlobal('Telegram',{WebApp:{initData:'synthetic',initDataUnsafe:{user:{language_code:'ru'}}}});
 vi.stubGlobal('fetch',fetcher);
 try{
 const view=render(<StrictMode><App/></StrictMode>);
 fireEvent.click((await screen.findAllByText(domain.unicode))[0]);
 await screen.findByRole('region',{name:en.freshnessTitle});
 expect(screen.getAllByText(en.freshnessStates.available).length).toBeGreaterThan(0);
 expect(screen.queryByRole('alert')).toBeNull();
 view.unmount();
 }finally{clock.mockRestore();}
});

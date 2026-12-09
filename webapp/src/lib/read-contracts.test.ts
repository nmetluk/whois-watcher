import {expect,it,vi,afterEach} from 'vitest';
import {readStatistics,readCalendar,readJournal} from './read-contracts';
import {fetchCalendar,fetchAlerts,fetchStatistics,markAlertsRead} from './api';
import {statistics,calendar,journal} from '../test/reads';
afterEach(()=>vi.unstubAllGlobals());
it('reads exact nullable statistics and complete calendars/journals',()=>{
 expect(readStatistics(statistics()).totalDomains).toBe(251);expect(readCalendar(calendar('2026-12')).total).toBe(205);
 const a=readJournal(journal());expect(a.items[0].domainId).toBe(777);expect(a.items[0].id).toBe(9999);expect(a.unreadCount).toBeNull();
 const empty={...statistics(),totalDomains:0,withExpiry:0,withoutExpiry:0,expired:0,expiring7:0,expiring30:0,sslNear:0,noDmarc:0,avgHealth:null,distribution:{'0-30':0,'30-90':0,'90+':0,expired:0,nodata:0}};expect(readStatistics(empty).avgHealth).toBeNull();
});
it.each([null,{}, {totalDomains:0}, {...statistics(),avgHealth:null},{...statistics(),renewalBudget:0},{...statistics(),withExpiry:1},{...statistics(),distribution:{}},{...statistics(),topRisks:[{id:-1}]},{...statistics(),sslNear:999}])('rejects malformed statistics instead of zero/empty fallback %#',data=>expect(()=>readStatistics(data)).toThrow('invalid_response'));
it.each([{}, {...calendar('2026-12'),agenda:[{id:1,date:'15.12.2026'}]},{...calendar('2026-12'),heat:{'2027-01-01':1}}])('rejects malformed calendar %#',data=>expect(()=>readCalendar(data)).toThrow());
it.each([{}, {...journal(),unreadCount:0},{...journal(),readStateSupported:true},{...journal(),items:[{...journal().items[0],domainId:0}]}])('rejects malformed journal %#',data=>expect(()=>readJournal(data)).toThrow());
it('validates matching month/day/offset and category, and sends authenticated reads',async()=>{
 const calls=vi.fn(async(path:string,init:RequestInit)=>{expect((init.headers as Record<string,string>)['X-Telegram-Init-Data']).toBe('auth');const url=new URL(path,'https://example.com');if(url.pathname.endsWith('/calendar'))return new Response(JSON.stringify(calendar(url.searchParams.get('month')!)));return new Response(JSON.stringify(journal()));});
 vi.stubGlobal('Telegram',{WebApp:{initData:'auth'}});vi.stubGlobal('fetch',calls);
 await expect(fetchCalendar('2026-12')).resolves.toMatchObject({total:205});await expect(fetchCalendar('2026-12','2026-12-15',50)).rejects.toThrow('invalid_response');await expect(fetchAlerts('ssl',50)).rejects.toThrow('invalid_response');
});
it('propagates unavailable read state and malformed endpoint errors',async()=>{
 vi.stubGlobal('fetch',vi.fn(async path=>String(path).endsWith('/read')?new Response(JSON.stringify({error:'read_state_unavailable'}),{status:501}):new Response('{}')));
 await expect(fetchStatistics()).rejects.toThrow('invalid_response');await expect(markAlertsRead([9999])).rejects.toThrow('read_state_unavailable');
});
it.each(['2026-02-30','0000-01-01','2026-12-99'])('rejects impossible ISO calendar date %s',date=>expect(()=>readCalendar({...calendar(date.slice(0,7)),heat:{[date]:1}})).toThrow('invalid_response'));
it('rejects journal rows outside the requested category',()=>expect(()=>readJournal({...journal(),filter:'ssl'})).toThrow('invalid_response'));

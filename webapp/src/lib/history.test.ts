import {expect,it,vi} from 'vitest';
import raw from '../test/history-page.json?raw';
import {fetchHistory,fetchHistoryCsv,readHistory} from './history';
const wire=()=>JSON.parse(raw) as Record<string,unknown>;
it('accepts shared actual signed HTTP/SQL fixture at the real fetch boundary with no device-clock check',async()=>{
 const clock=vi.spyOn(Date,'now').mockReturnValue(0);
 const fetcher=vi.fn().mockResolvedValue(Response.json(wire()));vi.stubGlobal('fetch',fetcher);
 vi.stubGlobal('Telegram',{WebApp:{initData:'synthetic-signed'}});
 const page=await fetchHistory(23);expect(page.items[0].new.values.a_records).toEqual(['192.0.2.2']);
 expect(page.items[0].context.values.ns_unchanged).toBe(true);expect(page.nextCursor).toBeNull();
 expect(fetcher.mock.calls[0][1].headers['X-Telegram-Init-Data']).toBe('synthetic-signed');
 clock.mockRestore();
});
it.each(['missingItems','wrongOwner','wrongVersion','missingCursor','wrongScope','privateField','wrongValuesType','whitespaceBoolean','missingSnapshot','missingQueue','fakeAccepted','invalidTime','metadata','overlongString','wrongKind','wrongFilter','snapshotVersion'] as const)('rejects malformed %s with an intact positive control',async mode=>{
 expect(()=>readHistory(wire(),23)).not.toThrow();
 const value=wire();const item=(value.items as Record<string,unknown>[])[0];
 const before=item.old as Record<string,unknown>;const values=before.values as Record<string,unknown>;
 if(mode==='missingItems')delete value.items;
 if(mode==='wrongOwner')value.domainId=24;
 if(mode==='wrongVersion')value.version=true;
 if(mode==='missingCursor')delete value.nextCursor;
 if(mode==='wrongScope')item.scope='registrable';
 if(mode==='privateField')values.registrant_email='private@example.com';
 if(mode==='wrongValuesType')values.a_records=[1];
 if(mode==='whitespaceBoolean')(item.context as {values:Record<string,unknown>}).values.ns_unchanged='true';
 if(mode==='missingSnapshot')delete item.new;
 if(mode==='missingQueue')delete item.queueState;
 if(mode==='fakeAccepted')item.deliveryState='telegram_accepted';
 if(mode==='invalidTime')item.detectedAt='2026-02-31T12:00:00Z';
 if(mode==='metadata')before.complete=false;
 if(mode==='overlongString')values.a_records=['a'.repeat(1025)];
 if(mode==='wrongKind')item.kind='dkim_changed';
 if(mode==='snapshotVersion')item.version=2;
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(Response.json(value)));
 await expect(fetchHistory(23,mode==='wrongFilter'?{subsystem:'whois'}:{})).rejects.toThrow('invalid_response');
});
it('literal SSL issuer whitespace and null/false/empty snapshot values remain valid',()=>{
 const value=wire();const item=(value.items as Record<string,unknown>[])[0];
 item.subsystem='ssl';item.kind='certificate_changed';
 (item.old as {values:object}).values={issuer_cn:' ',issuer_o:null,not_after:null};
 (item.new as {values:object}).values={issuer_cn:'Test CA',issuer_o:null,not_after:null};
 (item.context as {values:object}).values={};
 expect(readHistory(value,23).items[0].old.values.issuer_cn).toBe(' ');
});
it('requires real CSV bytes and consistent part metadata, preserves API errors/Retry-After',async()=>{
 const fetcher=vi.fn().mockResolvedValue(new Response('\ufeffversion,event_id\r\n',{headers:{'Content-Type':'text/csv; charset=utf-8','Content-Disposition':'attachment; filename="history_23_part.csv"','X-History-Has-More':'true','X-History-Next-Cursor':'YWJj'}}));vi.stubGlobal('fetch',fetcher);
 const result=await fetchHistoryCsv(23,{partLimit:1});expect(result.hasMore).toBe(true);expect(result.nextCursor).toBe('YWJj');expect(await result.blob.text()).toContain('version,event_id');
 fetcher.mockResolvedValue(new Response('',{headers:{'Content-Type':'text/csv','Content-Disposition':'attachment; filename="history_23_part.csv"','X-History-Has-More':'true'}}));await expect(fetchHistoryCsv(23,{partLimit:1})).rejects.toThrow('invalid_response');
 fetcher.mockResolvedValue(Response.json({error:'rate_limited'},{status:429,headers:{'Retry-After':'4'}}));await expect(fetchHistory(23)).rejects.toMatchObject({status:429,code:'rate_limited',retryAfter:4});
});
it.each([-1,0,1.2,Number.MAX_SAFE_INTEGER+1,NaN,Infinity])('invalid tracked id %s makes no request',async id=>{
 const network=vi.fn();vi.stubGlobal('fetch',network);
 await expect(fetchHistory(id)).rejects.toThrow('invalid_response');expect(network).not.toHaveBeenCalled();
});
it('original/parent target guards keep scoped identity, without trimming literal issuers',()=>{
 const value=wire();value.original='child.example.com';
 expect(()=>readHistory(value,23)).toThrow('invalid_response');
 const entry=(value.items as Record<string,unknown>[])[0];entry.subsystem='whois';entry.kind='registrar';entry.scope='registrable';
 (entry.old as {values:object}).values={registrar:'A'};(entry.new as {values:object}).values={registrar:'B'};(entry.context as {values:object}).values={};
 expect(readHistory(value,23).items[0].target).toBe('example.com');
 entry.target='foreign.example';expect(()=>readHistory(value,23)).toThrow('invalid_response');
});
it('accepts original SSL change identity and rejects malformed/duplicate fixed flags',async()=>{
 const value=wire();const entry=(value.items as Record<string,unknown>[])[0];entry.subsystem='ssl';entry.kind='certificate_changed';
 (entry.old as {values:object}).values={issuer_cn:'Issu',not_after:null};(entry.new as {values:object}).values={issuer_cn:'Issu',not_after:null};
 const context=entry.context as {values:Record<string,unknown>};context.values={changed_keys:['issuer','not_after']};
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(Response.json(value)));
 expect((await fetchHistory(23)).items[0].context.values.changed_keys).toEqual(['issuer','not_after']);
 for(const flags of [['issuer','issuer'],['unknown'],[],true]){
  context.values.changed_keys=flags;vi.stubGlobal('fetch',vi.fn().mockResolvedValue(Response.json(value)));
  await expect(fetchHistory(23)).rejects.toThrow('invalid_response');
 }
});

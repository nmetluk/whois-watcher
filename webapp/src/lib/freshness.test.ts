import {expect,it,vi} from 'vitest';
import {readFreshness,formatObservationTime,type Freshness} from './freshness';
import {portfolioFixtures} from '../test/portfolio';
import {fetchPortfolio,fetchDomain} from './api';
import {portfolioQuery} from './portfolio-contract';
const wire=portfolioFixtures.tracked.response as {items:Record<string,unknown>[]};
const name=wire.items[0].name as string;
const successResponse=portfolioFixtures.fresh_success.response as {items:{id:number;freshness:Freshness}[]};
const value=()=>structuredClone(wire.items[0].freshness) as Freshness;
it('accepts actual Python ORM/public HTTP fixture at real fetch boundary with explicit legacy absence',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(Response.json(portfolioFixtures.tracked.response)));
 const page=await fetchPortfolio(portfolioFixtures.tracked.request);expect(page.items[0]).toHaveProperty('freshness.version',1);expect(page.query).toEqual(portfolioQuery(portfolioFixtures.tracked.request));
 expect(readFreshness(undefined,name)).toBeNull();
 vi.mocked(fetch).mockResolvedValue(Response.json({...wire.items[0],subdomains:[{name:'child.example.com'}]}));
 const detail=await fetchDomain(Number(wire.items[0].id));expect(detail.subdomains).toEqual([{name:'child.example.com'}]);expect(detail.freshness?.version).toBe(1);
});
it.each(['missingAsOf','nullAsOf','badAsOf','missingTimestamp','wrongType','wrongVersion','wrongTarget','scope','code','null','impossibleSuccess','futureSuccess','partialWithoutError'] as const)('rejects malformed present %s independently of a valid envelope',kind=>{
 const raw:unknown=value();const f=raw as Record<string,unknown>;const w=f.whois as Record<string,unknown>;
 expect(()=>readFreshness(value(),name)).not.toThrow();
 if(kind==='missingAsOf')delete f.asOf;
 if(kind==='nullAsOf')f.asOf=null;
 if(kind==='badAsOf')f.asOf='2026-02-31T12:00:00Z';
 if(kind==='missingTimestamp')delete w.lastAttemptAt;
 if(kind==='wrongType')w.lastAttemptAt=3;
 if(kind==='wrongVersion')f.version=2;
 if(kind==='wrongTarget')w.target='foreign.test';
 if(kind==='scope')w.scope='original';
 if(kind==='code')w.state='healthy';
 if(kind==='impossibleSuccess'){w.state='available';w.lastSuccessAt='2026-01-01T00:00:00Z';w.lastAttemptAt=null;}
 if(kind==='futureSuccess'){w.state='available';w.lastSuccessAt='9999-01-01T00:00:00Z';w.lastAttemptAt=w.lastSuccessAt;}
 if(kind==='partialWithoutError'){w.state='partial';w.error=null;}
 expect(()=>readFreshness(kind==='null'?null:f,name)).toThrow('invalid_response');
});
it('shows contradictory preserved dates only as unknown and formats saved timezone/DST offsets',()=>{
 const f=value();f.whois.state='unknown';f.whois.lastSuccessAt='2026-10-25T01:30:00Z';f.whois.lastAttemptAt='2026-10-25T00:30:00Z';expect(readFreshness(f,name)?.whois.state).toBe('unknown');
 const first=formatObservationTime('2026-10-25T00:30:00Z','Europe/Berlin','en')!,next=formatObservationTime('2026-10-25T01:30:00Z','Europe/Berlin','ru')!;
 expect(first).toContain('02:30');expect(next).toContain('02:30');expect(first).toContain('GMT+2');expect(next).toContain('GMT+1');expect(formatObservationTime('2026-03-29T01:30:00Z','Europe/Berlin','en')).toContain('03:30');
 expect(formatObservationTime('2026-01-01T00:00:00Z','invalid/zone','ru')).toContain('(UTC)');expect(formatObservationTime(null,'UTC','en')).toBeNull();
 const unsupported=vi.spyOn(Intl,'DateTimeFormat').mockImplementation(()=>{throw new RangeError('unsupported');});
 try{expect(formatObservationTime('2026-01-01T00:00:00Z','Europe/Berlin','ru')).toContain('(UTC)');}finally{unsupported.mockRestore();}
});

it.each([-60000,60000,-315360000000,315360000000])('accepts immutable successful HTTP producer with phone clock skew %s',async skew=>{
 const fixture=portfolioFixtures.fresh_success;
 const date=Date.parse(successResponse.items[0].freshness.whois.lastAttemptAt!);
 const clock=vi.spyOn(Date,'now').mockReturnValue(date+skew);
 try{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(Response.json(fixture.response)));
 const page=await fetchPortfolio(fixture.request);
 expect(page.items[0]).toHaveProperty('freshness.whois.state','available');
 vi.mocked(fetch).mockResolvedValue(Response.json(successResponse.items[0]));
 expect((await fetchDomain(successResponse.items[0].id)).freshness?.whois.state).toBe('available');
 }finally{clock.mockRestore();}
});

it('uses server evaluation for available/stale coherence but preserves unknown dates',()=>{
 const fixture=structuredClone(successResponse.items[0].freshness);
 expect(readFreshness(fixture,name)?.whois.state).toBe('available');
 fixture.whois.lastAttemptAt='9999-01-01T00:00:00Z';fixture.whois.lastSuccessAt=fixture.whois.lastAttemptAt;
 expect(()=>readFreshness(fixture,name)).toThrow('invalid_response');
 fixture.whois.state='unknown';expect(readFreshness(fixture,name)?.whois.lastAttemptAt).toBe(fixture.whois.lastAttemptAt);
});

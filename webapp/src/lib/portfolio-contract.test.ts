import { afterEach, expect, it, vi } from 'vitest';
import { fetchPortfolio } from './api';
import { portfolioQuery, readPortfolio } from './portfolio-contract';
import { portfolioFixtures, portfolioWire, trackedItem, wishlistItem } from '../test/portfolio';

afterEach(() => vi.unstubAllGlobals());
const bytes = (value: unknown) => new Response(new TextEncoder().encode(JSON.stringify(value)), { headers: { 'Content-Type': 'application/json' } });
it.each(Object.keys(portfolioFixtures))('accepts actual Python HTTP producer fixture %s via fetch bytes', async name => {
  const sample = portfolioFixtures[name];
  vi.stubGlobal('Telegram', { WebApp: { initData: 'synthetic-init-data' } });
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(bytes(sample.response)));
  const page = await fetchPortfolio(sample.request);
  expect(page.query).toEqual(portfolioQuery(sample.request));
  expect(page.items).toHaveLength((sample.response as {items:unknown[]}).items.length);
  expect(page.querySource).toBe(name === 'wish_legacy' ? 'legacy-request' : 'server');
  expect(fetch).toHaveBeenCalledWith(expect.stringContaining('/api/webapp/portfolio'), expect.objectContaining({ headers: expect.objectContaining({ 'X-Telegram-Init-Data': 'synthetic-init-data' }), credentials: 'include' }));
});
it('preserves nullable cache/DENIC unknown and does not invent tracked fields on Wishlist', () => {
  const legacy = portfolioFixtures.wish_legacy;
  const unknown = readPortfolio(legacy.response, portfolioQuery(legacy.request)).items[0];
  expect(unknown.isWishlist && unknown.isRegistered).toBeNull();
  expect(unknown.noData).toBe(false); expect(unknown.id).toBe(-9);
  expect(unknown).not.toHaveProperty('registrarHost');
  const noCache = readPortfolio(portfolioFixtures.tracked.response, portfolioQuery({limit:2})).items[1];
  expect(noCache.noData).toBe(true); expect(noCache.daysLeft).toBeNull(); expect(noCache.ssl).toBeNull();
});
it('normalizes query exactly as Python strip, without changing sorting/mode defaults', () => {
  expect(portfolioQuery({q:' \u0085\u001cпример\u3000 ',filter:'wish'})).toMatchObject({q:'пример',filter:'wish',sort:'expiry',limit:50,offset:0,group:null});
  expect(portfolioQuery({q:'\ufeffname\ufeff'}).q).toBe('\ufeffname\ufeff');
});
const malformedPages = [
  {}, null, [], 'bad', { ...portfolioWire(), items:null }, { ...portfolioWire(), items:{} },
  ...['total','limit','offset'].flatMap(key => [undefined,null,true,'0',-1,1.5,Number.MAX_SAFE_INTEGER+1].map(value=>({...portfolioWire(),[key]:value}))),
  {...portfolioWire(),limit:0}, {...portfolioWire(),limit:201}, {...portfolioWire(),limit:49}, {...portfolioWire(),offset:50},
  {...portfolioWire(),filter:undefined}, {...portfolioWire(),sort:undefined}, {...portfolioWire(),q:undefined},
  {...portfolioWire(),filter:'wish'}, {...portfolioWire(),sort:'name'}, {...portfolioWire(),q:'wrong'},
  portfolioWire([trackedItem(1),trackedItem(1)],2), {...portfolioWire([trackedItem(1)]),total:0},
  {...portfolioWire([trackedItem(1),trackedItem(2)],2),limit:1},
];
it.each(malformedPages.map((value,index)=>({value,index})))('rejects malformed page $index at the real fetch boundary', async ({value}) => {
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(bytes(value)));
  await expect(fetchPortfolio()).rejects.toThrow('invalid_response');
});
it('rejects non-JSON200 rather than returning an empty page', async()=>{
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response('upstream broken',{status:200})));
  await expect(fetchPortfolio()).rejects.toThrow('invalid_response');
});
const mutations: Array<(item:Record<string,unknown>)=>void> = [
  ...['id','name','unicode','isWishlist','noData','daysLeft','health','subCount','groups','flags','registrar','notify','cost','registered','expires','updated','addedAt','lastCheck','registrarHost','ssl','dns','email'].map(key=>(item:Record<string,unknown>)=>{delete item[key];}),
  ...[0,-1,Number.MAX_SAFE_INTEGER+1,1.5,'1',true].map(value=>(item:Record<string,unknown>)=>{item.id=value;}),
  item=>{item.name='';}, item=>{item.unicode=' ';}, item=>{item.isWishlist=true;}, item=>{item.noData=null;},
  item=>{item.daysLeft='1';}, item=>{item.health=101;}, item=>{item.subCount=-1;}, item=>{item.groups=[-9];},
  item=>{item.flags=[null];}, item=>{item.registrar=false;}, item=>{item.notify={expiry:false,ns:false,registrar:false};},
  item=>{item.cost='0';}, item=>{item.expires='2026-12-10';}, item=>{item.addedAt='31.02.2026';},
  item=>{item.ssl={issuer:'X',validTo:'10.12.2026',daysLeft:1,grade:'A+',tls:'TLS 1.2',extra:true};delete (item.ssl as Record<string,unknown>).issuer;},
  item=>{item.dns={a:'192.0.2.1',aaaa:[],ns:[],provider:null,asn:null,asnOrg:null,dnssec:false};},
  item=>{item.email={mx:null,hasMX:false,spf:null,dkim:false,dmarc:null};},
];
it.each(mutations.map((mutate,index)=>({mutate,index})))('rejects the whole page for invalid tracked item $index', async({mutate})=>{
  const item:Record<string,unknown> = {...trackedItem(1)};mutate(item);
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(bytes({...portfolioWire(),items:[item],total:1})));
  await expect(fetchPortfolio()).rejects.toThrow('invalid_response');
});
it.each(['registrableDomain','isSubdomain','isRegistered','lookupError'])('rejects missing Wishlist field %s in an otherwise valid wish page',key=>{
  const query=portfolioQuery({filter:'wish'});
  const valid=wishlistItem();
  expect(readPortfolio(portfolioWire([valid],1,{filter:'wish'}),query).items).toEqual([valid]);
  const item:Record<string,unknown>={...valid};delete item[key];
  expect(()=>readPortfolio(portfolioWire([item as typeof valid],1,{filter:'wish'}),query)).toThrow('invalid_response');
});
it('preserves actual parsed whitespace SSL issuer through HTTP fixture and fetch',async()=>{
  const sample=portfolioFixtures.ssl_whitespace;
  const response=sample.response as {items:Array<{ssl:{issuer:string}}>};
  expect(response.items[0].ssl.issuer).toBe(' ');
  const control=structuredClone(response);control.items[0].ssl.issuer='Test CA';
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(bytes(control)));
  expect((await fetchPortfolio(sample.request)).items[0].ssl?.issuer).toBe('Test CA');
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(bytes(response)));
  expect((await fetchPortfolio(sample.request)).items[0].ssl?.issuer).toBe(' ');
});
it.each([undefined,null,1,false,{}])('rejects absent or non-string SSL issuer %s',async issuer=>{
  const sample=structuredClone(portfolioFixtures.ssl_whitespace.response) as {items:Array<{ssl:Record<string,unknown>}>};
  if(issuer===undefined)delete sample.items[0].ssl.issuer;else sample.items[0].ssl.issuer=issuer;
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(bytes(sample)));
  await expect(fetchPortfolio()).rejects.toThrow('invalid_response');
});
it('requires Wishlist-specific fields/sign and rejects mode mixing',()=>{
  for(const patch of [{id:9},{id:-Number.MAX_SAFE_INTEGER-1},{isRegistered:0},{isSubdomain:null},{lookupError:'false'},{groups:[1]},{ssl:{}},{addedAt:'10.12.2026'}]){
    const item={...wishlistItem(),...patch};expect(()=>readPortfolio({...portfolioWire([],0,{filter:'wish'}),items:[item],total:1},portfolioQuery({filter:'wish'}))).toThrow('invalid_response');
  }
  expect(()=>readPortfolio(portfolioWire([wishlistItem()]),portfolioQuery())).toThrow('invalid_response');
  expect(()=>readPortfolio(portfolioWire([trackedItem()],1,{filter:'wish'}),portfolioQuery({filter:'wish'}))).toThrow('invalid_response');
});
it('permits missing echo only in legacy wish without group, validating any fields that exist',()=>{
  const response={items:[wishlistItem()],total:1,limit:50,offset:0};
  expect(readPortfolio(response,portfolioQuery({filter:'wish'})).querySource).toBe('legacy-request');
  expect(()=>readPortfolio(response,portfolioQuery({filter:'wish',group:11}))).toThrow('invalid_response');
  expect(()=>readPortfolio({...response,filter:'all'},portfolioQuery({filter:'wish'}))).toThrow('invalid_response');
  expect(()=>readPortfolio({...response,q:null},portfolioQuery({filter:'wish'}))).toThrow('invalid_response');
  expect(readPortfolio({...response,filter:'wish'},portfolioQuery({filter:'wish'})).querySource).toBe('legacy-request');
});
it('accepts extra fields and empty past-last pages without fabricating totals',()=>{
  expect(readPortfolio({...portfolioWire([],50,{offset:50}),future:'ignored'},portfolioQuery({offset:50})).total).toBe(50);
  expect(readPortfolio(portfolioWire(),portfolioQuery()).total).toBe(0);
});

// Exact Python str.strip character set, including controls that JS trim omits.
it.each([9,10,11,12,13,28,29,30,31,32,0x85,0xa0,0x1680,
  0x2000,0x2001,0x2002,0x2003,0x2004,0x2005,0x2006,0x2007,0x2008,0x2009,0x200a,
  0x2028,0x2029,0x202f,0x205f,0x3000])('preserves query control/space parity U+%s', code => {
  const char = String.fromCodePoint(code);
  expect(portfolioQuery({ q: char + 'a' + char + 'b' + char }).q).toBe('a' + char + 'b');
  expect(portfolioQuery({ q: char.repeat(2) }).q).toBe('');
  expect(portfolioQuery({ q: '\ufeffa\ufeff' }).q).toBe('\ufeffa\ufeff');
});

import { afterEach, expect, it, vi } from 'vitest';
import { requestResponse } from './api';
import { ApiError, presentError, readRetryAfter } from './api-error';
import { messages as ru } from '../locales/ru';
import { messages as en } from '../locales/en';
afterEach(()=>vi.unstubAllGlobals());
it.each(['1','5','60','05'])('preserves valid Retry-After %s and machine code/status',async header=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(JSON.stringify({error:'rate_limited'}),{status:429,headers:{'Retry-After':header}})));
 await expect(requestResponse('/add',{method:'POST',body:'{}'})).rejects.toMatchObject({status:429,code:'rate_limited',message:'rate_limited',retryAfter:Number(header)});
 expect(fetch).toHaveBeenCalledTimes(1);
});
it.each([null,'','0','-1','1.5','NaN','Wed, 21 Oct 2015 07:28:00 GMT','999999999999999999999'])('ignores malformed retry header %s',header=>{
 expect(readRetryAfter(header)).toBeNull();
 expect(presentError(new ApiError(429,'rate_limited',readRetryAfter(header)),en,'fallback')).toBe(en.rateLimited+' '+en.rateRetry);
});
it.each([['ru',ru],['en',en]] as const)('presents exact rate statuses only in %s',(_lang,m)=>{
 expect(presentError(new ApiError(503,'rate_limit_unavailable',5),m,'fallback')).toBe(m.rateUnavailable+' '+m.rateWait.replace('{seconds}','5'));
 expect(presentError(new ApiError(503,'queue_unavailable',5),m,'fallback')).toBe('fallback');
 expect(presentError(new ApiError(503,'rate_limited',5),m,'fallback')).toBe('fallback');
 expect(presentError(new Error('rate_limited'),m,'fallback')).toBe('fallback');
});
it.each([[401,'unauthorized'],[503,'queue_unavailable'],[400,'invalid_payload'],[413,'file_too_large'],[503,'import_failed']])('preserves non-rate error contract %s/%s',async(status,code)=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(JSON.stringify({error:code}),{status:Number(status)})));
 await expect(requestResponse('/import')).rejects.toMatchObject({status,code,retryAfter:null});
});
it('handles malformed error JSON/body without inventing success',async()=>{
 for(const body of ['broken','null','{"error":17}']){
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(body,{status:503,headers:{'Retry-After':'bad'}})));
  await expect(requestResponse('/export')).rejects.toMatchObject({status:503,code:'HTTP 503',retryAfter:null});
 }
});
it.each([['ru',ru],['en',en]] as const)('preserves ambiguous commit code and localized outcome in %s',async(_lang,m)=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(JSON.stringify({error:'commit_unknown'}),{status:503})));
 let reason:unknown;try{await requestResponse('/add',{method:'POST',body:'{}'});}catch(error){reason=error;}
 expect(reason).toMatchObject({status:503,code:'commit_unknown'});
 expect(presentError({reason},m,'fallback')).toBe(m.commitUnknown);
 expect(presentError(new ApiError(400,'commit_unknown',null),m,'fallback')).toBe('fallback');
 expect(fetch).toHaveBeenCalledTimes(1);
});

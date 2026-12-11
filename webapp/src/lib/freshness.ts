export const STATES = ['never','available','stale','failed','partial','negative','unknown'] as const;
export const SCHEDULES = ['scheduled','due','not_scheduled','disabled','unknown'] as const;
export const ERRORS = ['timeout','rate_limited','unavailable','invalid_response','partial','disabled','invalid_domain','not_found','unknown_error'] as const;
export type Observation = {target:string;scope:'registrable'|'original';lastSuccessAt:string|null;lastAttemptAt:string|null;nextCheckAt:string|null;state:typeof STATES[number];schedule:typeof SCHEDULES[number];work:`pending`|'unknown';error:{code:typeof ERRORS[number]}|null};
export type Freshness = {version:1;asOf:string;displayTimezone:string;whois:Observation;dns:Observation;ssl:Observation;email:Observation};
function bad():never {throw new Error('invalid_response');}
function object(x:unknown):Record<string,unknown> {if(!x||typeof x!=='object'||Array.isArray(x))bad();return x as Record<string,unknown>;}
function text(x:unknown):string {if(typeof x!=='string'||!x.trim())bad();return x as string;}
function one<T extends string>(x:unknown, values:readonly T[]):T {if(typeof x!=='string'||!values.includes(x as T))bad();return x as T;}
function timestamp(x:unknown):string|null {if(x===null)return null;const s=text(x);if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|\+00:00)$/.test(s)||Number(s.slice(0,4))<1||!Number.isFinite(Date.parse(s))||new Date(s).toISOString().slice(0,19)!==s.slice(0,19))bad();return s;}
function observation(value:unknown, scope:'registrable'|'original', name:string, asOf:string, negative=false):Observation {
 const o=object(value),target=text(o.target);if(target.length>253||!target.split('.').every(label=>/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label))||o.scope!==scope||(scope==='original'?target!==name:target!==name&&!name.endsWith('.'+target)))bad();
 const state=one(o.state,STATES),lastSuccessAt=timestamp(o.lastSuccessAt),lastAttemptAt=timestamp(o.lastAttemptAt),nextCheckAt=timestamp(o.nextCheckAt);
 const error=o.error===null?null:{code:one(object(o.error).code,ERRORS)};
 if(state==='available'||state==='stale'&&!error){if(!lastSuccessAt||!lastAttemptAt||Date.parse(lastSuccessAt)!==Date.parse(lastAttemptAt)||Date.parse(lastAttemptAt)>Date.parse(asOf)||error)bad();}
 if(state!=='unknown'&&((lastSuccessAt&&Date.parse(lastSuccessAt)>Date.parse(asOf))||(lastAttemptAt&&Date.parse(lastAttemptAt)>Date.parse(asOf))||(lastSuccessAt&&lastAttemptAt&&Date.parse(lastSuccessAt)>Date.parse(lastAttemptAt))))bad();
 if((state==='failed'&&(!lastAttemptAt||lastSuccessAt||!error))||(state==='partial'&&!lastAttemptAt)||(o.work===`pending`&&scope!=='registrable')||(state==='negative'&&!negative))bad();
 if(state==='never'&&(lastSuccessAt||lastAttemptAt||error)||state==='negative'&&(scope!=='original'||!lastAttemptAt||error)||state==='partial'&&error?.code!=='partial')bad();
 return {target,scope,lastSuccessAt,lastAttemptAt,nextCheckAt,state,schedule:one(o.schedule,SCHEDULES),work:one(o.work,[`pending`,'unknown']),error};
}
export function readFreshness(value:unknown,name:string):Freshness|null {
 if(value===undefined)return null;
 const o=object(value);if(o.version!==1)bad();const displayTimezone=text(o.displayTimezone),asOf=timestamp(o.asOf);if(asOf===null)bad();
 return {version:1,asOf,displayTimezone,whois:observation(o.whois,'registrable',name,asOf),dns:observation(o.dns,'original',name,asOf),ssl:observation(o.ssl,'original',name,asOf,true),email:observation(o.email,'original',name,asOf)};
}
export function formatObservationTime(value:string|null,timezone:string,language:string):string|null {
 if(value===null)return null;
 const date=new Date(value);if(!Number.isFinite(date.getTime()))return null;
 const options:Intl.DateTimeFormatOptions={year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23',timeZoneName:'shortOffset'};
 try{return new Intl.DateTimeFormat(language==='ru'?'ru-RU':'en-GB',{...options,timeZone:timezone}).format(new Date(value))+' ('+timezone+')';}
 catch{return date.toISOString().replace('T',' ').replace('Z','')+' (UTC)';}
}

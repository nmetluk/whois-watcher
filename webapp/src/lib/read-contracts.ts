import { readFreshness } from './freshness';
import type { WebAppDomain } from './api';
export const BUCKETS = ['0-30','30-90','90+','expired','nodata'] as const;
export type Distribution = Record<typeof BUCKETS[number], number>;
export type Risk = WebAppDomain & {id:number;name:string;unicode:string;health:number;daysLeft:number|null;noData:boolean;isWishlist:false;registrar:string|null};
export type Statistics = {totalDomains:number;withExpiry:number;withoutExpiry:number;expired:number;expiring7:number;expiring30:number;sslNear:number;noDmarc:number;silentWhois:number;wishlistCount:number;avgHealth:number|null;renewalBudget:null;distribution:Distribution;topRisks:Risk[]};
export type CalendarEntry = {id:number;domain:string;date:string;dateIso:string;daysLeft:number};
export type CalendarPage = {month:string;day:string|null;heat:Record<string,number>;agenda:CalendarEntry[];total:number;limit:number;offset:number};
export type AlertCategory = 'all'|'expiry'|'ssl'|'changes';
export type JournalCategory='expiry'|'ssl'|'changes'|'other';
export type JournalEntry = {id:number;domainId:number|null;domain:string;type:string;category:JournalCategory;daysBefore:number|null;text:string;at:string;atIso:string;unread:null};
export type JournalPage = {items:JournalEntry[];filter:AlertCategory;total:number;limit:number;offset:number;readStateSupported:false;unreadCount:null};
type Obj = Record<string,unknown>;
function bad():never {throw new Error('invalid_response');}
function obj(x:unknown):Obj {if(!x||typeof x!=='object'||Array.isArray(x))bad();return x as Obj;}
function num(x:unknown):number {if(!Number.isSafeInteger(x)||(x as number)<0)bad();return x as number;}
function signed(x:unknown):number {if(!Number.isSafeInteger(x))bad();return x as number;}
function str(x:unknown):string {if(typeof x!=='string')bad();return x as string;}
function id(x:unknown):number {const n=num(x);if(n===0)bad();return n;}
function list(x:unknown):unknown[] {if(!Array.isArray(x))bad();return x;}
function iso(x:unknown,pattern:RegExp):string {const s=str(x);if(!pattern.test(s))bad();return s;}
const DATE=/^\d{4}-\d{2}-\d{2}$/;
function dateIso(x:unknown):string {const s=iso(x,DATE),d=new Date(s+'T00:00:00Z');if(Number.isNaN(d.getTime())||d.toISOString().slice(0,10)!==s||Number(s.slice(0,4))<1)bad();return s;}
function timestamp(x:unknown):string {const s=str(x);if(!/^\d{4}-\d{2}-\d{2}T/.test(s)||Number.isNaN(Date.parse(s)))bad();return s;}
function page(o:Obj) {const total=num(o.total),limit=num(o.limit),offset=num(o.offset);if(limit<1||limit>200)bad();return {total,limit,offset};}
export function readStatistics(value:unknown):Statistics {
 const o=obj(value);const keys=['totalDomains','withExpiry','withoutExpiry','expired','expiring7','expiring30','sslNear','noDmarc','silentWhois','wishlistCount'] as const;
 const counts=Object.fromEntries(keys.map(k=>[k,num(o[k])])) as Pick<Statistics,typeof keys[number]>;
 const d=obj(o.distribution);const distribution=Object.fromEntries(BUCKETS.map(k=>[k,num(d[k])])) as Distribution;
 const avgHealth=o.avgHealth===null?null:num(o.avgHealth);if(avgHealth!==null&&avgHealth>100)bad();
 if(o.renewalBudget!==null || (counts.totalDomains===0)!==(avgHealth===null))bad();
 if(counts.withExpiry+counts.withoutExpiry!==counts.totalDomains||Object.values(distribution).reduce((a,b)=>a+b,0)!==counts.totalDomains||counts.expiring7>counts.expiring30||counts.expiring30>counts.withExpiry||distribution['0-30']!==counts.expiring30||distribution.expired!==counts.expired||distribution.nodata!==counts.withoutExpiry||[counts.sslNear,counts.noDmarc,counts.silentWhois].some(n=>n>counts.totalDomains))bad();
 const topRisks=list(o.topRisks).map(value=>{const r=obj(value);if(r.isWishlist!==false||typeof r.noData!=='boolean'||(r.registrar!==null&&typeof r.registrar!=='string'))bad();const health=num(r.health);if(health>=70)bad();return {freshness:readFreshness(r.freshness,str(r.name)),id:id(r.id),name:str(r.name),unicode:str(r.unicode),health,noData:r.noData as boolean,isWishlist:false as const,registrar:r.registrar as string|null,daysLeft:r.daysLeft===null?null:signed(r.daysLeft)};});
 if(topRisks.length>5||topRisks.length>counts.totalDomains)bad();
 return {...counts,avgHealth,renewalBudget:null,distribution,topRisks};
}
export function readCalendar(value:unknown):CalendarPage {
 const o=obj(value),p=page(o),month=iso(o.month,/^\d{4}-(0[1-9]|1[0-2])$/),day=o.day===null?null:dateIso(o.day);
 if(Number(month.slice(0,4))<1||Number(month.slice(0,4))>9998)bad();
 if(day&&!day.startsWith(month+'-'))bad();
 const heat=Object.fromEntries(Object.entries(obj(o.heat)).map(([k,v])=>{if(dateIso(k)!==k||!k.startsWith(month+'-'))bad();return[k,num(v)];}));
 const agenda=list(o.agenda).map(value=>{const r=obj(value);const itemDate=dateIso(r.dateIso);if(!itemDate.startsWith(month+'-')||(day&&itemDate!==day))bad();return {id:id(r.id),domain:str(r.domain),date:str(r.date),dateIso:itemDate,daysLeft:signed(r.daysLeft)};});
 if(agenda.length>p.limit||agenda.length>p.total)bad();return {month,day,heat,agenda,...p};
}
export function readJournal(value:unknown):JournalPage {
 const o=obj(value),p=page(o);if(o.readStateSupported!==false||o.unreadCount!==null||!['all','expiry','ssl','changes'].includes(str(o.filter)))bad();
 const items=list(o.items).map(value=>{const r=obj(value);if(r.unread!==null||!['expiry','ssl','changes','other'].includes(str(r.category)))bad();return{id:id(r.id),domainId:r.domainId===null?null:id(r.domainId),domain:str(r.domain),type:str(r.type),category:r.category as JournalCategory,daysBefore:r.daysBefore===null?null:signed(r.daysBefore),text:str(r.text),at:str(r.at),atIso:timestamp(r.atIso),unread:null};});
 if(items.length>p.limit||items.length>p.total||(o.filter!=='all'&&items.some(r=>r.category!==o.filter)))bad();return{items,...p,filter:o.filter as AlertCategory,readStateSupported:false,unreadCount:null};
}

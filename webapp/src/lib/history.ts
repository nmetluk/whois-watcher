import { requestResponse } from './api';

export const historySubsystems = [`whois`, `dns`, `ssl`, `email`] as const;
export type HistorySubsystem = typeof historySubsystems[number];
export type HistoryValue = string | number | boolean | null | string[] | number[] | {host:string;priority:number}[];
export type HistorySnapshot = {values:Record<string,HistoryValue>;complete:boolean;omittedItems:Record<string,number>;truncated:string[];unavailable:string[]};
export type HistoryItem = {id:string;eventId:string;observationId:string;version:1;subsystem:HistorySubsystem;kind:string;target:string;scope:'original'|'registrable';detectedAt:string;previousObservedAt:string|null;recordedAt:string;source:string;old:HistorySnapshot;new:HistorySnapshot;context:HistorySnapshot;completeness:boolean;queueState:string;deliveryState:string;reason:string|null;startedAt:string|null;finishedAt:string|null;acceptedAt:string|null;telegramMessageId:number|null;errorCode:string|null};
export type HistoryPage = {version:1;asOf:string;retainedFrom:string;retentionDays:number;domainId:number;original:string;coverage:'no_backfill';items:HistoryItem[];nextCursor:string|null};
const kinds:Record<HistorySubsystem,readonly string[]> = {
 whois:[`expires_at`,`registrar`,`ns`,`status`,`registrant_changed`,`privacy_changed`],
 dns:[`a_changed`,`aaaa_changed`,`ns_changed`,`ns_mismatch_detected`,`ns_mismatch_resolved`,`became_unreachable`,`became_reachable`],
 ssl:[`certificate_changed`,`became_unreachable`,`became_reachable`],
 email:[`mx_changed`,`spf_changed`,`dmarc_changed`,`dkim_changed`,`became_unreachable`,`became_reachable`],
};
const scopes:Record<HistorySubsystem,readonly string[]> = {
 whois:[`expires_at`,`registrar`,`name_servers`,`status`,`is_redacted`],
 dns:[`a_records`,`aaaa_records`,`ns_records`,`asn_set`,`is_reachable`,`resolution_state`,`ns_mismatch_active`],
 ssl:[`not_after`,`issuer_cn`,`issuer_o`,`is_reachable`],
 email:[`mx_records`,`spf_mode`,`spf_is_multiple`,`dmarc_policy`,`dmarc_subpolicy`,`dmarc_pct`,`dkim_selectors`,`is_reachable`],
};
const contextFields = [`changed_keys`,`ns_unchanged`,`old_ns`,`new_ns`,`whois_ns`,`error_code`,`incomplete`,`content_changed`,`values_not_stored`,`legacy_type`];
const allFields = [...new Set(Object.values(scopes).flat()),...contextFields,`registrant_identity`,`spf_content`];
const reasons = [`mute`,`toggle`,`blocked`,`same_ns`,`parent_route_not_supported`,`missing_subscription`,`provider_forbidden`,`provider_bad_request`,`network_unknown`,`cancelled`,`commit_unknown`,`local_render_error`,`queue_unavailable`,`queue_unknown`,`privacy_summary`];
const queueStates = [`not_requested`,`pending`,`job_returned`,`dedup_unconfirmed`,`enqueue_failed`,`enqueue_unknown`];
const deliveryStates = [`not_requested`,`awaiting`,`unknown`,`telegram_accepted`,`rejected`,`suppressed`];
const sources = [`unknown`,`dns`,`tls`,`rdap`,`whois`,`proxy_rdap`,`proxy_whois`,`proxy_whois_ru`,`proxy_none`];
const errorCodes = [`partial`,`unknown_error`,`invalid_domain`,`nxdomain`,`no_records`,`timeout`,`servfail`,`resolver_unreachable`,`disabled`,`internal_error`,`dns_unreachable`,`dns_error`,`parser_error`,`parse_error`,`network_error`,`connection_refused`,`connection_timeout`,`tls_handshake_failed`,`no_https`,`invalid_certificate`,`not_found`,`rate_limited`,`unavailable`,`unsupported_tld`];
const legacyTypes = [`expires_at`,`registrar`,`ns`,`status`,`registrant`,`registrant_privacy_hidden`,`registrant_privacy_revealed`,`a_changed`,`aaaa_changed`,`ns_changed`,`ns_mismatch_detected`,`ns_mismatch_resolved`,`became_unreachable`,`became_reachable`,`issuer_changed`,`not_after_changed`,`mx_changed`,`spf_changed`,`dmarc_changed`,`dkim_changed`];
function invalid():never {throw new Error('invalid_response');}
function object(value:unknown):Record<string,unknown> {if(!value||typeof value!=='object'||Array.isArray(value))invalid();return value as Record<string,unknown>;}
function closed(value:unknown,keys:readonly string[],required=true):Record<string,unknown> {const row=object(value);if(Object.keys(row).some(key=>!keys.includes(key))||(required&&keys.some(key=>!(key in row))))invalid();return row;}
function text(value:unknown,empty=false):string {if(typeof value!=='string'||(!empty&&!value.length)||new TextEncoder().encode(value).length>1024)invalid();return value;}
function domain(value:unknown):string {const name=text(value);if(name.length>253||name.split('.').length<2||name.split('.').some(label=>!(/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label))))invalid();return name;}
function member<T extends string>(value:unknown,allowed:readonly T[]):T {if(typeof value!=='string'||!allowed.includes(value as T))invalid();return value as T;}
function integer(value:unknown,min:number,max=Number.MAX_SAFE_INTEGER):number {if(typeof value!=='number'||!Number.isSafeInteger(value)||value<min||value>max)invalid();return value;}
function bool(value:unknown):boolean {if(typeof value!=='boolean')invalid();return value;}
function nullable<T>(value:unknown,read:(value:unknown)=>T):T|null {return value===null?null:read(value);}
function uuid(value:unknown):string {const result=text(value);if(!/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(result))invalid();return result;}
export function historyTime(value:unknown):string {const result=text(value);if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)$/.test(result)||!Number.isFinite(Date.parse(result))||new Date(result).toISOString().slice(0,19)!==result.slice(0,19))invalid();return result;}
function cursor(value:unknown):string {const result=text(value);if(!/^[A-Za-z0-9_-]{1,512}$/.test(result))invalid();return result;}
function strings(value:unknown):string[] {if(!Array.isArray(value)||value.length>256)invalid();return value.map(item=>text(item,true));}
function valueFor(field:string,value:unknown):HistoryValue {
 if(value===null)return null;
 if([`name_servers`,`status`,`a_records`,`aaaa_records`,`ns_records`,`dkim_selectors`,`old_ns`,`new_ns`,`whois_ns`].includes(field))return strings(value);
 if(field===`changed_keys`){const result=strings(value);if(!result.length||new Set(result).size!==result.length||result.some(key=>![`issuer`,`not_after`].includes(key)))invalid();return result;}
 if(field===`asn_set`){if(!Array.isArray(value)||value.length>256)invalid();return value.map(item=>integer(item,0));}
 if(field===`mx_records`){if(!Array.isArray(value)||value.length>256)invalid();return value.map(item=>{const row=closed(item,[`host`,`priority`]);return {host:text(row.host,true),priority:integer(row.priority,0,65535)};});}
 if([`is_redacted`,`is_reachable`,`ns_mismatch_active`,`spf_is_multiple`,`ns_unchanged`,`incomplete`,`content_changed`,`values_not_stored`].includes(field))return bool(value);
 if([`expires_at`,`not_after`].includes(field))return historyTime(value);
 if(field===`resolution_state`)return member(value,[`resolved`,`mx_only`,`no_dns`,`error`]);
 if(field===`spf_mode`)return member(value,[`fail`,`softfail`,`neutral`,`pass`,`none`,`permerror`,`temperror`]);
 if([`dmarc_policy`,`dmarc_subpolicy`].includes(field))return member(value,[`none`,`quarantine`,`reject`]);
 if(field===`dmarc_pct`)return integer(value,0,100);
 if(field===`error_code`)return member(value,errorCodes);
 if(field===`legacy_type`)return member(value,legacyTypes);
 return text(value,true); // issuer/registrar are literal wire strings, including whitespace.
}
function snapshot(value:unknown,allowed:readonly string[]):HistorySnapshot {
 const row=closed(value,[`values`,`complete`,`omittedItems`,`truncated`,`unavailable`]);
 const raw=closed(row.values,allowed,false);const values:Record<string,HistoryValue>={};
 Object.entries(raw).forEach(([key,value])=>{values[key]=valueFor(key,value);});
 const counts=closed(row.omittedItems,allFields,false);const omittedItems:Record<string,number>={};
 Object.entries(counts).forEach(([key,value])=>{omittedItems[key]=integer(value,0);});
 const metadata=(value:unknown)=>{const list=strings(value);if(new Set(list).size!==list.length||list.some(key=>!allFields.includes(key)))invalid();return list;};
 const truncated=metadata(row.truncated),unavailable=metadata(row.unavailable),complete=bool(row.complete);
 if(complete!==(!Object.keys(omittedItems).length&&!truncated.length&&!unavailable.length))invalid();
 return {values,complete,omittedItems,truncated,unavailable};
}
const itemKeys = [`id`,`eventId`,`observationId`,`version`,`subsystem`,`kind`,`target`,`scope`,`detectedAt`,`previousObservedAt`,`recordedAt`,`source`,`old`,`new`,`context`,`completeness`,`queueState`,`deliveryState`,`reason`,`startedAt`,`finishedAt`,`acceptedAt`,`telegramMessageId`,`errorCode`];
function item(value:unknown):HistoryItem {
 const row=closed(value,itemKeys);if(row.version!==1)invalid();
 const subsystem=member(row.subsystem,historySubsystems),kind=member(row.kind,kinds[subsystem]);
 const scope=member(row.scope,[`original`,`registrable`] as const);if(scope!==(subsystem===`whois`?`registrable`:`original`))invalid();
 const old=snapshot(row.old,scopes[subsystem]),next=snapshot(row.new,scopes[subsystem]),context=snapshot(row.context,contextFields);
 const completeness=bool(row.completeness);if(completeness!==(old.complete&&next.complete&&context.complete))invalid();
 const result:HistoryItem={id:uuid(row.id),eventId:uuid(row.eventId),observationId:uuid(row.observationId),version:1,subsystem,kind,target:domain(row.target),scope,detectedAt:historyTime(row.detectedAt),previousObservedAt:nullable(row.previousObservedAt,historyTime),recordedAt:historyTime(row.recordedAt),source:member(row.source,sources),old,new:next,context,completeness,queueState:member(row.queueState,queueStates),deliveryState:member(row.deliveryState,deliveryStates),reason:nullable(row.reason,v=>member(v,reasons)),startedAt:nullable(row.startedAt,historyTime),finishedAt:nullable(row.finishedAt,historyTime),acceptedAt:nullable(row.acceptedAt,historyTime),telegramMessageId:nullable(row.telegramMessageId,v=>integer(v,1)),errorCode:nullable(row.errorCode,v=>member(v,reasons))};
 if(result.deliveryState===`telegram_accepted`&&(!result.startedAt||!result.finishedAt||!result.acceptedAt||!result.telegramMessageId))invalid();
 if(result.deliveryState!==`telegram_accepted`&&(result.acceptedAt!==null||result.telegramMessageId!==null))invalid();
 if([`unknown`,`rejected`].includes(result.deliveryState)&&!result.startedAt)invalid();
 if(result.deliveryState===`rejected`&&(!result.reason||!result.finishedAt))invalid();
 if([`awaiting`,`suppressed`,`not_requested`].includes(result.deliveryState)&&result.startedAt!==null)invalid();
 if(new TextEncoder().encode(JSON.stringify({schemaVersion:1,old,new:next,context})).length>65536)invalid();
 return result;
}
export function readHistory(value:unknown,domainId:number,subsystem?:HistorySubsystem):HistoryPage {
 const row=closed(value,[`version`,`asOf`,`retainedFrom`,`retentionDays`,`domainId`,`original`,`coverage`,`items`,`nextCursor`]);
 if(row.version!==1||row.coverage!==`no_backfill`||integer(row.domainId,1)!==domainId||!Array.isArray(row.items)||row.items.length>100)invalid();
 const original=domain(row.original);
 const items=row.items.map(item);if(items.some(item=>item.scope==='original'?item.target!==original:original!==item.target&&!original.endsWith('.'+item.target)))invalid();if(subsystem&&items.some(item=>item.subsystem!==subsystem))invalid();if(new Set(items.map(item=>item.id)).size!==items.length)invalid();
 const nextCursor=nullable(row.nextCursor,cursor);if(nextCursor!==null&&!items.length)invalid();
 return {version:1,asOf:historyTime(row.asOf),retainedFrom:historyTime(row.retainedFrom),retentionDays:integer(row.retentionDays,1,365),domainId,original,coverage:`no_backfill`,items,nextCursor};
}
export async function fetchHistory(domainId:number,options:{cursor?:string;subsystem?:HistorySubsystem}={}):Promise<HistoryPage> {
 integer(domainId,1);const query=new URLSearchParams();
 if(options.cursor!==undefined)query.set('cursor',cursor(options.cursor));
 if(options.subsystem!==undefined)query.set('subsystem',member(options.subsystem,historySubsystems));
 const response=await requestResponse(`/domain/${domainId}/history${query.size?'?'+query:''}`);
 let raw:unknown;try{raw=await response.json();}catch{invalid();}
 return readHistory(raw,domainId,options.subsystem);
}
export async function fetchHistoryCsv(domainId:number,options:{partLimit?:number;partCursor?:string;subsystem?:HistorySubsystem}={}) {
 integer(domainId,1);const query=new URLSearchParams({kind:`history`,domainId:String(domainId)});
 if(options.subsystem!==undefined)query.set('subsystem',member(options.subsystem,historySubsystems));
 if(options.partLimit!==undefined)query.set('partLimit',String(integer(options.partLimit,1,10000)));
 if(options.partCursor!==undefined){if(options.partLimit===undefined)invalid();query.set('partCursor',cursor(options.partCursor));}
 const response=await requestResponse('/export?'+query);
 const filename=response.headers.get('Content-Disposition')?.match(/^attachment; filename="(history_\d+(?:_part)?\.csv)"$/)?.[1];
 const more=response.headers.get('X-History-Has-More'),next=response.headers.get('X-History-Next-Cursor');
 if(!filename||!response.headers.get('Content-Type')?.toLowerCase().startsWith('text/csv')||!['true','false'].includes(more??'')||(more==='true'&&(options.partLimit===undefined||!next))||(more==='false'&&next!==null)||filename!==`history_${domainId}${options.partLimit===undefined?'':'_part'}.csv`)invalid();
 const blob=await response.blob();if(blob.size<3||blob.size>16*1024*1024)invalid();
 const bom=new Uint8Array(await blob.slice(0,3).arrayBuffer());if(bom[0]!==239||bom[1]!==187||bom[2]!==191)invalid();
 return {blob,filename,hasMore:more==='true',nextCursor:next===null?null:cursor(next)};
}

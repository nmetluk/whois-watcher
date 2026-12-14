import { useCallback, useEffect, useRef, useState } from 'react';
import { getLanguage, useMessages } from '../locales';
import { ApiError, failure, presentError, type Failure } from '../lib/api-error';
import { fetchHistory, fetchHistoryCsv, historySubsystems, type HistoryItem, type HistorySnapshot, type HistorySubsystem } from '../lib/history';
import { formatObservationTime } from '../lib/freshness';
import { saveCsv } from '../lib/transfer';
import { useRead } from '../lib/useRead';

export function HistoryPanel({domainId,timezone}:{domainId:number;timezone:string}) {
 const m=useMessages();
 const [filter,setFilter]=useState<HistorySubsystem|''>('');
 const [cursor,setCursor]=useState<string|undefined>();
 const [previous,setPrevious]=useState<(string|undefined)[]>([]);
 const fetcher=useCallback(()=>fetchHistory(domainId,{subsystem:filter||undefined,cursor}),[domainId,filter,cursor]);
 const {data,loading,error,retry}=useRead(fetcher);
 const unavailable=!!error&&error.reason instanceof ApiError&&error.reason.status===501;
 const names={whois:m.historyWhois,dns:m.historyDns,ssl:m.historySsl,email:m.historyEmail};
 return <section aria-label={m.historyTitle}>
 <h3>{m.historyTitle}</h3><p>{m.historyCoverage}</p><p>{m.historyPrivate}</p>
 <label>{m.historyAll}<select aria-label={m.historyAll} value={filter} onChange={event=>{setFilter(event.target.value as HistorySubsystem|'');setCursor(undefined);setPrevious([]);}}>
 <option value="">{m.historyAll}</option>{historySubsystems.map(key=><option key={key} value={key}>{names[key]}</option>)}
 </select></label>
 <button className="pv-btn" disabled={loading} onClick={retry}>{m.historyReload}</button>
 {loading&&<p role="status">{m.historyLoading}</p>}
 {error&&<p role="alert">{unavailable?m.historyUnavailable:presentError(error,m,m.historyError)} <button className="pv-btn" onClick={retry}>{m.retry}</button></p>}
 {data&&<>
 {!data.items.length&&<p>{m.historyEmpty}</p>}
 {data.items.map(item=><HistoryEvent key={item.id} item={item} timezone={timezone} original={data.original}/>)}
 <button className="pv-btn" disabled={!previous.length||loading} onClick={()=>{setCursor(previous[previous.length-1]);setPrevious(previous.slice(0,-1));}}>{m.historyPrev}</button>
 <button className="pv-btn" disabled={!data.nextCursor||loading} onClick={()=>{if(data.nextCursor){setPrevious([...previous,cursor]);setCursor(data.nextCursor);}}}>{m.historyNext}</button>
 <HistoryExport key={`${domainId}:${filter}`} domainId={domainId} subsystem={filter||undefined}/>
 </>}
 </section>;
}
function HistoryEvent({item,timezone,original}:{item:HistoryItem;timezone:string;original:string}) {
 const m=useMessages();const time=(value:string|null)=>formatObservationTime(value,timezone,getLanguage())??m.historyMissing;
 return <article className="tg-card" style={{padding:14,marginTop:12}}>
 <h4>{m.historyKinds[item.kind as keyof typeof m.historyKinds]}</h4><p>{item.scope==='registrable'&&item.target!==original?m.historyParent:item.subsystem.toUpperCase()} · {item.target}</p>
 <dl><dt>{m.historyObserved}</dt><dd>{time(item.detectedAt)}</dd><dt>{m.historyPrevious}</dt><dd>{time(item.previousObservedAt)}</dd><dt>{m.historyRecorded}</dt><dd>{time(item.recordedAt)}</dd><dt>{m.historySource}</dt><dd>{item.source}</dd></dl>
 <Snapshot label={m.historyOld} value={item.old}/><Snapshot label={m.historyNew} value={item.new}/><Snapshot label={m.historyContext} value={item.context}/>
 <p>{m.historyDelivery[item.deliveryState as keyof typeof m.historyDelivery]}</p><p>{m.historyQueue[item.queueState as keyof typeof m.historyQueue]}</p>{item.reason&&<p>{m.historyReasons[item.reason as keyof typeof m.historyReasons]}</p>}
 </article>;
}
function Snapshot({label,value}:{label:string;value:HistorySnapshot}) {
 const m=useMessages();
 return <details><summary>{label}</summary>{!value.complete&&<p>{m.historyIncomplete}</p>}
 <dl>{Object.entries(value.values).map(([field,data])=><div key={field}><dt>{m.historyFields[field as keyof typeof m.historyFields]}</dt><dd style={{overflowWrap:'anywhere',whiteSpace:'pre-wrap'}}>{field==='changed_keys'&&Array.isArray(data)?data.map(key=>key==='issuer'?m.historyChangedIssuer:m.historyFields.not_after).join(', '):data===null?m.historyUnknown:typeof data==='boolean'?(data?m.historyYes:m.historyNo):JSON.stringify(data)}</dd></div>)}</dl>
 {!!value.unavailable.length&&<p>{m.historyUnknown}: {value.unavailable.map(key=>m.historyFields[key as keyof typeof m.historyFields]).join(', ')}</p>}
 {Object.keys(value.omittedItems).length>0&&<p>{m.historyIncomplete}: {JSON.stringify(value.omittedItems)}</p>}
 </details>;
}
function HistoryExport({domainId,subsystem}:{domainId:number;subsystem?:HistorySubsystem}) {
 const m=useMessages();const mounted=useRef(false),pending=useRef(false);
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
 const [busy,setBusy]=useState(false),[error,setError]=useState<Failure>(false);
 const [size,setSize]=useState('100'),[next,setNext]=useState<string|null>(null);
 const [result,setResult]=useState<'full'|'more'|'last'|null>(null);
 const run=async(part:boolean,continuation=false)=>{
  if(pending.current)return;
  pending.current=true;setBusy(true);setError(false);setResult(null);
  try {
   const downloaded=await fetchHistoryCsv(domainId,{subsystem,...(part?{partLimit:Number(size),...(continuation&&next?{partCursor:next}:{})}:{})});
   if(!mounted.current)return;
   saveCsv(downloaded.blob,downloaded.filename);setNext(downloaded.nextCursor);setResult(part?(downloaded.hasMore?'more':'last'):'full');
  }catch(reason){if(mounted.current)setError(failure(reason));}
  finally{pending.current=false;if(mounted.current)setBusy(false);}
 };
 const tooLarge=error&&error.reason instanceof ApiError&&error.reason.code==='history_export_too_large';
 return <div><button className="pv-btn" disabled={busy} onClick={()=>void run(false)}>{m.historyExport}</button>
 <label>{m.historyPartSize}<input type="number" min="1" max="10000" value={size} disabled={busy} onChange={event=>{setSize(event.target.value);setNext(null);setResult(null);}}/></label>
 <button className="pv-btn" disabled={busy} onClick={()=>void run(true)}>{m.historyExportParts}</button>
 {next&&<button className="pv-btn" disabled={busy} onClick={()=>void run(true,true)}>{m.historyExportNext}</button>}
 {busy&&<p role="status">{m.historyExporting}</p>}
 {error&&<p role="alert">{tooLarge?m.historyExportLarge:presentError(error,m,m.historyExportError)}</p>}
 {result&&<p role="status">{m.historyFileReady} {result==='more'?m.historyPartMore:result==='last'?m.historyPartLast:''}</p>}
 </div>;
}

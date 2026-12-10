import { failure, presentError, type Failure } from '../lib/api-error';
import {useCallback,useEffect,useRef,useState} from 'react';
import {getLanguage,useMessages} from '../locales';
import {fetchAlerts,fetchDomain} from '../lib/api';
import {useRead} from '../lib/useRead';
import {ReadPages,ReadState} from '../components/ReadState';
import type {WebAppDomain} from '../lib/api';
import type {AlertCategory} from '../lib/read-contracts';
export function AlertsScreen({onOpenDomain}:{onOpenDomain:(d:WebAppDomain)=>void;toast?:(message:string)=>void}) {
 const m=useMessages(),[filter,setFilter]=useState<AlertCategory>('all'),[offset,setOffset]=useState(0);
 const fetcher=useCallback(()=>fetchAlerts(filter,offset),[filter,offset]);
 const {data,loading,error,retry}=useRead(fetcher, data => { if (data.offset===offset&&offset>0&&offset>=data.total) setOffset(Math.max(0,Math.ceil(data.total/50)-1)*50); });
 const [opening,setOpening]=useState<number|null>(null),[openError,setOpenError]=useState<Failure>(false);
 // Recheck current ownership before navigation; scope changes/unmount invalidate replies.
 const generation=useRef(0), busy=useRef(false);
 useEffect(()=>{const epoch=generation;return()=>{epoch.current++;};},[filter,offset]);

 const changePage=(value:number)=>{generation.current++;busy.current=false;setOpening(null);setOpenError(false);setOffset(value);};
 const open=useCallback(async(id:number)=>{if(busy.current)return;busy.current=true;const request=generation.current;setOpening(id);setOpenError(false);try{const domain=await fetchDomain(id);if(request===generation.current)onOpenDomain(domain);}catch(e){if(request===generation.current)setOpenError(failure(e));}finally{if(request===generation.current){busy.current=false;setOpening(null);}}},[onOpenDomain]);
 const matching=data?.filter===filter&&data.offset===offset;
 return <div className="tg-pad tg-pad-b"><h2>{m.journalTitle}</h2><p>{m.journalHelp}</p><p>{m.journalReadUnavailable}</p><div className="tg-chips">{(['all','expiry','ssl','changes'] as const).map((f,i)=><button className="tg-chip2" key={f} aria-pressed={filter===f} onClick={()=>{setFilter(f);changePage(0);}}>{m.journalCategories[i]}</button>)}</div>{loading||(!matching&&!error)?<ReadState retry={retry}/>:error||!data?<ReadState error={error || true} retry={retry}/>:<>{openError&&<p role="alert">{presentError(openError,m,m.journalNoDomain)}</p>}{!data.items.length&&<p>{m.readsEmpty}</p>}<ReadPages offset={offset} limit={data.limit} total={data.total} count={data.items.length} change={changePage}/>{data.items.map(a=><article className="tg-alert" key={a.id}><div><b>{a.domain}</b><p>{a.text}</p><time dateTime={a.atIso}>{new Date(a.atIso).toLocaleString(getLanguage(),{timeZone:'UTC'})} UTC</time>{a.domainId===null?<p>{m.journalNoDomain}</p>:<button className="pv-btn" disabled={opening!==null} onClick={()=>void open(a.domainId!)}>{m.tabDomains}: {a.domain}</button>}</div></article>)}</>}</div>;
}

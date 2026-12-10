import { presentError, type Failure } from '../lib/api-error';
import { useEffect, useRef, useState } from 'react';
import { useMessages } from '../locales';
import { fetchPortfolioCsv, saveCsv, uploadPortfolio } from '../lib/transfer';
import type { ImportSummary } from '../lib/transfer';
export function ImportScreen() {
 const m=useMessages();
 const [rateFailure,setRateFailure]=useState<Failure>(false);
 const [file,setFile]=useState<File|null>(null),[pending,setPending]=useState(false);
 const [summary,setSummary]=useState<ImportSummary|null>(null),[error,setError]=useState<string|null>(null),[download,setDownload]=useState(false);
 const generation=useRef(0),active=useRef(true),busy=useRef(false);
 useEffect(()=>{active.current=true; const epoch = generation; return()=>{active.current=false;epoch.current++;};},[]);
 function failure(e:unknown) {const f=e as {status?:number;message?:string};return f.status===401?'auth':f.message || 'error';}
 function errorText(){if(error==='auth')return m.telegramRequired;if(error==='file_too_large'||error==='too_many_records')return m.transferTooLarge;if(error==='queue_unavailable')return m.transferQueue;if(error==='import_failed')return m.transferRollback;if(error==='empty_file'||error==='binary_file'||error==='malformed_csv'||error==='invalid_encoding'||error==='unsupported_content_type')return m.transferInvalid;if(error==='no_file')return m.transferNoFile;return m.transferLoadFailed;}
 async function run(exporting=false){
  if(busy.current)return;if(!exporting&&!file){setError('no_file');setRateFailure(false);return;}
  busy.current=true;const id=++generation.current;setPending(true);setError(null);setRateFailure(false);setDownload(false);setSummary(null);
  try{if(exporting){const {blob,filename}=await fetchPortfolioCsv();if(active.current&&id===generation.current){saveCsv(blob,filename);setDownload(true);}}
   else{const result=await uploadPortfolio(file!);if(active.current&&id===generation.current)setSummary(result);}}
  catch(e){if(active.current&&id===generation.current){setRateFailure({reason:e});setError(failure(e));}}
  finally{busy.current=false;if(active.current)setPending(false);}
 }
 const rows=summary?[[m.transferAdded,summary.added],[m.transferPendingAdded,summary.added_pending],[m.transferExisting,summary.already_tracked],[m.transferLimit,summary.limit_reached],[m.transferInvalidCount,summary.invalid],[m.transferDuplicates,summary.duplicates_in_file],[m.transferTotal,summary.total]]:[];
 return <div className="tg-pad tg-pad-b"><h2>{m.transferTitle}</h2><p>{m.transferHelp}</p>
 <section className="tg-card group-form"><label>{m.transferFile}<input type="file" accept=".txt,.csv,text/plain,text/csv" onChange={event=>{generation.current++;setFile(event.target.files?.[0]||null);setSummary(null);setError(null);setRateFailure(false);setDownload(false);}}/></label>{file&&<p>{file.name} · {file.size} {m.transferBytes}</p>}<button className="pv-btn pv-btn-primary" disabled={pending} onClick={()=>run()}>{pending?m.transferPending:m.transferImport}</button></section>
 {error&&<p role="alert">{presentError(rateFailure,m,errorText())}</p>}{summary&&<section className="tg-card group-card" aria-label={m.transferResult}><h3>{m.transferResult}</h3>{rows.map(([label,count])=><p key={String(label)}>{label}: {count}</p>)}{summary.errors.length>0&&<><h4>{m.transferErrors}</h4>{summary.errors.map((e,i)=><p key={i}>{m.transferPosition} {e.position}: {e.domain} — {e.code==='limit_reached'?m.transferLimit:m.transferInvalidCount}</p>)}</>}</section>}
 <section className="tg-card group-card"><p>{m.transferExportHelp}</p><button className="pv-btn" disabled={pending} onClick={()=>run(true)}>{m.transferExport}</button>{download&&<p role="status">{m.transferDownloadStarted}</p>}</section>
 </div>;
}

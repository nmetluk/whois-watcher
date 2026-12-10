import {useCallback,useEffect,useState} from 'react';
import {useMessages} from '../locales';
import {fetchCalendar} from '../lib/api';
import {useRead} from '../lib/useRead';
import {ReadPages,ReadState} from '../components/ReadState';
import type {WebAppDomain} from '../lib/api';
export function CalendarScreen({onOpenDomain}:{onOpenDomain:(d:WebAppDomain)=>void;toast?:(message:string)=>void}) {
 const m=useMessages(),now=new Date();
 const [month,setMonth]=useState(()=>`${now.getUTCFullYear()}-${String(now.getUTCMonth()+1).padStart(2,'0')}`),[day,setDay]=useState<string|null>(null),[offset,setOffset]=useState(0);
 const fetcher=useCallback(()=>fetchCalendar(month,day,offset),[month,day,offset]);
 const {data,loading,error,retry}=useRead(fetcher);
 useEffect(()=>{if(!loading&&!error&&data&&data.offset===offset&&offset>0&&offset>=data.total)setOffset(Math.max(0,Math.ceil(data.total/50)-1)*50);},[data,offset,loading,error]);
 const [year,mon]=month.split('-').map(Number);
 const first=new Date(month+'-01T00:00:00Z'),start=(first.getUTCDay()+6)%7;
 const count=new Date(Date.UTC(year,mon,0)).getUTCDate();
 const change=(value:string)=>{if(/^\d{4}-(0[1-9]|1[0-2])$/.test(value)&&Number(value.slice(0,4))>=1&&Number(value.slice(0,4))<=9998){setMonth(value);setDay(null);setOffset(0);}};
 const move=(delta:number)=>{let y=year,n=mon+delta;if(n===0){n=12;y--;}if(n===13){n=1;y++;}change(`${String(y).padStart(4,'0')}-${String(n).padStart(2,'0')}`);};
 const matching=data?.month===month&&data.day===day&&data.offset===offset;
 return <div className="tg-pad tg-pad-b"><h2>{m.calendarTitle}</h2><div style={{display:'flex',alignItems:'center',gap:8,flexWrap:'wrap'}}><button className="pv-btn" aria-label={m.calendarPrevious} disabled={month==='0001-01'} onClick={()=>move(-1)}>‹</button><label>{m.calendarMonth} <input aria-label={m.calendarMonth} type="month" min="0001-01" max="9998-12" value={month} onChange={e=>change(e.target.value)}/></label><button className="pv-btn" aria-label={m.calendarNext} disabled={month==='9998-12'} onClick={()=>move(1)}>›</button></div>{loading||(!matching&&!error)?<ReadState retry={retry}/>:error||!data?<ReadState error={error || true} retry={retry}/>:<><div className="tg-cal-grid">{m.calendarDays.map(d=><span key={d}>{d}</span>)}{Array.from({length:start},(_,i)=><span key={'blank'+i}/>)}{Array.from({length:count},(_,i)=>{const dd=i+1,iso=month+'-'+String(dd).padStart(2,'0'),n=data.heat[iso]??0;return <button key={dd} type="button" aria-label={`${iso}: ${n}`} aria-pressed={day===iso} className={'tg-cal-cell'+(n?' has heat-2':'')} onClick={()=>{setDay(day===iso?null:iso);setOffset(0);}}>{dd}{n>0&&<small> · {n}</small>}</button>;})}</div><button className="pv-btn" aria-pressed={day===null} onClick={()=>{setDay(null);setOffset(0);}}>{m.calendarAll}</button>{!data.agenda.length&&<p>{m.calendarEmpty}</p>}<ReadPages offset={offset} limit={data.limit} total={data.total} count={data.agenda.length} change={setOffset}/>{data.agenda.map(a=><button className="tg-irow tap" key={a.id} onClick={()=>onOpenDomain({id:a.id,name:a.domain,unicode:a.domain})}>{a.dateIso} · {a.domain}</button>)}</>}<p>{m.calendarPlanned}</p></div>;
}

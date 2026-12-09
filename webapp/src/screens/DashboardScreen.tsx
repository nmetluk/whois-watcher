import {useMessages} from '../locales';
import {fetchDashboard} from '../lib/api';
import {useRead} from '../lib/useRead';
import {BUCKETS} from '../lib/read-contracts';
import {ReadState} from '../components/ReadState';
import {DomainRow} from '../components/DomainRow';
import {Ring} from '../components/Ring';
import type {WebAppDomain} from '../lib/api';
import type {PortfolioFilter} from '../lib/portfolio';
export function DashboardScreen({onOpenDomain,goToListWithFilter}:{onOpenDomain:(d:WebAppDomain)=>void;goToListWithFilter:(filter:PortfolioFilter)=>void;toast?:(message:string)=>void}) {
 const m=useMessages(),{data,loading,error,retry}=useRead(fetchDashboard);
 if(loading||error||!data)return <ReadState error={error} retry={retry}/>;
 const kpis=[['all',m.dashboardAll,data.totalDomains],['soon',m.dashboardSoon,data.expiring30],['ssl_near',m.dashboardSSL,data.sslNear],['no_dmarc',m.dashboardDmarc,data.noDmarc]] as const;
 return <div className="tg-pad tg-pad-b"><section className="tg-card" style={{padding:16}}><h2>{m.statsHealth}</h2>{data.avgHealth===null?<p>{m.statsEmpty}</p>:<Ring value={data.avgHealth} size={92} stroke={9} label="/ 100"/>}</section><div className="tg-kpis">{kpis.map(([filter,label,count])=><button type="button" className="tg-kpi" key={filter} onClick={()=>goToListWithFilter(filter)}><span className="tg-kpi-lbl">{label}</span> <b className="tg-kpi-val">{count}</b></button>)}</div><section className="tg-card" style={{padding:16}}><h3>{m.statsDistribution}</h3>{BUCKETS.map((k,i)=><p key={k}>{m.statsBuckets[i]}: {data.distribution[k]}</p>)}<p>{m.statsBudget}</p></section>{data.topRisks.length>0&&<section className="tg-card"><h3>{m.statsRisks}</h3>{data.topRisks.map(d=><DomainRow key={d.id} d={d} onOpen={onOpenDomain}/>)}</section>}</div>;
}

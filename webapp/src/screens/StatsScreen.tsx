import {useMessages} from '../locales';
import {fetchStatistics} from '../lib/api';
import {useRead} from '../lib/useRead';
import {ReadState} from '../components/ReadState';
import {BUCKETS} from '../lib/read-contracts';
export function StatsScreen() {
 const m=useMessages(),{data,loading,error,retry}=useRead(fetchStatistics);
 if(loading||error||!data)return <ReadState error={error} retry={retry}/>;
 const counters=[data.totalDomains,data.withExpiry,data.withoutExpiry,data.expired,data.expiring7,data.expiring30,data.sslNear,data.noDmarc,data.silentWhois,data.wishlistCount];
 return <div className="tg-pad tg-pad-b"><h2>{m.statsTitle}</h2>{data.totalDomains===0&&<p>{m.statsEmpty}</p>}<dl className="tg-card" style={{padding:16}}>{counters.map((n,i)=><div className="tg-irow" key={i}><dt>{m.statsMetrics[i]}</dt><dd>{n}</dd></div>)}<div className="tg-irow"><dt>{m.statsHealth}</dt><dd>{data.avgHealth===null?m.statsUnknown:data.avgHealth}</dd></div></dl><p>{m.statsWishlistSeparate}</p><section className="tg-card" style={{padding:16}}><h3>{m.statsDistribution}</h3>{BUCKETS.map((k,i)=><p key={k}>{m.statsBuckets[i]}: {data.distribution[k]}</p>)}</section><p>{m.statsBudget}</p></div>;
}

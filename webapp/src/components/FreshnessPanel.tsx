import { getLanguage, useMessages } from '../locales';
import { formatObservationTime, type Freshness } from '../lib/freshness';
export function FreshnessPanel({ value, section }: {value?:Freshness|null;section?:'whois'|'dns'|'ssl'|'email'}) {
 const m=useMessages();
 if(!value)return <p className="tg-hint">{m.freshnessUnavailable}</p>;
 const keys=section?[section]:['whois','dns','ssl','email'] as const;
 const time=(stamp:string|null)=>formatObservationTime(stamp,value.displayTimezone,getLanguage())??m.freshnessMissing;
 return <section className="tg-pad" aria-label={m.freshnessTitle}><h3>{m.freshnessTitle}</h3>{keys.map(key=>{const row=value[key];return <div key={key}>
 <b>{key.toUpperCase()} · {row.target}</b><p>{m.freshnessStates[row.state]}</p>
 <dl><dt>{key==='ssl'?m.freshnessCertificate:m.freshnessSuccess}</dt><dd>{time(row.lastSuccessAt)}</dd><dt>{m.freshnessAttempt}</dt><dd>{time(row.lastAttemptAt)}</dd><dt>{m.freshnessNext}</dt><dd>{time(row.nextCheckAt)} · {m.freshnessSchedules[row.schedule]}</dd></dl>
 {row.error&&<p>{m.freshnessErrors[row.error.code]}</p>}{row.work===`pending`&&<p>{m.freshnessPending}</p>}{row.schedule==='disabled'&&<p>{m.freshnessDisabled}</p>}
 </div>;})}</section>;
}

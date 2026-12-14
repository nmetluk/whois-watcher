import { HistoryPanel } from '../components/HistoryPanel';
import { FreshnessPanel } from '../components/FreshnessPanel';
import { failure, presentError, type Failure } from '../lib/api-error';
import { useMessages } from '../locales';
/* eslint-disable @typescript-eslint/no-explicit-any */
/* Карточка домена — порт design/webapp/v1/app/screen-domain.jsx (TASK-0087).
   Данные из /api/webapp/domain/{id}; история — отдельное scoped чтение.
   Поддомены — реальные имена из subdomain_enum_cache. */
import React, { useEffect, useMemo, useState } from 'react';
import { Icon } from '../components/Icon';
import { Ring } from '../components/Ring';
import { IRow } from '../components/IRow';
import { Check } from '../components/Check';
import { DomainGroupsPanel } from '../components/DomainGroupsPanel';
import { statusOf, daysText } from '../lib/domain';
import { DomainSettingsPanel } from '../components/DomainSettingsPanel';
import { fetchDomain, addDomain, type WebAppDomain } from '../lib/api';
import type { Group } from '../lib/groups';

const BAD_FLAGS = ['clientHold', 'pendingDelete', 'redemptionPeriod'];

function plural(n: number, one: string, few: string, many: string): string {
  const m10 = n % 10, m100 = n % 100;
  if (m10 === 1 && m100 !== 11) return one;
  if (m10 >= 2 && m10 <= 4 && (m100 < 10 || m100 >= 20)) return few;
  return many;
}

const NoData: React.FC<{label:string; icon?:string; hint?:string}> = ({ label, icon = 'hourglass_empty', hint }) => (
  <div className="tg-empty2" style={{ padding: '50px 30px' }}>
    <Icon name={icon} /><b>{label}</b>
    {hint && <div style={{ fontSize: 13 }}>{hint}</div>}
  </div>
);

const QuickAct: React.FC<any> = ({ icon, label, onClick, disabled }) => (
  <button disabled={disabled} onClick={onClick} style={{ border: '1px solid var(--pv-border)', background: 'var(--pv-panel)', borderRadius: 12, padding: '12px 6px', cursor: 'pointer', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 5, fontFamily: 'inherit' }}>
    <Icon name={icon} style={{ fontSize: 22, color: 'var(--pv-cta)' }} />
    <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--pv-fg-body)' }}>{label}</span>
  </button>
);

const HealthFactor: React.FC<any> = ({ ok, warn, label, val }) => (
  <div className="tg-irow">
    <Icon name={warn ? 'warning' : ok ? 'check_circle' : 'cancel'} style={{ fontSize: 20, color: warn ? 'var(--pv-gold)' : ok ? 'var(--pv-green)' : 'var(--pv-red)' }} />
    <div className="tg-ir-label" style={{ color: 'var(--pv-fg-body)', flex: 1 }}>{label}</div>
    <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--pv-fg-muted)' }}>{val}</div>
  </div>
);

const Mono: React.FC<{children:React.ReactNode; size?:number}> = ({ children, size = 13 }) => (
  <span className="pv-mono" style={{ fontWeight: 400, fontSize: size }}>{children}</span>
);

type DomainProps = { d: WebAppDomain; onBack?: () => void; toast: (message: string, icon?: string) => void; onOpenGroup?: (group: Group) => void };
export const DomainScreen: React.FC<DomainProps> = (props) => <DomainDetail key={props.d?.id} {...props} />;
const DomainDetail: React.FC<DomainProps> = ({ d: initial, toast, onOpenGroup }) => {
  const m=useMessages();
  const [readError,setReadError]=useState<Failure>(false);
  const [loading,setLoading]=useState(initial.id>0&&!initial.isWishlist);
  const [tab, setTab] = useState('overview');
  const [d, setD] = useState<WebAppDomain>(initial);
  const [showRaw, setShowRaw] = useState(false);

  const generation = React.useRef(0);
  const active = React.useRef(true);
  const id = initial?.id, isWishlist = initial?.isWishlist;
  const reload = React.useCallback(():Promise<boolean> => {
    if (!id || id < 0 || isWishlist) return Promise.resolve(false);
    const request = ++generation.current;
    return fetchDomain(id).then(value=>{
      if(!active.current||generation.current!==request)return false;
      setD(value);setReadError(false);return true;
    }).catch(e=>{if(active.current&&generation.current===request)setReadError(failure(e));return false;})
    .finally(()=>{if(active.current&&generation.current===request)setLoading(false);});
  }, [id, isWishlist]);
  useEffect(() => { active.current = true; const epoch = generation; reload(); return () => { active.current = false; epoch.current++; }; }, [reload]);
  const retry = () => { setReadError(false); setLoading(true); void reload(); };

  if (!d) return <NoData label="Домен не найден" icon="error" />;
  const s = statusOf(d);

  const TABS = [
    { id: 'overview', label: 'Обзор', icon: 'donut_large', dot: null as string | null },
    { id: 'whois', label: 'WHOIS', icon: 'badge', dot: null },
    { id: 'ssl', label: 'SSL', icon: 'lock', dot: d.ssl ? (d.ssl.daysLeft < 0 ? 'var(--pv-red)' : d.ssl.daysLeft < 14 ? 'var(--pv-gold)' : null) : 'var(--pv-fg-subtle)' },
    { id: 'dns', label: 'DNS', icon: 'dns', dot: null },
    { id: 'email', label: 'Email', icon: 'mail', dot: d.email && !d.email.dmarc ? 'var(--pv-gold)' : null },
    { id: 'subs', label: 'Поддомены', icon: 'lan', dot: null },
    ...(d.id>0&&!d.isWishlist?[{ id: `history`, label: m.historyTitle, icon: 'badge', dot: null }]:[]),
  ];

  const share = async () => {
    const text = `${d.unicode || d.name} — ${daysText(d)}${d.expires ? ` (до ${d.expires})` : ''}`;
    try {
      if (navigator.share) await navigator.share({ text });
      else { await navigator.clipboard.writeText(text); toast('Скопировано', 'content_copy'); }
    } catch { /* отменено пользователем */ }
  };

  return <>
    {loading && <p role="status">{m.freshnessLoading}</p>}
    {(['overview','whois','dns','ssl','email'].includes(tab)) && <FreshnessPanel value={d.freshness} section={tab==='overview'?undefined:tab as 'whois'|'dns'|'ssl'|'email'} />}
    {readError && <p role="alert">{presentError(readError,m,m.readsError)} <button className="pv-btn" onClick={retry}>{m.retry}</button></p>}
    <div className="tg-ctabs">
      {TABS.map(t => (
        <button key={t.id} className={'tg-ctab' + (tab === t.id ? ' active' : '')} onClick={() => setTab(t.id)}>
          <Icon name={t.icon} />{t.label}
          {t.id === 'subs' && (d.subCount ?? 0) > 0 && <span style={{ fontSize: 11, color: 'var(--pv-fg-subtle)' }}>{d.subCount}</span>}
          {t.dot && <span className="tg-ctab-dot" style={{ background: t.dot }} />}
        </button>
      ))}
    </div>

    <div className="tg-pad tg-pad-b">
      {tab === `history` && d.id>0&&!d.isWishlist && <HistoryPanel key={d.id} domainId={d.id} timezone={d.freshness?.displayTimezone||'UTC'} />}
      {tab === 'overview' && <>
        {d.id > 0 && !d.isWishlist && <DomainGroupsPanel key={d.id} id={d.id} onOpen={onOpenGroup} />}
        <div className="tg-card" style={{ padding: 16 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <Ring value={d.health ?? 0} size={72} stroke={7} label="health" />
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
                <span className="tg-pill" style={{ background: s.dot + '22', color: s.dot }}>
                  <span style={{ width: 6, height: 6, borderRadius: '50%', background: s.dot }} />{s.label}
                </span>
              </div>
              <div style={{ fontSize: 22, fontWeight: 700, color: 'var(--pv-fg)', lineHeight: 1.2 }}>{daysText(d)}</div>
              <div style={{ fontSize: 13, color: 'var(--pv-fg-muted)', marginTop: 2 }}>до {d.expires || 'нет данных'}</div>
            </div>
          </div>

        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 8, marginTop: 12 }}>
          <QuickAct icon="refresh" label={m.freshnessReload} disabled={loading||!id||id<0||isWishlist} onClick={async () => { setLoading(true); if(await reload()&&active.current)toast(m.freshnessLoaded, 'refresh'); }} />
          <QuickAct icon="content_copy" label="Полный WHOIS" onClick={() => { setTab('whois'); setShowRaw(true); }} />
          <QuickAct icon="ios_share" label="Поделиться" onClick={share} />
        </div>

        <div className="tg-card" style={{ marginTop: 12 }}>
          <div className="tg-card-title"><Icon name="monitor_heart" />Из чего складывается health-score</div>
          <HealthFactor ok={d.daysLeft != null && d.daysLeft > 30} label="Срок регистрации" val={d.daysLeft == null ? 'нет данных' : daysText(d)} />
          <HealthFactor ok={d.ssl && d.ssl.daysLeft > 14} warn={d.ssl && d.ssl.daysLeft >= 0 && d.ssl.daysLeft <= 14} label="SSL-сертификат" val={d.ssl ? (d.ssl.daysLeft < 0 ? 'истёк' : `${d.ssl.daysLeft} дн.`) : 'нет'} />
          <HealthFactor ok={d.email && !!d.email.dmarc && d.email.dmarc !== 'none'} warn={d.email && d.email.dmarc === 'none'} label="DMARC-политика" val={d.email?.dmarc || 'нет'} />
          <HealthFactor ok={d.dns?.dnssec} label="DNSSEC" val={d.dns?.dnssec ? 'включён' : 'выключен'} />
          <HealthFactor ok={!(d.flags || []).some((f: string) => BAD_FLAGS.includes(f))} label="Статусы домена" val={(d.flags || []).some((f: string) => BAD_FLAGS.includes(f)) ? 'проблема' : 'чисто'} />
        </div>

        {Number(d.id) > 0 && <div className="tg-card" style={{ marginTop: 12, padding: 14 }}>
          <DomainSettingsPanel domainId={d.id} />
        </div>}
      </>}

      {tab === 'whois' && (d.noData ? <NoData label={d.freshness?.whois.lastSuccessAt?m.freshnessNoExpiry:m.freshnessNoWhois} /> : <>
        <div className="tg-card">
          <div className="tg-card-title"><Icon name="event" />Срок действия</div>
          <IRow icon="play_circle" label="Зарегистрирован" value={d.registered || '—'} />
          <IRow icon="event_busy" label="Истекает" value={d.expires || '—'} />
          <IRow icon="update" label="Обновлён" value={d.updated || '—'} />
        </div>
        <div className="tg-card">
          <div className="tg-card-title"><Icon name="corporate_fare" />Регистратор</div>
          <IRow icon="business" label="Регистратор" value={d.registrar || '—'} />
          {d.registrarHost && <IRow icon="link" label="Сайт" value={<Mono>{d.registrarHost}</Mono>} />}
        </div>
        {(d.flags?.length ?? 0) > 0 && <div className="tg-card">
          <div className="tg-card-title"><Icon name="shield" />Статусы домена</div>
          <div style={{ padding: '4px 14px 14px', display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {d.flags?.map((f: string) => {
              const bad = BAD_FLAGS.includes(f);
              return <span key={f} className="tg-mini-tag" style={{ fontSize: 12, padding: '4px 10px', background: bad ? 'rgba(230,64,58,0.12)' : 'var(--pv-muted)', color: bad ? 'var(--pv-red)' : 'var(--pv-fg-body)' }}>{f}</span>;
            })}
          </div>
        </div>}
        {d.dns?.ns?.length > 0 && <div className="tg-card">
          <div className="tg-card-title"><Icon name="dns" />NS-серверы</div>
          {d.dns.ns.map((n: string, i: number) => <IRow key={i} icon={i === 0 ? 'lan' : undefined} value={<Mono>{n}</Mono>} />)}
        </div>}
        {showRaw && d.rawWhoisSample && <div className="tg-card">
          <div className="tg-card-title"><Icon name="data_object" />Сырой WHOIS</div>
          <pre style={{ margin: 0, padding: '4px 14px 14px', fontSize: 11, whiteSpace: 'pre-wrap', wordBreak: 'break-all', color: 'var(--pv-fg-body)' }}>{d.rawWhoisSample}</pre>
        </div>}
        {!showRaw && d.rawWhoisSample && <button className="pv-btn" style={{ width: '100%', justifyContent: 'center', marginTop: 12 }} onClick={() => setShowRaw(true)}><Icon name="data_object" />Показать сырой WHOIS</button>}

      </>)}

      {tab === 'ssl' && (!d.ssl ? <NoData label="SSL-сертификат не обнаружен" icon="lock_open" hint="HTTPS не настроен или сайт недоступен." /> : (() => {
        const ssl = d.ssl;
        const warn = ssl.daysLeft >= 0 && ssl.daysLeft <= 14;
        const bad = ssl.daysLeft < 0;
        return <>
          <div className="tg-card" style={{ padding: 16, display: 'flex', alignItems: 'center', gap: 14 }}>
            <div className="tg-alert-ico" style={{ width: 48, height: 48, borderRadius: 12, background: bad ? 'rgba(230,64,58,0.12)' : warn ? 'rgba(244,185,33,0.16)' : 'rgba(41,180,115,0.12)', color: bad ? 'var(--pv-red)' : warn ? '#b07d00' : 'var(--pv-green-2)' }}>
              <Icon name={bad ? 'lock_open' : 'lock'} style={{ fontSize: 26 }} />
            </div>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--pv-fg)' }}>{bad ? 'Сертификат истёк' : `Действует ещё ${ssl.daysLeft} дн.`}</div>
              <div style={{ fontSize: 13, color: 'var(--pv-fg-muted)' }}>до {ssl.validTo}</div>
            </div>
            <div style={{ fontSize: 22, fontWeight: 700, color: bad ? 'var(--pv-red)' : 'var(--pv-green-2)' }}>{ssl.grade === 'expired' ? '—' : ssl.grade}</div>
          </div>
          <div className="tg-card">
            <div className="tg-card-title"><Icon name="verified" />Сертификат</div>
            <IRow icon="badge" label="Издатель" value={ssl.issuer} />
            <IRow icon="grade" label="Оценка" value={ssl.grade === 'expired' ? 'истёк' : ssl.grade} />
            <IRow icon="event_busy" label="Действует до" value={ssl.validTo} />
          </div>
          <div className="tg-hint">Бот отслеживает истечение сертификата и предупредит по вашим настройкам SSL-напоминаний.</div>
        </>;
      })())}

      {tab === 'dns' && (!d.dns ? <NoData label="DNS-записи недоступны" icon="dns" /> : <>
        <div className="tg-card">
          <div className="tg-card-title"><Icon name="dns" />A / AAAA записи</div>
          {(d.dns.a || []).map((ip: string, i: number) => <IRow key={'a' + i} icon={i === 0 ? 'public' : undefined} label="A" value={<Mono>{ip}</Mono>} />)}
          {(d.dns.aaaa || []).map((ip: string, i: number) => <IRow key={'aaaa' + i} label="AAAA" value={<Mono size={12}>{ip}</Mono>} />)}
          {(d.dns.aaaa || []).length === 0 && <IRow label="AAAA" value={<span style={{ color: 'var(--pv-fg-subtle)' }}>нет IPv6</span>} />}
        </div>
        <div className="tg-card">
          <div className="tg-card-title"><Icon name="hub" />Инфраструктура</div>
          {d.dns.asn && <IRow icon="router" label="ASN" value={<span>AS{d.dns.asn}{d.dns.asnOrg ? ` · ${d.dns.asnOrg}` : ''}</span>} />}
          <IRow icon="security" label="DNSSEC" value={<Check ok={d.dns.dnssec}>{d.dns.dnssec ? 'включён' : 'выключен'}</Check>} />
        </div>
        {(d.dns.ns || []).length > 0 && <div className="tg-card">
          <div className="tg-card-title"><Icon name="lan" />NS-серверы</div>
          {d.dns.ns.map((n: string, i: number) => <IRow key={i} value={<Mono>{n}</Mono>} />)}
        </div>}
      </>)}

      {tab === 'email' && (!d.email ? <NoData label="Почтовые записи не найдены" icon="mail" /> : <>
        <div className="tg-card">
          <div className="tg-card-title"><Icon name="alternate_email" />Почтовый провайдер</div>
          <IRow icon="mail" label="MX" value={d.email.mx ? <Mono>{d.email.mx}</Mono> : <span style={{ color: 'var(--pv-fg-subtle)' }}>нет</span>} />
        </div>
        <div className="tg-card">
          <div className="tg-card-title"><Icon name="shield_lock" />Защита от спуфинга</div>
          <IRow icon="task_alt" label="SPF" value={<Check ok={d.email.spf}>{d.email.spf ? 'настроен' : 'отсутствует'}</Check>} />
          <IRow icon="key" label="DKIM" value={<Check ok={d.email.dkim}>{d.email.dkim ? 'настроен' : 'отсутствует'}</Check>} />
          <IRow icon="policy" label="DMARC" value={<Check ok={!!d.email.dmarc && d.email.dmarc !== 'none'} warn={d.email.dmarc === 'none'}>{d.email.dmarc ? `p=${d.email.dmarc}` : 'отсутствует'}</Check>} />
        </div>
        {(!d.email.dmarc || d.email.dmarc === 'none') && (
          <div className="tg-card" style={{ padding: 14, display: 'flex', gap: 10, alignItems: 'flex-start' }}>
            <Icon name="lightbulb" style={{ color: 'var(--pv-gold)', fontSize: 20 }} />
            <div style={{ fontSize: 13, color: 'var(--pv-fg-body)', lineHeight: 1.45 }}>
              Рекомендуем настроить DMARC с политикой <b>quarantine</b> или <b>reject</b> — это защитит домен от подделки писем.
            </div>
          </div>
        )}
      </>)}

      {tab === 'subs' && <SubsTab key={d.id} d={d} toast={toast} onTracked={retry} />}
    </div>
  </>;
};

const SubsTab: React.FC<any> = ({ d, toast, onTracked }) => {
  const m=useMessages();
  const [writeError,setWriteError]=useState<Failure>(false);
  const epoch=React.useRef(0),pending=React.useRef(false);

  const subs: any[] = useMemo(() => d.subdomains || [], [d.subdomains]);
  const [busy, setBusy] = useState<string | null>(null);
  useEffect(()=>{const token = epoch; return()=>{token.current++;};},[]);
  if (subs.length === 0) return <NoData label="Поддомены не найдены" icon="lan" hint="Поиск идёт через CT-логи crt.sh — запустите /subdomains в боте или подождите планового обхода." />;
  const track = (name: string) => {
    if(pending.current)return;pending.current=true;const request=epoch.current;setBusy(name);setWriteError(false);
    addDomain(name)
      .then(() => { if(request===epoch.current){toast(name + ' добавлен', 'check_circle'); onTracked();} })
      .catch((e: unknown) => {if(request===epoch.current)setWriteError(failure(e));})
      .finally(() => {if(request===epoch.current){pending.current=false;setBusy(null);}});
  };
  return <>
    {writeError && <p role="alert">{presentError(writeError,m,m.addDomainFailed)}</p>}
    <div className="tg-card" style={{ padding: 14, display: 'flex', alignItems: 'center', gap: 12 }}>
      <div style={{ flex: 1 }}>
        <div style={{ fontSize: 13, color: 'var(--pv-fg-muted)' }}>Найдено через crt.sh</div>
        <div style={{ fontSize: 22, fontWeight: 700, color: 'var(--pv-fg)' }}>{subs.length} {plural(subs.length, 'поддомен', 'поддомена', 'поддоменов')}</div>
      </div>
    </div>
    <div className="tg-card" style={{ marginTop: 12 }}>
      {subs.map((sub: any) => (
        <div key={sub.name} className="tg-irow">
          <Icon name="subdirectory_arrow_right" style={{ fontSize: 18, color: 'var(--pv-fg-subtle)' }} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <div className="pv-mono" style={{ fontSize: 14, color: 'var(--pv-fg)', overflow: 'hidden', textOverflow: 'ellipsis' }}>{sub.unicode || sub.name}</div>
          </div>
          {sub.tracked
            ? <span className="tg-pill" style={{ background: 'rgba(41,180,115,0.12)', color: 'var(--pv-green-2)' }}><Icon name="visibility" style={{ fontSize: 13 }} />слежу</span>
            : <button className="pv-btn pv-btn-sm" disabled={busy !== null} onClick={() => track(sub.name)} style={{ height: 26 }}><Icon name="add" />Следить</button>}
        </div>
      ))}
    </div>
  </>;
};

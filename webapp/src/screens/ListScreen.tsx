import { failure, presentError, type Failure } from '../lib/api-error';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Icon } from '../components/Icon';
import { DomainRow } from '../components/DomainRow';
import { useMessages } from '../locales';
import { fetchPortfolio } from '../lib/api';
import { fetchGroups } from '../lib/groups';
import { initialListState, PAGE_SIZE, PORTFOLIO_FILTERS } from '../lib/portfolio';
import type { ListState, PortfolioSort } from '../lib/portfolio';
import type { WebAppDomain } from '../lib/api';
import type { PortfolioItem } from '../lib/portfolio-contract';
import type { Group } from '../lib/groups';
interface Props {
  onOpenDomain: (domain: WebAppDomain) => void; onAdd: () => void;
  group?: Group | null; onClearGroup?: (missing?: boolean) => void; notice?: boolean;
  state?: ListState; onStateChange?: (state: ListState) => void; onLoaded?: () => void;
}
export function ListScreen({ onOpenDomain, onAdd, group, onClearGroup, notice, state, onStateChange, onLoaded }: Props) {
  const m = useMessages();
  const [local, setLocal] = useState(initialListState);
  const st = state ?? local;
  const change = useCallback((value: ListState) => { if (onStateChange) onStateChange(value); else setLocal(value); }, [onStateChange]);
  const [domains, setDomains] = useState<PortfolioItem[]>([]), [groups, setGroups] = useState<Group[]>([]);
  const [total, setTotal] = useState<number | null>(null), [loading, setLoading] = useState(true), [error, setError] = useState<Failure>(false);
  const requestId = useRef(0), clearRef = useRef(onClearGroup), loadedRef = useRef(onLoaded);
  clearRef.current = onClearGroup; loadedRef.current = onLoaded;
  const load = useCallback(async () => {
    const id = ++requestId.current; setLoading(true); setError(false);
    try {
      const [res, all] = await Promise.all([fetchPortfolio({ filter: st.filter, q: st.query, sort: st.sort, limit: PAGE_SIZE, offset: st.offset, group: group?.id }), fetchGroups()]);
      if (id !== requestId.current) return;
      if (group && !all.some(g => g.id === group.id)) { clearRef.current?.(true); return; }
      if (st.offset > 0 && st.offset >= res.total) {
        change({ ...st, offset: Math.max(0, Math.ceil(res.total / PAGE_SIZE) - 1) * PAGE_SIZE }); return;
      }
      setDomains(res.items); setGroups(all); setTotal(res.total);
      loadedRef.current?.();
    } catch (e: unknown) {
      if (id !== requestId.current) return;
      if (group && (e as {status?: number})?.status === 404) clearRef.current?.(true);
      else { setError(failure(e)); }
    } finally { if (id === requestId.current) setLoading(false); }
  }, [st, group?.id, change]);
  useEffect(() => { void load(); return () => { requestId.current++; }; }, [load]);
  const currentGroup = groups.find(g => g.id === group?.id);
  const filtered = !!st.query.trim() || st.filter !== 'all' || !!group;
  return <><div className="tg-search-sticky"><div className="tg-search"><Icon name="search" /><input aria-label={m.portfolioSearch} placeholder={m.portfolioSearch} value={st.query} onChange={e => change({ ...st, query: e.target.value, offset: 0 })} /></div>
      <div className="tg-chips">{PORTFOLIO_FILTERS.map((f, index) => <button key={f} aria-pressed={st.filter === f} className={'tg-chip2' + (st.filter === f ? ' accent active' : '')} onClick={() => change({ ...st, filter: f, offset: 0 })}>{m.portfolioFilters[index]}</button>)}</div>
      <label className="tg-pad">{m.portfolioSort} <select aria-label={m.portfolioSort} value={st.sort} onChange={e => change({ ...st, sort: e.target.value as PortfolioSort, offset: 0 })}>{(['expiry', 'name', 'added', 'health'] as const).map((s, i) => <option key={s} value={s}>{m.portfolioSorts[i]}</option>)}</select></label>
      {group && <div className="tg-pad"><b>{currentGroup?.name || group.name}</b> {total !== null && <>· {m.groupCount}: {total}</>} <button className="pv-btn" onClick={() => onClearGroup?.()}>{m.groupRemoveFilter}</button></div>}{notice && <p role="status">{m.groupMissing}</p>}
    </div>
    {loading && <p className="tg-pad" role="status">{m.portfolioLoading}</p>}
    {!loading && error && <div className="tg-empty2" role="alert"><b>{presentError(error,m,m.portfolioError)}</b><button className="pv-btn" onClick={load}>{m.groupRetry}</button></div>}
    {!loading && !error && !domains.length && <div className="tg-empty2"><b>{filtered ? m.portfolioNoMatches : m.portfolioEmpty}</b>{filtered ? <button className="pv-btn" onClick={() => { onClearGroup?.(); change(initialListState); }}>{m.portfolioReset}</button> : <span>{m.addDomainEmptyHelp}</span>}</div>}
    <button className="tg-fab" type="button" onClick={onAdd} aria-label={m.addDomainTitle}><Icon name="add" /></button>
    {!loading && !error && total !== null && <><nav className="tg-pad" aria-label={m.portfolioPages} style={{display:'flex', alignItems:'center', gap:12, flexWrap:'wrap'}}><button className="pv-btn" disabled={st.offset === 0} onClick={() => change({ ...st, offset: Math.max(0, st.offset - PAGE_SIZE) })}>{m.portfolioPrevious}</button><span aria-live="polite">{total ? st.offset + 1 : 0}–{Math.min(st.offset + domains.length, total)} / {total}</span><button className="pv-btn" disabled={st.offset + PAGE_SIZE >= total} onClick={() => change({ ...st, offset: st.offset + PAGE_SIZE })}>{m.portfolioNext}</button></nav>{domains.map(d => <DomainRow key={d.id} d={d} groups={groups} onOpen={onOpenDomain} />)}</>}
  </>;
}

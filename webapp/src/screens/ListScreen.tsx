import { useCallback, useEffect, useRef, useState } from 'react';
import { Icon } from '../components/Icon';
import { DomainRow } from '../components/DomainRow';
import { useMessages } from '../locales';
import { fetchPortfolio } from '../lib/api';
import { fetchGroups } from '../lib/groups';
import type { WebAppDomain } from '../lib/api';
import type { Group } from '../lib/groups';
const FILTERS = ['all', 'soon', 'crit', 'problem', 'expired', 'nodata', 'silent', 'wish'];
interface Props { onOpenDomain: (domain: WebAppDomain) => void; onAdd: () => void; group?: Group | null; onClearGroup?: (missing?: boolean) => void; notice?: boolean; }
export function ListScreen({ onOpenDomain, onAdd, group, onClearGroup, notice }: Props) {
  const m = useMessages();
  const [st, setSt] = useState({ query: '', filter: 'all', sort: 'expiry' });
  const [domains, setDomains] = useState<WebAppDomain[]>([]), [groups, setGroups] = useState<Group[]>([]);
  const [total, setTotal] = useState(0), [loading, setLoading] = useState(true), [error, setError] = useState(false);
  const requestId = useRef(0), clearRef = useRef(onClearGroup); clearRef.current = onClearGroup;
  const load = useCallback(async () => {
    const id = ++requestId.current; setLoading(true); setError(false);
    try {
      const [res, all] = await Promise.all([fetchPortfolio({ filter: st.filter, q: st.query, sort: st.sort, limit: 50, group: group?.id }), fetchGroups()]);
      if (id !== requestId.current) return;
      if (group && !all.some(g => g.id === group.id)) { clearRef.current?.(true); return; }
      setDomains(res.items || []); setGroups(all); setTotal(res.total ?? 0);
    } catch (e: unknown) {
      if (id !== requestId.current) return;
      if (group && (e as {status?: number})?.status === 404) clearRef.current?.(true);
      else { setDomains([]); setError(true); }
    } finally { if (id === requestId.current) setLoading(false); }
  }, [st.filter, st.query, st.sort, group?.id]);
  useEffect(() => { void load(); return () => { requestId.current++; }; }, [load]);
  const currentGroup = groups.find(g => g.id === group?.id);
  return <><div className="tg-search-sticky"><div className="tg-search"><Icon name="search" /><input aria-label={m.portfolioSearch} placeholder={m.portfolioSearch} value={st.query} onChange={e => setSt(s => ({ ...s, query: e.target.value }))} /></div>
      <div className="tg-chips">{FILTERS.map((f, index) => <button key={f} className={'tg-chip2' + (st.filter === f ? ' accent active' : '')} onClick={() => setSt(s => ({ ...s, filter: f }))}>{m.portfolioFilters[index]}</button>)}</div>
      {group && <div className="tg-pad"><b>{currentGroup?.name || group.name}</b> · {m.groupCount}: {total} <button className="pv-btn" onClick={() => onClearGroup?.()}>{m.groupRemoveFilter}</button></div>}{notice && <p role="status">{m.groupMissing}</p>}
    </div>
    {loading && <p className="tg-pad" role="status">{m.portfolioLoading}</p>}
    {!loading && error && <div className="tg-empty2" role="alert"><b>{m.portfolioError}</b><button className="pv-btn" onClick={load}>{m.groupRetry}</button></div>}
    {!loading && !error && !domains.length && <div className="tg-empty2"><b>{m.portfolioEmpty}</b><span>{m.addDomainEmptyHelp}</span></div>}
    <button className="tg-fab" type="button" onClick={onAdd} aria-label={m.addDomainTitle}><Icon name="add" /></button>
    {!loading && !error && domains.map(d => <DomainRow key={d.id} d={d} groups={groups} onOpen={onOpenDomain} />)}
  </>;
}

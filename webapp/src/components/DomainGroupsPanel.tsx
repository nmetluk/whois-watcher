import { failure, presentError, type Failure } from '../lib/api-error';
import { useEffect, useRef, useState } from 'react';
import { fetchDomain } from '../lib/api';
import { fetchGroups, setMembership } from '../lib/groups';
import type { Group } from '../lib/groups';
import { GroupTag } from './GroupTag';
import { useMessages } from '../locales';
export function DomainGroupsPanel({ id, onOpen }: { id: number; onOpen?: (g: Group) => void }) {
  const m = useMessages();
  const currentId = useRef(id); currentId.current = id;
  const [groups, setGroups] = useState<Group[]>([]), [members, setMembers] = useState<number[]>([]);
  const [loading, setLoading] = useState(true), [loadError, setLoadError] = useState<Failure>(false), [error, setError] = useState<Failure>(false), [pending, setPending] = useState(false);
  const active = useRef(true), busy = useRef(false), generation = useRef(0);
  async function load() {
    const request = ++generation.current; setLoading(true); setLoadError(false);
    try { const [all, domain] = await Promise.all([fetchGroups(), fetchDomain(id)]); if (active.current && request === generation.current) { setGroups(all); setMembers(domain.groups || []); } }
    catch (e) { if (active.current && request === generation.current) setLoadError(failure(e)); }
    finally { if (active.current && request === generation.current) setLoading(false); }
  }
  useEffect(() => { active.current = true; busy.current = false; setPending(false); setError(false); void load(); return () => { active.current = false; generation.current++; }; }, [id]);
  async function toggle(group: Group, enabled: boolean) {
    if (busy.current) return;
    busy.current = true; setPending(true); setError(false);
    try { await setMembership(id, group.id, enabled); if (active.current && currentId.current === id) await load(); }
    catch (e) { if (active.current && currentId.current === id) setError(failure(e)); }
    finally { if (currentId.current === id) { busy.current = false; if (active.current) setPending(false); } }
  }
  return <section className="tg-card group-card" aria-label={m.groupMembership}><h3>{m.groupMembership}</h3>
    {loading && <p role="status">{m.groupLoading}</p>}
    {loadError && <p role="alert">{presentError(loadError,m,m.groupError)} <button className="pv-btn" disabled={pending} onClick={load}>{m.groupRetry}</button></p>}
    {!loading && !loadError && !groups.length && <p>{m.groupEmpty}</p>}
    {!loading && !loadError && groups.map(group => <div key={group.id} className="group-actions"><label><input type="checkbox" checked={members.includes(group.id)} disabled={pending} onChange={event => toggle(group, event.target.checked)} /> <GroupTag group={group} /> ({group.count})</label>{onOpen && <button className="pv-btn" disabled={pending} onClick={() => onOpen(group)}>{m.groupOpen} {group.name}</button>}</div>)}
    {error && <p role="alert">{presentError(error,m,m.groupWriteError)}</p>}
  </section>;
}

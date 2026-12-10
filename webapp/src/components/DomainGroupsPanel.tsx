import { failure, presentError, type Failure } from '../lib/api-error';
import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchDomain } from '../lib/api';
import { fetchGroups, setMembership } from '../lib/groups';
import type { Group } from '../lib/groups';
import { GroupTag } from './GroupTag';
import { useMessages } from '../locales';
type Props = { id: number; onOpen?: (g: Group) => void };
export function DomainGroupsPanel(props: Props) { return <MembershipForm key={props.id} {...props} />; }
function MembershipForm({ id, onOpen }: Props) {
  const m = useMessages();
  const [groups, setGroups] = useState<Group[]>([]), [members, setMembers] = useState<number[]>([]);
  const [loading, setLoading] = useState(true), [loadError, setLoadError] = useState<Failure>(false), [error, setError] = useState<Failure>(false), [pending, setPending] = useState(false);
  const active = useRef(true), busy = useRef(false), generation = useRef(0);
  const read = useCallback(() => {
    const request = ++generation.current;
    return Promise.all([fetchGroups(), fetchDomain(id)]).then(value => {
      if (active.current && request === generation.current) { setGroups(value[0]); setMembers(value[1].groups || []); }
    }).catch(reason => {
      if (active.current && request === generation.current) { setLoadError(failure(reason)); }
    }).finally(() => {
      if (active.current && request === generation.current) setLoading(false);
    });
  }, [id]);
  const load = () => { setLoading(true); setLoadError(false); return read(); };
  useEffect(() => { active.current = true; const epoch = generation; void read(); return () => { active.current = false; epoch.current++; }; }, [read]);
  async function toggle(group: Group, enabled: boolean) {
    if (busy.current) return;
    busy.current = true; setPending(true); setError(false);
    try { await setMembership(id, group.id, enabled); if (active.current) await load(); }
    catch (e) { if (active.current) setError(failure(e)); }
    finally { busy.current = false; if (active.current) setPending(false); }
  }
  return <section className="tg-card group-card" aria-label={m.groupMembership}><h3>{m.groupMembership}</h3>
    {loading && <p role="status">{m.groupLoading}</p>}
    {loadError && <p role="alert">{presentError(loadError,m,m.groupError)} <button className="pv-btn" disabled={pending} onClick={load}>{m.groupRetry}</button></p>}
    {!loading && !loadError && !groups.length && <p>{m.groupEmpty}</p>}
    {!loading && !loadError && groups.map(group => <div key={group.id} className="group-actions"><label><input type="checkbox" checked={members.includes(group.id)} disabled={pending} onChange={event => toggle(group, event.target.checked)} /> <GroupTag group={group} /> ({group.count})</label>{onOpen && <button className="pv-btn" disabled={pending} onClick={() => onOpen(group)}>{m.groupOpen} {group.name}</button>}</div>)}
    {error && <p role="alert">{presentError(error,m,m.groupWriteError)}</p>}
  </section>;
}

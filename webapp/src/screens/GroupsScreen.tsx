import { failure, presentError, type Failure } from '../lib/api-error';
import { useCallback, useEffect, useRef, useState } from 'react';
import { createGroup, deleteGroup, fetchGroups, groupColors, groupIcons, updateGroup } from '../lib/groups';
import type { Group, GroupPatch } from '../lib/groups';
import { GroupTag } from '../components/GroupTag';
import { useMessages } from '../locales';

export function GroupsScreen({ onOpen }: { onOpen: (group: Group) => void }) {
  const m = useMessages();
  const [groups, setGroups] = useState<Group[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<Failure>(false);
  const [error, setError] = useState<Failure>(false);
  const [pending, setPending] = useState(false);
  const busy = useRef(false);
  const active = useRef(true);
  const [editing, setEditing] = useState<Group | 'new' | null>(null);
  const [confirm, setConfirm] = useState<Group | null>(null);
  const [form, setForm] = useState({ name: '', kind: 'client' as Group['kind'], color: '', icon: '' });
  const [invalid, setInvalid] = useState(false);
  const generation = useRef(0);
  const read = useCallback(() => {
    const request = ++generation.current;
    return fetchGroups().then(value => {
      if (active.current && request === generation.current) { setGroups(value); }
    }).catch(reason => {
      if (active.current && request === generation.current) { setLoadError(failure(reason)); }
    }).finally(() => {
      if (active.current && request === generation.current) setLoading(false);
    });
  }, []);
  const load = () => { setLoading(true); setLoadError(false); return read(); };
  useEffect(() => { active.current = true; const epoch = generation; void read(); return () => { active.current = false; epoch.current++; }; }, [read]);
  function edit(group: Group | 'new') {
    setEditing(group); setError(false); setInvalid(false);
    setForm(group === 'new' ? { name: '', kind: 'client', color: '', icon: '' } : { name: group.name, kind: group.kind, color: group.color || '', icon: group.icon || '' });
  }
  async function write(remove = false) {
    if (busy.current) return;
    if (!remove && (!form.name.trim() || form.name.trim().length > 100)) { setError(false); setInvalid(true); return; }
    busy.current = true; setPending(true); setError(false);
    try {
      if (remove && confirm) await deleteGroup(confirm.id);
      else if (editing) {
        const patch: GroupPatch = { name: form.name.trim(), color: form.color || null, icon: form.icon || null };
        if (editing === 'new') await createGroup({ ...patch, name: form.name.trim(), kind: form.kind });
        else await updateGroup(editing.id, patch);
      }
      if (active.current) { setEditing(null); setConfirm(null); await load(); }
    } catch (e) { if (active.current) setError(failure(e)); }
    finally { busy.current = false; if (active.current) setPending(false); }
  }
  return <div className="tg-pad tg-pad-b group-screen">
    <h2>{m.groupTitle}</h2>
    {loading && <p role="status">{m.groupLoading}</p>}
    {loadError && <div role="alert">{presentError(loadError,m,m.groupError)} <button className="pv-btn" onClick={load}>{m.groupRetry}</button></div>}
    {!loading && !loadError && !groups.length && <p>{m.groupEmpty}</p>}
    {!loadError && groups.map(group => <section className="tg-card group-card" key={group.id}>
      <GroupTag group={group} /><p>{group.kind === 'client' ? m.groupClient : m.groupPersonal} · {m.groupCount}: {group.count}</p>
      <div className="group-actions"><button className="pv-btn" disabled={pending} onClick={() => onOpen(group)}>{m.groupOpen}</button><button className="pv-btn" disabled={pending} onClick={() => edit(group)}>{m.groupEdit} {group.name}</button><button className="pv-btn" disabled={pending} onClick={() => { setConfirm(group); setError(false); }}>{m.groupDelete} {group.name}</button></div>
    </section>)}
    <button className="pv-btn pv-btn-primary" disabled={pending} onClick={() => edit('new')}>{m.groupCreate}</button>
    {editing && <form className="tg-card group-form" onSubmit={event => { event.preventDefault(); void write(); }}>
      <fieldset disabled={pending}>
        <label>{m.groupName}<input value={form.name} onChange={event => setForm({ ...form, name: event.target.value })} /></label>
        {invalid && <p role="alert">{m.groupNameError}</p>}
        {editing === 'new' && <label>{m.groupKind}<select value={form.kind} onChange={event => setForm({ ...form, kind: event.target.value as Group['kind'] })}><option value="client">{m.groupClient}</option><option value="personal">{m.groupPersonal}</option></select></label>}
        <label>{m.groupColor}<select value={form.color} onChange={event => setForm({ ...form, color: event.target.value })}><option value="">{m.groupDefault}</option>{groupColors.map(color => <option key={color}>{color}</option>)}</select></label>
        <label>{m.groupIcon}<select value={form.icon} onChange={event => setForm({ ...form, icon: event.target.value })}><option value="">{m.groupDefault}</option>{groupIcons.map(icon => <option key={icon}>{icon}</option>)}{form.icon && !groupIcons.includes(form.icon as typeof groupIcons[number]) && <option value={form.icon}>{m.groupLegacyIcon}</option>}</select></label>
        <div className="group-actions"><button className="pv-btn pv-btn-primary" type="submit">{pending ? m.groupPending : m.groupSave}</button><button className="pv-btn" type="button" onClick={() => { setEditing(null); setError(false); }}>{m.groupCancel}</button></div>
      </fieldset>
    </form>}
    {confirm && <section role="dialog" aria-label={m.groupConfirm} className="tg-card group-card"><p>{m.groupConfirm}</p><b>{confirm.name}</b><div className="group-actions"><button className="pv-btn" disabled={pending} onClick={() => write(true)}>{m.groupDelete}</button><button className="pv-btn" disabled={pending} onClick={() => { setConfirm(null); setError(false); }}>{m.groupCancel}</button></div></section>}
    {error && <p role="alert">{presentError(error,m,m.groupWriteError)}</p>}
  </div>;
}

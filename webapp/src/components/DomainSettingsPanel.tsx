import { failure, presentError, type Failure } from '../lib/api-error';
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { fetchDomainSettings, updateDomainSettings, type DomainSettings, type DomainSettingsPatch } from '../lib/api';
import { DOMAIN_BOOLEAN_FIELDS, parseDays, parseInteger, type DomainBooleanField } from '../lib/settings-contract';
import { useMessages } from '../locales';

const sections: [string, DomainBooleanField[]][] = [
  ['WHOIS', ['notify_expiry', 'notify_ns_change', 'notify_registrar_change', 'notify_status_change', 'notify_registrant_change', 'notify_problem']],
  ['SSL', ['track_ssl', 'notify_ssl_expiry', 'notify_ssl_change_issuer']],
  ['DNS', ['track_dns', 'notify_dns_a_change', 'notify_dns_aaaa_change', 'notify_dns_ns_change', 'notify_dns_unreachable', 'mute_ip_same_ns']],
  ['Email', ['track_email', 'notify_email_change']],
  ['Subdomains', ['track_subdomains', 'notify_subdomain_new', 'notify_subdomain_removed']],
];
const overrides = [
  ['notify_days', 'notify_days', 'whoisDaysLabel'],
  ['notify_ssl_days_override', 'notify_ssl_days', 'sslDaysLabel'],
  ['subdomain_check_interval_override', 'subdomain_check_interval_days', 'intervalLabel'],
] as const;
function draftOf(data: DomainSettings) {
  return {
    flags: Object.fromEntries(DOMAIN_BOOLEAN_FIELDS.map(field => [field, data.settings[field]])) as Record<DomainBooleanField, boolean>,
    overrides: Object.fromEntries(overrides.map(([field, effective]) => {
      const value = data.settings[field] ?? data.effective[effective];
      return [field, { inherit: data.settings[field] === null, text: Array.isArray(value) ? value.join(', ') : String(value) }];
    })) as Record<typeof overrides[number][0], { inherit: boolean; text: string }>,
  };
}

export function DomainSettingsPanel({ domainId }: { domainId: number | string }) {
  return <DomainSettingsForm key={domainId} domainId={domainId} />;
}
function DomainSettingsForm({ domainId }: { domainId: number | string }) {
  const messages = useMessages();
 const [rateFailure,setRateFailure]=useState<Failure>(false);
  const [data, setData] = useState<DomainSettings | null>(null);
  const [draft, setDraft] = useState<ReturnType<typeof draftOf> | null>(null);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<'load' | 'save-error' | 'validation' | null>(null);
  const [saved, setSaved] = useState(false);
  const active = useRef(true);
  const generation = useRef(0);
  const submitting = useRef(false);
  const read = useCallback(() => {
    const request = ++generation.current;
    return fetchDomainSettings(domainId).then(value => {
      if (active.current && request === generation.current) { setData(value); setDraft(draftOf(value)); }
    }).catch(reason => {
      if (active.current && request === generation.current) { setRateFailure(failure(reason)); setError('load'); }
    }).finally(() => {
      if (active.current && request === generation.current) setLoading(false);
    });
  }, [domainId]);
  const load = () => { setLoading(true); setError(null); setRateFailure(false); setSaved(false); return read(); };
  useEffect(() => { active.current = true; const epoch = generation; void read(); return () => { active.current = false; epoch.current++; }; }, [read]);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!data || !draft || submitting.current) return;
    const epoch = generation.current;
    const patch: DomainSettingsPatch = {};
    setSaved(false); setError(null);setRateFailure(false);
    try {
      for (const field of DOMAIN_BOOLEAN_FIELDS) {
        if (draft.flags[field] !== data.settings[field]) patch[field] = draft.flags[field];
      }
      for (const [field] of overrides) {
        const value = draft.overrides[field].inherit ? null
          : field === 'subdomain_check_interval_override'
            ? parseInteger(draft.overrides[field].text, data.limits.maxSubdomainIntervalDays)
            : parseDays(draft.overrides[field].text);
        if (JSON.stringify(value) !== JSON.stringify(data.settings[field])) {
          Object.assign(patch, { [field]: value });
        }
      }
    } catch { setError('validation'); return; }
    if (!Object.keys(patch).length) { setDraft(draftOf(data)); return; }
    submitting.current = true; setPending(true);
    try {
      await updateDomainSettings(domainId, patch);
      const confirmed = await fetchDomainSettings(domainId);
      if (!active.current || epoch !== generation.current) return;
      setData(confirmed); setDraft(draftOf(confirmed)); setSaved(true);
    } catch (reason) { if (active.current && epoch === generation.current) {setRateFailure(failure(reason));setError(reason instanceof Error && reason.message === 'invalid_settings' ? 'validation' : 'save-error');} }
    finally { submitting.current = false; if (active.current) setPending(false); }
  }
  if (loading) return <p role="status">{messages.loading}</p>;
  if (!data || !draft || error === 'load') return <div><p role="alert">{presentError(rateFailure,messages,messages.domainSettingsLoadFailed)}</p><button className="pv-btn" onClick={load}>{messages.retry}</button></div>;
  const changed = () => { setSaved(false); setError(null);setRateFailure(false); };
  const toggle = (field: DomainBooleanField) => {
    setDraft({ ...draft, flags: { ...draft.flags, [field]: !draft.flags[field] } }); changed();
  };
  function checkbox(field: DomainBooleanField) {
    return <label className="tg-settings-toggle" key={field}><input type="checkbox" checked={draft!.flags[field]} onChange={() => toggle(field)} />{messages[field]}</label>;
  }
  return <form className="tg-settings" onSubmit={save} aria-busy={pending}>
    <h3>{messages.domainSettingsTitle}</h3>
    <fieldset disabled={pending}>
      {checkbox('is_muted')}
      {sections.map(([title, fields]) => <fieldset key={title}><legend>{title === 'Subdomains' ? messages.subdomainsLabel : title}</legend>{fields.map(checkbox)}</fieldset>)}
      {overrides.map(([field, effective, label]) => <fieldset key={field}>
        <legend>{messages[label]}</legend>
        <label className="tg-settings-toggle"><input type="checkbox" checked={draft.overrides[field].inherit} onChange={event => {
          setDraft({ ...draft, overrides: { ...draft.overrides, [field]: { ...draft.overrides[field], inherit: event.target.checked } } }); changed();
        }} />{messages.inherited}: {messages[label]}</label>
        <label>{messages[label]}<input aria-label={messages[label]} disabled={draft.overrides[field].inherit} value={draft.overrides[field].text} onChange={event => {
          setDraft({ ...draft, overrides: { ...draft.overrides, [field]: { ...draft.overrides[field], text: event.target.value } } }); changed();
        }} /></label>
        <p className="tg-hint">{messages.effectiveValue}: {String(data.effective[effective])}</p>
      </fieldset>)}
      <p className="tg-hint">{messages.daysHelp}</p>
      <button className="pv-btn pv-btn-primary" type="submit" disabled={JSON.stringify(draft) === JSON.stringify(draftOf(data))}>{pending ? messages.saving : messages.save}</button>
    </fieldset>
    {error && <p role="alert">{presentError(rateFailure,messages,error === 'validation' ? messages.invalidSettings : messages.settingsSaveFailed)}</p>}
    {saved && <p role="status">{messages.settingsSaved}</p>}
  </form>;
}

import { failure, presentError, type Failure } from '../lib/api-error';
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { fetchSettings, updateSettings, type UserSettings, type UserSettingsPatch } from '../lib/api';
import { parseDays, parseInteger } from '../lib/settings-contract';
import { setSavedLanguage, useMessages, type Language } from '../locales';

function draftOf(value: UserSettings) {
  return { language: value.language, timezone: value.timezone, notifyHour: String(value.notifyHour),
    notifyDays: value.notifyDays.join(', '), notifySslDays: value.notifySslDays.join(', '),
    subdomainIntervalDays: String(value.subdomainIntervalDays) };
}

export function SettingsScreen() {
  const messages = useMessages();
 const [rateFailure,setRateFailure]=useState<Failure>(false);
  const [data, setData] = useState<UserSettings | null>(null);
  const [draft, setDraft] = useState<ReturnType<typeof draftOf> | null>(null);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<'load' | 'save-error' | 'validation' | null>(null);
  const [saved, setSaved] = useState(false);
  const active = useRef(true);
  const submitting = useRef(false);
  const generation = useRef(0);
  const read = useCallback(() => {
    const request = ++generation.current;
    return fetchSettings().then(value => {
      if (active.current && request === generation.current) { setData(value); setDraft(draftOf(value)); setSavedLanguage(value.language); }
    }).catch(reason => {
      if (active.current && request === generation.current) { setRateFailure(failure(reason)); setError('load'); }
    }).finally(() => {
      if (active.current && request === generation.current) setLoading(false);
    });
  }, []);
  const load = () => { setLoading(true); setError(null); setRateFailure(false); return read(); };
  useEffect(() => { active.current = true; const epoch = generation; void read(); return () => { active.current = false; epoch.current++; }; }, [read]);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!data || !draft || submitting.current) return;
    setSaved(false); setError(null);setRateFailure(false);
    let patch: UserSettingsPatch;
    try {
      const values = { language: draft.language, timezone: draft.timezone,
        notifyHour: parseInteger(draft.notifyHour, 23, 0), notifyDays: parseDays(draft.notifyDays),
        notifySslDays: parseDays(draft.notifySslDays),
        subdomainIntervalDays: parseInteger(draft.subdomainIntervalDays, data.limits.maxSubdomainIntervalDays) };
      patch = Object.fromEntries(Object.entries(values).filter(([key, value]) => JSON.stringify(value) !== JSON.stringify(data[key as keyof typeof values])));
    } catch { setError('validation'); return; }
    if (!Object.keys(patch).length) { setDraft(draftOf(data)); return; }
    submitting.current = true; setPending(true);
    try {
      await updateSettings(patch);
      const confirmed = await fetchSettings();
      if (!active.current) return;
      setData(confirmed); setDraft(draftOf(confirmed)); setSavedLanguage(confirmed.language); setSaved(true);
    } catch (reason) { if (active.current) {setRateFailure(failure(reason));setError(reason instanceof Error && reason.message === 'invalid_settings' ? 'validation' : 'save-error');} }
    finally { submitting.current = false; if (active.current) setPending(false); }
  }
  if (loading) return <p className="tg-pad" role="status">{messages.loading}</p>;
  if (!data || !draft) return <div className="tg-pad"><p role="alert">{presentError(rateFailure,messages,messages.settingsLoadFailed)}</p><button className="pv-btn" onClick={load}>{messages.retry}</button></div>;
  const change = (key: keyof typeof draft, value: string) => {
    setDraft({ ...draft, [key]: value }); setSaved(false); setError(null);setRateFailure(false);
  };
  const dirty = JSON.stringify(draft) !== JSON.stringify(draftOf(data));
  return <form className="tg-settings tg-pad" onSubmit={save} aria-busy={pending}>
    <h2>{messages.settingsTitle}</h2>
    <fieldset disabled={pending}>
      <label>{messages.languageLabel}<select value={draft.language} onChange={event => change('language', event.target.value as Language)}><option value="ru">{messages.languageRussian}</option><option value="en">{messages.languageEnglish}</option></select></label>
      <label>{messages.timezoneLabel}<input value={draft.timezone} onChange={event => change('timezone', event.target.value)} autoCapitalize="none" spellCheck={false} /></label>
      <label>{messages.notifyHourLabel}<input type="number" min="0" max="23" step="1" value={draft.notifyHour} onChange={event => change('notifyHour', event.target.value)} /></label>
      <label>{messages.whoisDaysLabel}<input value={draft.notifyDays} onChange={event => change('notifyDays', event.target.value)} /></label>
      <label>{messages.sslDaysLabel}<input value={draft.notifySslDays} onChange={event => change('notifySslDays', event.target.value)} /></label>
      <p className="tg-hint">{messages.daysHelp}</p>
      <label>{messages.intervalLabel}<input type="number" min="1" max={data.limits.maxSubdomainIntervalDays} step="1" value={draft.subdomainIntervalDays} onChange={event => change('subdomainIntervalDays', event.target.value)} /></label>
      <button className="pv-btn pv-btn-primary" type="submit" disabled={!dirty}>{pending ? messages.saving : messages.save}</button>
    </fieldset>
    {error && <p role="alert">{presentError(rateFailure,messages,error === 'validation' ? messages.invalidSettings : messages.settingsSaveFailed)}</p>}
    {saved && <p role="status">{messages.settingsSaved}</p>}
  </form>;
}

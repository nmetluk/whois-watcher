import { failure, presentError, type Failure } from '../lib/api-error';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Icon } from '../components/Icon';
import { setSavedLanguage, useMessages } from '../locales';
import { fetchSettings } from '../lib/api';
import type { UserProfile } from '../lib/settings-contract';

interface MoreScreenProps {
  go: (target: { screen: 'groups' | 'wishlist' | 'stats' | 'import' | 'settings' | 'add' }) => void;
  toast: (message: string, icon?: string) => void;
  theme: 'light' | 'dark';
  setTheme: (theme: 'light' | 'dark') => void;
}

export const MoreScreen: React.FC<MoreScreenProps> = ({ go, theme, setTheme }) => {
  const messages = useMessages();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Failure>(false);
  const active = useRef(true), generation = useRef(0);
  const read = useCallback(() => {
    const request = ++generation.current;
    return fetchSettings().then(value => {
      if (active.current && request === generation.current) { setProfile(value.profile); setSavedLanguage(value.language); }
    }).catch(reason => {
      if (active.current && request === generation.current) { setError(failure(reason)); setProfile(null); }
    }).finally(() => {
      if (active.current && request === generation.current) setLoading(false);
    });
  }, []);
  const load = () => { setLoading(true); setError(false); return read(); };
  useEffect(() => { active.current = true; const epoch = generation; void read(); return () => { active.current = false; epoch.current++; }; }, [read]);
  const name = profile && [profile.firstName, profile.lastName].filter(Boolean).join(' ');
  const row = (label: string, icon: string, target: Parameters<MoreScreenProps['go']>[0]['screen'], count?: number) => <button className="tg-settings-menu" onClick={() => go({ screen: target })}>
    <Icon name={icon} /><span>{label}</span>{count !== undefined && <span>{count}</span>}<Icon name="chevron_right" />
  </button>;
  return <div className="tg-pad tg-pad-b">
    <section className="tg-card" style={{ padding: 16 }}>
      <h2>{messages.profileTitle}</h2>
      {loading ? <p role="status">{messages.loading}</p> : error || !profile ? <><p role="alert">{presentError(error,messages,messages.settingsLoadFailed)}</p><button className="pv-btn" onClick={load}>{messages.retry}</button></> : <>
        {name && <p>{name}</p>}
        {profile.username && <p>@{profile.username.replace(/^@/, '')}</p>}
        <p>{messages.domainsCountLabel}: {profile.domainsCount}</p>
        <p>{messages.wishlistCountLabel}: {profile.wishlistCount}</p>
      </>}
    </section>
    <h3>{messages.organizationLabel}</h3>
    {row(messages.groupsLabel, 'folder_special', 'groups')}
    {row('Wishlist', 'target', 'wishlist', profile?.wishlistCount)}
    {row(messages.statsLabel, 'insights', 'stats')}
    {row(messages.addDomainTitle, 'add', 'add')}
    <h3>{messages.dataLabel}</h3>
    {row(messages.transferTitle, 'upload_file', 'import')}
    <h3>{messages.appLabel}</h3>
    {row(messages.settingsTitle, 'settings', 'settings')}
    <label className="tg-settings-toggle"><input type="checkbox" checked={theme === 'dark'} onChange={() => setTheme(theme === 'dark' ? 'light' : 'dark')} />{messages.darkThemeLabel}</label>
    <p className="tg-hint">Whois Watcher · {messages.serviceFree}</p>
  </div>;
};
export { StatsScreen } from './StatsScreen';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Icon } from '../components/Icon';
import { setSavedLanguage, useMessages } from '../locales';
import { fetchSettings } from '../lib/api';
import type { UserProfile } from '../lib/settings-contract';

interface MoreScreenProps {
  go: (target: { screen?: string; tab?: string }) => void;
  toast: (message: string, icon?: string) => void;
  theme: 'light' | 'dark';
  setTheme: (theme: 'light' | 'dark') => void;
}

export const MoreScreen: React.FC<MoreScreenProps> = ({ go, theme, setTheme }) => {
  const messages = useMessages();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const active = useRef(true);
  const load = useCallback(async () => {
    setLoading(true); setError(false);
    try {
      const value = await fetchSettings();
      if (!active.current) return;
      setProfile(value.profile); setSavedLanguage(value.language);
    } catch { if (active.current) { setError(true); setProfile(null); } }
    finally { if (active.current) setLoading(false); }
  }, []);
  useEffect(() => { active.current = true; void load(); return () => { active.current = false; }; }, [load]);
  const name = profile && [profile.firstName, profile.lastName].filter(Boolean).join(' ');
  const row = (label: string, icon: string, target: string, count?: number) => <button className="tg-settings-menu" onClick={() => go({ screen: target })}>
    <Icon name={icon} /><span>{label}</span>{count !== undefined && <span>{count}</span>}<Icon name="chevron_right" />
  </button>;
  return <div className="tg-pad tg-pad-b">
    <section className="tg-card" style={{ padding: 16 }}>
      <h2>{messages.profileTitle}</h2>
      {loading ? <p role="status">{messages.loading}</p> : error || !profile ? <><p role="alert">{messages.settingsLoadFailed}</p><button className="pv-btn" onClick={load}>{messages.retry}</button></> : <>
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
    {row(messages.importLabel, 'upload_file', 'import')}
    <h3>{messages.appLabel}</h3>
    {row(messages.settingsTitle, 'settings', 'settings')}
    <label className="tg-settings-toggle"><input type="checkbox" checked={theme === 'dark'} onChange={() => setTheme(theme === 'dark' ? 'light' : 'dark')} />{messages.darkThemeLabel}</label>
    <p className="tg-hint">Whois Watcher · {messages.serviceFree}</p>
  </div>;
};
export const GroupsScreen: React.FC<any> = ({go}) => <div className="tg-pad"><div className="tg-card">Группы (stub — TASK-0073)<button onClick={()=>go({tab:'list'})}>Назад</button></div></div>;
export const WishlistScreen: React.FC<any> = () => <div className="tg-pad"><div className="tg-card">Wishlist (stub)<button className="pv-btn" onClick={()=>console.log('Add (stub)')}>Добавить</button></div></div>;
export const StatsScreen: React.FC<any> = () => <div className="tg-pad"><div className="tg-card">Статистика (stub)</div></div>;
export const ImportScreen: React.FC<any> = () => <div className="tg-pad"><div className="tg-card">Импорт (stub)<button className="pv-btn" onClick={()=>console.log('Импорт (stub)')}>Выбрать файл</button></div></div>;

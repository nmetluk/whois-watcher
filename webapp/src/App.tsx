import { initialListState } from './lib/portfolio';
import type { ListState, PortfolioFilter } from './lib/portfolio';
import { ImportScreen } from './screens/ImportScreen';
import { WishlistScreen } from './screens/WishlistScreen';
import { GroupsScreen } from './screens/GroupsScreen';
import type { Group } from './lib/groups';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Icon } from './components/Icon';
import { initTelegram, syncTheme, setupBackButton, getTg } from './lib/telegram';
import { ListScreen } from './screens/ListScreen';
import { DomainScreen } from './screens/DomainScreen';
import { DashboardScreen } from './screens/DashboardScreen';
import { CalendarScreen } from './screens/CalendarScreen';
import { AlertsScreen } from './screens/AlertsScreen';
import { MoreScreen, StatsScreen } from './screens/MoreScreen';
import { AddScreen } from './screens/AddScreen';
import { getLanguageRevision, setSavedLanguage, useMessages } from './locales';
import { SettingsScreen } from './screens/SettingsScreen';
import { fetchSettings } from './lib/api';
import type { WebAppDomain } from './lib/api';

const TABS = [ { id: 'list', icon: 'language', label: 'tabDomains' }, { id: 'dashboard', icon: 'monitoring', label: 'tabDashboard' }, { id: 'calendar', icon: 'calendar_month', label: 'tabCalendar' }, { id: 'alerts', icon: 'notifications', label: 'tabAlerts' }, { id: 'more', icon: 'menu', label: 'tabMore' } ] as const;
type TabId = typeof TABS[number]['id'];
type MenuScreen = 'groups' | 'wishlist' | 'stats' | 'import' | 'settings' | 'add';
type StackEntry = { type: 'domain'; id: number; d: WebAppDomain } | { type: MenuScreen };

export default function App() {
  const messages = useMessages();
  useEffect(() => {
    let active = true;
    const revision = getLanguageRevision();
    fetchSettings().then(value => { if (active && revision === getLanguageRevision()) setSavedLanguage(value.language); }).catch(() => {});
    return () => { active = false; };
  }, []);
  const [, setTheme] = useState<'light' | 'dark'>('light');
  const [listState, setListState] = useState<ListState>(initialListState);
  const bodyRef = useRef<HTMLDivElement>(null);
  const listScroll = useRef(0);
  const changeList = useCallback((state: ListState) => { listScroll.current = 0; setListState(state); }, []);
  const restoreListScroll = useCallback(() => { requestAnimationFrame(() => { if (bodyRef.current) bodyRef.current.scrollTop = listScroll.current; }); }, []);
  const [groupFilter, setGroupFilter] = useState<Group | null>(null);
  const [groupNotice, setGroupNotice] = useState(false);
  const [tab, setTab] = useState<TabId>('list');
  const [stack, setStack] = useState<StackEntry[]>([]);
  const [toastMsg, setToastMsg] = useState<{ msg: string; icon?: string } | null>(null);
  const [currentTheme, setCurrentTheme] = useState<'light' | 'dark'>('light');

  initTelegram();

  useEffect(() => { syncTheme(setTheme); }, []);

  const top = stack[stack.length - 1] || null;
  const showBack = !!top;

  const back = useCallback(() => setStack(p => p.slice(0, -1)), []);

  useEffect(() => { setupBackButton(back, showBack); }, [showBack, back]);

  const toastTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(toastTimer.current), []);
  const toast = useCallback((msg: string, icon = 'check_circle') => { setToastMsg({ msg, icon }); clearTimeout(toastTimer.current); toastTimer.current = setTimeout(() => setToastMsg(null), 2200); }, []);

  const push = (s: StackEntry) => { if (tab === 'list' && !top) listScroll.current = bodyRef.current?.scrollTop ?? 0; setStack(p => [...p, s]); if (bodyRef.current) bodyRef.current.scrollTop = 0; };
  const goTab = (t: TabId) => { setStack([]); setTab(t); };
  const go = (opts: { screen?: MenuScreen; tab?: TabId; filter?: PortfolioFilter }) => { setStack([]); if (opts.tab) setTab(opts.tab); if (opts.screen) { setTab('more'); push({ type: opts.screen }); } if (opts.filter) { openList(opts.filter); } };

  const openList = (filter: PortfolioFilter) => { setGroupFilter(null); setGroupNotice(false); changeList({ ...initialListState, filter }); goTab('list'); };
  const openGroup = (group: Group) => { changeList(initialListState); setGroupFilter(group); setGroupNotice(false); goTab('list'); };
  const openDomain = (d: WebAppDomain) => push(d.isWishlist || d.id < 0 ? { type: 'wishlist' } : { type: 'domain', id: d.id, d });

  // MainButton не используем: карточка домена имеет собственные quick-actions (TASK-0087)
  useEffect(() => { getTg()?.MainButton?.hide(); }, [top]);

  const showTabbar = !top;
  let headerTitle: string = messages[TABS.find(t => t.id === tab)!.label];
  if (top) headerTitle = top.type === 'domain' ? (top.d?.unicode || 'Домен') : (top.type === 'add' ? messages.addDomainTitle : top.type === 'import' ? messages.transferTitle : top.type === 'wishlist' ? messages.wishTitle : top.type === 'groups' ? messages.groupTitle : top.type === 'settings' ? messages.settingsTitle : top.type || 'Экран');

  const renderScreen = () => {
    if (top && top.type === 'domain') return <DomainScreen key={top.id} d={top.d} onBack={back} toast={toast} onOpenGroup={openGroup} />;
    if (top && top.type === 'groups') return <GroupsScreen onOpen={openGroup} />;
    if (top && top.type === 'wishlist') return <WishlistScreen />;
    if (top && top.type === 'stats') return <StatsScreen />;
    if (top && top.type === 'import') return <ImportScreen />;
    if (top && top.type === 'settings') return <SettingsScreen />;
    if (top && top.type === 'add') return <AddScreen toast={toast} onAdded={() => goTab('list')} />;
    if (tab === 'list') return <ListScreen state={listState} onStateChange={changeList} onLoaded={restoreListScroll} group={groupFilter} notice={groupNotice} onClearGroup={(missing = false) => { changeList({ ...listState, offset: 0 }); setGroupFilter(null); setGroupNotice(missing); }} onOpenDomain={openDomain} onAdd={() => push({ type: 'add' })} />;
    if (tab === 'dashboard') return <DashboardScreen onOpenDomain={openDomain} goToListWithFilter={openList} toast={toast} />;
    if (tab === 'calendar') return <CalendarScreen onOpenDomain={openDomain} toast={toast} />;
    if (tab === 'alerts') return <AlertsScreen onOpenDomain={openDomain} toast={toast} />;
    if (tab === 'more') return <MoreScreen go={go} toast={toast} theme={currentTheme} setTheme={setCurrentTheme} />;
    return <div className="tg-pad">Экран {tab} (stub)</div>;
  };

  return (
    <div className="tg-screen">
      <div className="tg-header">
        {showBack ? <button className="tg-hbtn" aria-label={messages.back} onClick={back}><Icon name="arrow_back" /></button> : <button className="tg-hbtn" onClick={() => toast('Меню')}><Icon name="menu" /></button>}
        <div className="tg-htitle"><b>{headerTitle}</b></div>
      </div>
      <div ref={bodyRef} className="tg-body">{renderScreen()}</div>
      {showTabbar && <div className="tg-tabbar">{TABS.map(t => <button key={t.id} className={`tg-tab ${tab === t.id ? 'active' : ''}`} onClick={() => goTab(t.id)}><Icon name={t.icon} /><span>{messages[t.label]}</span></button>)}</div>}
      {toastMsg && <div className="tg-toast"><Icon name={toastMsg.icon || 'info'} />{toastMsg.msg}</div>}
    </div>
  );
}

import { readStatistics, readCalendar, readJournal } from './read-contracts';
import type { AlertCategory } from './read-contracts';
/* eslint-disable @typescript-eslint/no-explicit-any */
import { getMessages } from '../locales';
import { readUserSettings, readDomainSettings } from './settings-contract';
import type { UserSettingsPatch, DomainSettingsPatch } from './settings-contract';
export type { UserSettings, UserSettingsPatch, DomainSettings, DomainPreferences, DomainSettingsPatch } from './settings-contract';
const BASE = '/api/webapp';

function getInitData(): string {
  const tg = (window as any).Telegram?.WebApp;
  return tg?.initData || '';
}

export async function requestResponse(path: string, init: RequestInit = {}): Promise<Response> {
  const initData = getInitData();
  const headers: Record<string, string> = {
    ...(init.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
    ...(init.headers as any || {}),
  };
  if (initData) {
    headers['X-Telegram-Init-Data'] = initData;
    // also support the tma form if backend prefers
    // headers['Authorization'] = `tma ${initData}`;
  }
  const res = await fetch(`${BASE}${path}`, {
    credentials: 'include',
    ...init,
    headers,
  });
  if (!res.ok) {
    let errBody: any = {};
    try { errBody = await res.json(); } catch {}
    const msg = res.status === 401 ? getMessages().telegramRequired : errBody?.error || `HTTP ${res.status}`;
    const e: any = new Error(msg);
    e.status = res.status;
    throw e;
  }
  return res;
}

async function request(path: string, init: RequestInit = {}): Promise<any> {
  const res = await requestResponse(path, init);
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  get: (p: string) => request(p),
  post: (p: string, body?: any) => request(p, { method: 'POST', body: body ? JSON.stringify(body) : undefined }),
  patch: (p: string, body: unknown) => request(p, { method: 'PATCH', body: JSON.stringify(body) }),
  put: (p: string, body?: any) => request(p, { method: 'PUT', body: body ? JSON.stringify(body) : undefined }),
  del: (p: string) => request(p, { method: 'DELETE' }),
};

export async function fetchPortfolio(params: Record<string, any> = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => { if (v != null) qs.set(k, String(v)); });
  const q = qs.toString();
  return request(`/portfolio${q ? '?' + q : ''}`);
}

export async function toggleNotify(domainId: number | string, enabled: boolean) {
  return api.post(`/domain/${domainId}/toggle`, { enabled });
}

export type AddDomainResponse = {
  ok: true;
  domain: string;
  status: 'added' | 'added_pending' | 'already_tracked';
};

export async function addDomain(domain: string): Promise<AddDomainResponse> {
  const result = await api.post('/add', { domain });
  if (!result || result.ok !== true || typeof result.domain !== 'string'
      || !['added', 'added_pending', 'already_tracked'].includes(result.status)) {
    throw new Error('invalid_response');
  }
  return result;
}

export async function removeDomain(domainId: number | string) {
  return api.del(`/domain/${domainId}`);
}

export async function bulkAction(action: string, ids: Array<number | string>, extra?: any) {
  return api.post('/bulk', { action, ids, ...extra });
}

export async function updateSettings(patch: UserSettingsPatch) {
  return readUserSettings(await api.post('/settings', patch));
}

export async function addWishlist(domain: string) {
  return api.post('/wishlist', { domain });
}

export async function removeWishlist(domain: string) {
  return api.del(`/wishlist/${encodeURIComponent(domain)}`);
}

export async function importDomains(payload: any) {
  return api.post('/import', payload);
}

export async function markAlertsRead(ids: Array<number | string>) {
  return api.post('/alerts/read', { ids });
}

// Types (loose to match design + backend shaping)
export type WebAppDomain = {
  id: number;
  name: string;
  unicode?: string;
  noData?: boolean;
  isWishlist?: boolean;
  daysLeft?: number | null;
  health?: number;
  subCount?: number;
  groups?: any[];
  notify?: Record<string, boolean>;
  flags?: string[];
  cost?: number;
  registrar?: string | null;
  [k: string]: any;
};

export type PortfolioResponse = {
  items: WebAppDomain[];
  total?: number;
  [k: string]: any;
};

export type WebAppAlert = any;

// Additional fetchers used by screens (map to backend read endpoints from 0066)
export async function fetchDashboard() { return readStatistics(await request('/dashboard')); }
export async function fetchStatistics() { return readStatistics(await request('/statistics')); }
export async function fetchCalendar(month?: string, day?: string|null, offset=0) { const qs=new URLSearchParams({limit:'50',offset:String(offset)});if(month)qs.set('month',month);if(day)qs.set('day',day);const data=readCalendar(await request('/calendar?'+qs));if((month&&data.month!==month)||data.day!==(day??null)||data.offset!==offset)throw new Error('invalid_response');return data; }
export async function fetchAlerts(filter:AlertCategory='all',offset=0) {const data=readJournal(await request('/alerts?'+new URLSearchParams({filter,limit:'50',offset:String(offset)})));if(data.filter!==filter||data.offset!==offset)throw new Error('invalid_response');return data;}
export async function fetchSettings() { return readUserSettings(await request('/settings')); }
export async function fetchDomainSettings(id: number | string) { return readDomainSettings(await api.get(`/domain/${id}/settings`)); }
export async function updateDomainSettings(id: number | string, patch: DomainSettingsPatch) { return readDomainSettings(await api.patch(`/domain/${id}/settings`, patch)); }
export async function fetchDomain(id: number | string) { return request(`/domain/${id}`); }

import { readFreshness } from './freshness';
import type { Freshness } from './freshness';
import { ApiError, readRetryAfter } from './api-error';
import { portfolioQuery, readPortfolio } from './portfolio-contract';
import type { PortfolioPage, PortfolioRequest } from './portfolio-contract';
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
    let body: unknown;
    try { body = await res.json(); } catch { body = null; }
    const code = body && typeof body === 'object' && 'error' in body && typeof body.error === 'string' ? body.error : `HTTP ${res.status}`;
    throw new ApiError(res.status, code, readRetryAfter(res.headers.get('Retry-After')), res.status === 401 ? getMessages().telegramRequired : code);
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

export async function fetchPortfolio(params: PortfolioRequest = {}): Promise<PortfolioPage> {
  const query = portfolioQuery(params);
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => { if (value != null) qs.set(key, String(value)); });
  const suffix = qs.toString();
  const response = await requestResponse(`/portfolio${suffix ? '?' + suffix : ''}`);
  let value: unknown;
  try { value = await response.json(); } catch { throw new Error('invalid_response'); }
  return readPortfolio(value, query);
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

// Protocol values use a literal registry; quoted strings are also scanned as icon names.
const BULK_ACTIONS = { delete: `delete`, addToGroup: `add_to_group` } as const;
export type BulkAction = typeof BULK_ACTIONS[keyof typeof BULK_ACTIONS];
export type BulkResponse = { ok: true; action: BulkAction; processed: number; errors: [] };

export function bulkAction(action: typeof BULK_ACTIONS.delete, ids: readonly number[], extra?: Record<string, never>): Promise<BulkResponse>;
export function bulkAction(action: typeof BULK_ACTIONS.addToGroup, ids: readonly number[], extra: { group_id: number }): Promise<BulkResponse>;
export async function bulkAction(
  action: BulkAction, ids: readonly number[], extra: { group_id?: number } = {},
): Promise<BulkResponse> {
  if (action !== BULK_ACTIONS.delete && action !== BULK_ACTIONS.addToGroup) throw new Error('invalid_action');
  if (!Array.isArray(ids) || ids.some(id => !Number.isSafeInteger(id) || id <= 0)) throw new Error('invalid_ids');
  if (!extra || typeof extra !== 'object' || Array.isArray(extra)
      || Object.keys(extra).some(key => key !== 'group_id')
      || (action === BULK_ACTIONS.delete && Object.keys(extra).length > 0)) throw new Error('invalid_payload');
  if (action === BULK_ACTIONS.addToGroup && (!Number.isSafeInteger(extra.group_id) || extra.group_id! <= 0)) throw new Error('invalid_group_id');
  const raw: unknown = await api.post('/bulk', { ...extra, action, ids });
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new Error('invalid_response');
  const value = raw as Record<string, unknown>;
  if (value.ok !== true || value.action !== action || typeof value.processed !== 'number'
      || !Number.isSafeInteger(value.processed) || value.processed < 0 || value.processed > new Set(ids).size
      || !Array.isArray(value.errors) || value.errors.length !== 0) throw new Error('invalid_response');
  return { ok: true, action, processed: value.processed, errors: [] };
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

// Legacy detail/statistics model; portfolio pages use the strict portfolio contract.
export type WebAppDomain = {
  freshness?: Freshness | null;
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

export type PortfolioResponse = PortfolioPage;

export type WebAppAlert = any;

// Additional fetchers used by screens (map to backend read endpoints from 0066)
export async function fetchDashboard() { return readStatistics(await request('/dashboard')); }
export async function fetchStatistics() { return readStatistics(await request('/statistics')); }
export async function fetchCalendar(month?: string, day?: string|null, offset=0) { const qs=new URLSearchParams({limit:'50',offset:String(offset)});if(month)qs.set('month',month);if(day)qs.set('day',day);const data=readCalendar(await request('/calendar?'+qs));if((month&&data.month!==month)||data.day!==(day??null)||data.offset!==offset)throw new Error('invalid_response');return data; }
export async function fetchAlerts(filter:AlertCategory='all',offset=0) {const data=readJournal(await request('/alerts?'+new URLSearchParams({filter,limit:'50',offset:String(offset)})));if(data.filter!==filter||data.offset!==offset)throw new Error('invalid_response');return data;}
export async function fetchSettings() { return readUserSettings(await request('/settings')); }
export async function fetchDomainSettings(id: number | string) { return readDomainSettings(await api.get(`/domain/${id}/settings`)); }
export async function updateDomainSettings(id: number | string, patch: DomainSettingsPatch) { return readDomainSettings(await api.patch(`/domain/${id}/settings`, patch)); }
export async function fetchDomain(id: number | string): Promise<WebAppDomain> {
 const raw:unknown=await request(`/domain/${id}`);
 if(!raw||typeof raw!=='object'||Array.isArray(raw))throw new Error('invalid_response');
 const value=raw as Record<string,unknown>;
 if(!Number.isSafeInteger(value.id)||Number(value.id)<=0||value.id!==Number(id)||value.isWishlist===true)throw new Error('invalid_response');
 if(value.freshness!==undefined&&typeof value.name!=='string')throw new Error('invalid_response');
 const freshness=readFreshness(value.freshness,typeof value.name==='string'?value.name:'');
 return {...value,...(value.freshness===undefined?{}:{freshness})} as WebAppDomain;
}

import { readFreshness, type Freshness } from './freshness';
import { PORTFOLIO_FILTERS } from './portfolio';
import type { PortfolioFilter, PortfolioSort } from './portfolio';

export type PortfolioRequest = { q?: string; filter?: PortfolioFilter; sort?: PortfolioSort; limit?: number; offset?: number; group?: number };
export type PortfolioQuery = { q: string; filter: PortfolioFilter; sort: PortfolioSort; limit: number; offset: number; group: number | null };
export type PortfolioNotify = { expiry: boolean; ns: boolean; registrar: boolean; status: boolean };
export type PortfolioSsl = { issuer: string; validTo: string; daysLeft: number; grade: 'A+' | 'B' | 'expired'; tls: string };
export type PortfolioDns = { a: string[]; aaaa: string[]; ns: string[]; provider: string | null; asn: number | null; asnOrg: string | null; dnssec: boolean };
export type PortfolioEmail = { mx: string | null; hasMX: boolean; spf: boolean; dkim: boolean; dmarc: string | null };
type Item = { id: number; name: string; unicode: string; noData: boolean; daysLeft: number | null; health: number; subCount: number; groups: number[]; flags: string[]; registrar: string | null; notify: PortfolioNotify; cost: number; registered: string | null; expires: string | null; updated: string | null; addedAt: string | null; lastCheck: string | null };
export type TrackedItem = Item & { freshness?: Freshness | null; lastCheck: string; isWishlist: false; registrarHost: string | null; ssl: PortfolioSsl | null; dns: PortfolioDns | null; email: PortfolioEmail | null };
export type WishlistItem = Item & { isWishlist: true; registrableDomain: string; isSubdomain: boolean; isRegistered: boolean | null; lookupError: boolean; groups: []; ssl: null; dns: null; email: null };
export type PortfolioItem = TrackedItem | WishlistItem;
export type PortfolioPage = { items: PortfolioItem[]; total: number; limit: number; offset: number; query: PortfolioQuery; querySource: 'server' | 'legacy-request' };

type Obj = Record<string, unknown>;
// Protocol field keys, kept separate from the quoted-string icon inventory.
const ECHO_KEYS = [`filter`, `sort`, `q`] as const;
const bad = (): never => { throw new Error('invalid_response'); };
function obj(value: unknown): Obj { if (!value || typeof value !== 'object' || Array.isArray(value)) bad(); return value as Obj; }
function str(value: unknown): string { if (typeof value !== 'string') bad(); return value as string; }
function nonempty(value: unknown): string { const text = str(value); if (!text.trim()) bad(); return text; }
function bool(value: unknown): boolean { if (typeof value !== 'boolean') bad(); return value as boolean; }
function integer(value: unknown): number { if (typeof value !== 'number' || !Number.isSafeInteger(value)) bad(); return value as number; }
function count(value: unknown): number { const n = integer(value); if (n < 0) bad(); return n; }
function positive(value: unknown): number { const n = count(value); if (n === 0) bad(); return n; }
function list(value: unknown): unknown[] { if (!Array.isArray(value)) bad(); return value as unknown[]; }
function nullable<T>(value: unknown, read: (x: unknown) => T): T | null { return value === null ? null : read(value); }
function displayDate(value: unknown): string { const text = str(value); if (!/^\d{2}\.\d{2}\.\d{4}$/.test(text)) bad(); const [d, m, y] = text.split('.').map(Number); const date = new Date(0); date.setUTCFullYear(y, m - 1, d); if (y < 1 || date.getUTCFullYear() !== y || date.getUTCMonth() !== m - 1 || date.getUTCDate() !== d) bad(); return text; }
function timestamp(value: unknown): string { const text = str(value); if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})?$/.test(text) || !Number.isFinite(Date.parse(text))) bad(); return text; }
// Python PortfolioQuery uses str.strip (including NEL/control separators, excluding BOM).
function stripQuery(text: string): string {
  const space = (char: string) => {
    const code = char.codePointAt(0)!;
    return (code >= 9 && code <= 13) || (code >= 28 && code <= 32)
      || code === 0x85 || code === 0xa0 || code === 0x1680
      || (code >= 0x2000 && code <= 0x200a) || code === 0x2028
      || code === 0x2029 || code === 0x202f || code === 0x205f || code === 0x3000;
  };
  let start = 0, end = text.length;
  while (start < end && space(text[start])) start++;
  while (end > start && space(text[end - 1])) end--;
  return text.slice(start, end);
}
export function portfolioQuery(params: PortfolioRequest = {}): PortfolioQuery {
  const filter = str(params.filter ?? 'all').toLowerCase(), sort = str(params.sort ?? 'expiry').toLowerCase();
  if (!(PORTFOLIO_FILTERS as readonly string[]).includes(filter) || !['expiry', 'name', 'added', 'health'].includes(sort)) bad();
  const limit = positive(params.limit ?? 50), offset = count(params.offset ?? 0), group = params.group == null ? null : positive(params.group);
  if (limit > 200) bad();
  return { q: stripQuery(str(params.q ?? '')), filter: filter as PortfolioFilter, sort: sort as PortfolioSort, limit, offset, group };
}
function readSsl(value: unknown): PortfolioSsl { const o = obj(value), grade = str(o.grade); if (!['A+', 'B', 'expired'].includes(grade)) bad(); return { issuer: str(o.issuer), validTo: displayDate(o.validTo), daysLeft: integer(o.daysLeft), grade: grade as PortfolioSsl['grade'], tls: nonempty(o.tls) }; }
function readDns(value: unknown): PortfolioDns { const o = obj(value); return { a: list(o.a).map(str), aaaa: list(o.aaaa).map(str), ns: list(o.ns).map(str), provider: nullable(o.provider, str), asn: nullable(o.asn, integer), asnOrg: nullable(o.asnOrg, str), dnssec: bool(o.dnssec) }; }
function readEmail(value: unknown): PortfolioEmail { const o = obj(value); return { mx: nullable(o.mx, str), hasMX: bool(o.hasMX), spf: bool(o.spf), dkim: bool(o.dkim), dmarc: nullable(o.dmarc, str) }; }
export function readPortfolioItem(value: unknown, wishlist: boolean): PortfolioItem {
  const o = obj(value), id = integer(o.id), health = count(o.health), notify = obj(o.notify);
  if (health > 100 || bool(o.isWishlist) !== wishlist || (wishlist ? id >= 0 : id <= 0)) bad();
  const cost = o.cost;
  if (typeof cost !== 'number' || !Number.isFinite(cost) || cost < 0) bad();
  const date = wishlist ? timestamp : displayDate;
  const common: Item = {
    id, name: nonempty(o.name), unicode: nonempty(o.unicode), noData: bool(o.noData), daysLeft: nullable(o.daysLeft, integer), health,
    subCount: count(o.subCount), groups: list(o.groups).map(positive), flags: list(o.flags).map(str), registrar: nullable(o.registrar, str),
    notify: { expiry: bool(notify.expiry), ns: bool(notify.ns), registrar: bool(notify.registrar), status: bool(notify.status) }, cost: cost as number,
    registered: nullable(o.registered, date), expires: nullable(o.expires, date), updated: nullable(o.updated, date), addedAt: nullable(o.addedAt, date),
    lastCheck: wishlist ? nullable(o.lastCheck, timestamp) : nonempty(o.lastCheck),
  };
  if (wishlist) {
    if (common.groups.length || o.ssl !== null || o.dns !== null || o.email !== null) bad();
    return { ...common, isWishlist: true, groups: [], ssl: null, dns: null, email: null, registrableDomain: nonempty(o.registrableDomain), isSubdomain: bool(o.isSubdomain), isRegistered: nullable(o.isRegistered, bool), lookupError: bool(o.lookupError) };
  }
  return { ...common, ...(o.freshness===undefined?{}:{freshness:readFreshness(o.freshness,common.name)}), lastCheck: nonempty(o.lastCheck), isWishlist: false, registrarHost: nullable(o.registrarHost, str), ssl: nullable(o.ssl, readSsl), dns: nullable(o.dns, readDns), email: nullable(o.email, readEmail) };
}
export function readPortfolio(value: unknown, query: PortfolioQuery): PortfolioPage {
  const o = obj(value), total = count(o.total), limit = positive(o.limit), offset = count(o.offset);
  if (limit > 200 || limit !== query.limit || offset !== query.offset) bad();
  const legacy = query.filter === 'wish' && query.group === null;
  for (const key of ECHO_KEYS) {
    if (o[key] === undefined && legacy && !Object.hasOwn(o, key)) continue;
    if (str(o[key]) !== query[key]) bad();
  }
  const values = list(o.items);
  if (values.length > limit || values.length > total) bad();
  const items = values.map(value => readPortfolioItem(value, query.filter === 'wish'));
  if (new Set(items.map(item => item.id)).size !== items.length) bad();
  return { items, total, limit, offset, query, querySource: ECHO_KEYS.every(key => Object.hasOwn(o, key)) ? 'server' : 'legacy-request' };
}

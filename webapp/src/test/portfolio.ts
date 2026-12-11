import type { PortfolioFilter, PortfolioSort } from '../lib/portfolio';
import raw from './portfolio-fixtures.json?raw';
import { portfolioQuery, readPortfolio } from '../lib/portfolio-contract';
import type { PortfolioItem, PortfolioPage, PortfolioRequest, TrackedItem, WishlistItem } from '../lib/portfolio-contract';

// Snapshot contents are checked against real Python HTTP producers in pytest.
export const portfolioFixtures = JSON.parse(raw) as Record<string, { request: PortfolioRequest; response: unknown }>;
const tracked = readPortfolio(portfolioFixtures.tracked.response, portfolioQuery(portfolioFixtures.tracked.request)).items[1];
const wish = readPortfolio(portfolioFixtures.wish_legacy.response, portfolioQuery(portfolioFixtures.wish_legacy.request)).items[0];
if (tracked.isWishlist || !wish.isWishlist) throw new Error('invalid_fixture');
export function trackedItem(id = 1, patch: Partial<TrackedItem> = {}): TrackedItem {
  const value = { ...tracked as TrackedItem, id, name: `page-${id}.com`, unicode: `page-${id}.com`, ...patch };
  // Synthetic renamed fixture identities must rename their observation targets too.
  if(value.freshness && patch.freshness===undefined){const f=value.freshness;const parent=value.name===f.whois.target||value.name.endsWith('.'+f.whois.target)?f.whois.target:value.name;value.freshness={...f,whois:{...f.whois,target:parent},dns:{...f.dns,target:value.name},ssl:{...f.ssl,target:value.name},email:{...f.email,target:value.name}};}
  return value;
}
export function wishlistItem(id = -9, name = 'denic.example.de', patch: Partial<WishlistItem> = {}): WishlistItem {
  return { ...wish as WishlistItem, id, name, unicode: name, ...patch };
}
export function portfolioWire(items: PortfolioItem[] = [], total = items.length, params: PortfolioRequest = {}) {
  const query = portfolioQuery(params);
  return { items, total, limit: query.limit, offset: query.offset, filter: query.filter, sort: query.sort, q: query.q };
}
export function portfolioPage(items: PortfolioItem[] = [], total = items.length, params: PortfolioRequest = {}): PortfolioPage {
  return readPortfolio(portfolioWire(items, total, params), portfolioQuery(params));
}

export function requestFromUrl(url: URL): PortfolioRequest {
  const p = url.searchParams;
  const query = portfolioQuery({q:p.get('q')??'',filter:(p.get('filter')??'all') as PortfolioFilter,sort:(p.get('sort')??'expiry') as PortfolioSort,limit:Number(p.get('limit')??50),offset:Number(p.get('offset')??0),group:p.has('group')?Number(p.get('group')):undefined});
  return {...query,group:query.group??undefined};
}

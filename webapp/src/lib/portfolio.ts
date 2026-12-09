export const PORTFOLIO_FILTERS = ['all', 'soon', 'crit', 'problem', 'expired', 'nodata', 'silent', 'wish', 'ssl_near', 'no_dmarc'] as const;
export type PortfolioFilter = typeof PORTFOLIO_FILTERS[number];
export type PortfolioSort = 'expiry' | 'name' | 'added' | 'health';
export type ListState = { query: string; filter: PortfolioFilter; sort: PortfolioSort; offset: number };
export const initialListState: ListState = { query: '', filter: 'all', sort: 'expiry', offset: 0 };
export const PAGE_SIZE = 50;

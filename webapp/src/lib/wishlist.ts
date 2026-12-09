import { api } from './api';
export type Wish = { id: number; name: string; unicode: string; registrableDomain: string; isSubdomain: boolean; isWishlist: true; noData: boolean; isRegistered: boolean | null; registrar: string | null; expires: string | null; addedAt: string; lastCheck: string | null; lookupError: boolean };
export type WishPage = { items: Wish[]; total: number; limit: number; offset: number };
export function readWishPage(value: unknown): WishPage {
  const page = value as WishPage;
  if (!page || !Array.isArray(page.items) || !Number.isInteger(page.total) || page.total < 0 || !Number.isInteger(page.offset) || page.offset < 0 || !Number.isInteger(page.limit) || page.limit < 1 || page.limit > 200) throw new Error('invalid_response');
  for (const w of page.items) if (!w || !Number.isSafeInteger(w.id) || w.id >= 0 || w.isWishlist !== true || typeof w.name !== 'string' || typeof w.unicode !== 'string' || typeof w.registrableDomain !== 'string' || typeof w.isSubdomain !== 'boolean' || typeof w.noData !== 'boolean' || (w.isRegistered !== null && typeof w.isRegistered !== 'boolean') || typeof w.addedAt !== 'string') throw new Error('invalid_response');
  return page;
}
export async function fetchWishlist(offset = 0, limit = 50) { return readWishPage(await api.get(`/wishlist?limit=${limit}&offset=${offset}`)); }
export async function addWish(domain: string) {
  const result = await api.post('/wishlist', {domain});
  if (result?.ok !== true || typeof result.domain !== 'string' || !['added','already_wishlist'].includes(result.status)) throw new Error('invalid_response');
  return result as {ok:true; domain:string; status:'added'|'already_wishlist'};
}
export async function removeWish(domain: string) {
  const result = await api.del(`/wishlist/${encodeURIComponent(domain)}`);
  if (result?.ok !== true || typeof result.domain !== 'string' || typeof result.removed !== 'boolean') throw new Error('invalid_response');
  return result as {ok:true; domain:string; removed:boolean};
}

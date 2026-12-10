import { failure, presentError, type Failure } from '../lib/api-error';
import { useEffect, useRef, useState } from 'react';
import { addWish, fetchWishlist, removeWish } from '../lib/wishlist';
import type { Wish, WishPage } from '../lib/wishlist';
import { useMessages } from '../locales';

export function WishlistScreen() {
  const m = useMessages();
  const [page, setPage] = useState<WishPage | null>(null);
  const [offset, setOffset] = useState(0), [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true), [loadError, setLoadError] = useState<Failure>(false);
  const [rateFailure,setRateFailure]=useState<Failure>(false);
  const [domain, setDomain] = useState(''), [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<'added'|'already_wishlist'|null>(null);
  const [pending, setPending] = useState(false), [confirm, setConfirm] = useState<Wish | null>(null);
  const active = useRef(true), busy = useRef(false), generation = useRef(0);
  useEffect(() => {
    active.current = true; const id = ++generation.current; setLoading(true); setLoadError(false);
    fetchWishlist(offset).then(value => {
      if (!active.current || id !== generation.current) return;
      if (offset > 0 && !value.items.length) { setOffset(Math.max(0, offset - 50)); return; }
      setPage(value);
    }).catch((e) => { if (active.current && id === generation.current) setLoadError(failure(e)); })
      .finally(() => { if (active.current && id === generation.current) setLoading(false); });
    return () => { active.current = false; generation.current++; };
  }, [offset, retry]);
  function errorMessage() {
    if (error === 'limit_reached') return m.wishLimit;
    if (error === 'queue_unavailable') return m.wishQueue;
    if (error === 'invalid_domain' || error === 'invalid_payload') return m.wishInvalid;
    if (error === 'auth') return m.telegramRequired;
    return m.wishWriteError;
  }
  async function write(remove = false) {
    if (busy.current) return;
    if (!remove && !domain.trim()) { setError('invalid_domain');setRateFailure(false); return; }
    busy.current = true; setPending(true); setError(null);setRateFailure(false); setResult(null);
    try {
      if (remove && confirm) await removeWish(confirm.name);
      else {
        const response = await addWish(domain);
        if (active.current) { setResult(response.status); setDomain(''); }
      }
      if (active.current) { setConfirm(null); if (offset) setOffset(0); else setRetry(v => v + 1); }
    } catch (e: unknown) {
      if (active.current) { const failure = e as {status?:number;message?:string}; setRateFailure({reason:e}); setError(failure.status === 401 ? 'auth' : failure.message || 'error'); }
    } finally { busy.current = false; if (active.current) setPending(false); }
  }
  return <div className="tg-pad tg-pad-b"><h2>{m.wishTitle}</h2><p>{m.wishHelp}</p>
    <form className="tg-card group-form" onSubmit={event => {event.preventDefault(); void write();}}><fieldset disabled={pending}><label>{m.wishName}<input value={domain} onChange={event => {setDomain(event.target.value);setError(null);setRateFailure(false);}} autoCapitalize="none" autoCorrect="off" /></label><button className="pv-btn pv-btn-primary" type="submit">{pending ? m.wishPending : m.wishAdd}</button></fieldset></form>
    {error && <p role="alert">{presentError(rateFailure,m,errorMessage())}</p>}{result && <p role="status">{result === 'added' ? m.wishAdded : m.wishDuplicate}</p>}
    {loading && <p role="status">{m.wishLoading}</p>}
    {loadError && <p role="alert">{presentError(loadError,m,m.wishLoadError)} <button className="pv-btn" disabled={pending} onClick={() => setRetry(v => v+1)}>{m.groupRetry}</button></p>}
    {!loading && !loadError && page && <><p>{m.wishTotal}: {page.total}</p>{!page.items.length && <p>{m.wishEmpty}</p>}
      {page.items.map(item => <section key={item.id} className="tg-card group-card"><h3>{item.unicode}</h3>
        {item.isSubdomain && <p>{m.wishParent}: <b>{item.registrableDomain}</b></p>}
        <p>{item.isRegistered === null ? m.wishUnknown : item.isRegistered ? m.wishRegistered : m.wishFree}</p>
        {item.lookupError && <p>{m.wishLookupError}</p>}
        {item.registrar && <p>{m.wishRegistrar}: {item.registrar}</p>}{item.expires && <p>{m.wishExpiry}: {item.expires}</p>}
        <p>{m.wishAddedAt}: {item.addedAt}</p>{item.lastCheck && <p>{m.wishLastCheck}: {item.lastCheck}</p>}
        <button className="pv-btn" disabled={pending} onClick={() => {setConfirm(item);setError(null);setRateFailure(false);setResult(null);}}>{m.wishDelete} {item.unicode}</button>
      </section>)}
      <div className="group-actions"><button className="pv-btn" disabled={pending || !offset} onClick={() => {setResult(null);setOffset(Math.max(0,offset-50));}}>{m.wishPrevious}</button><button className="pv-btn" disabled={pending || offset+page.items.length >= page.total} onClick={() => {setResult(null);setOffset(offset+50);}}>{m.wishNext}</button></div>
    </>}
    {confirm && <section role="dialog" aria-label={m.wishConfirm} className="tg-card group-card"><p>{m.wishConfirm}</p><b>{confirm.unicode}</b><div className="group-actions"><button className="pv-btn" disabled={pending} onClick={() => write(true)}>{m.wishDelete}</button><button className="pv-btn" disabled={pending} onClick={() => {setConfirm(null);setError(null);setRateFailure(false);}}>{m.groupCancel}</button></div></section>}
  </div>;
}

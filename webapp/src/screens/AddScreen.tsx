import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { addDomain } from '../lib/api';
import { getMessages } from '../locales';

interface AddScreenProps {
  onAdded: () => void;
  toast: (message: string, icon?: string) => void;
}

export function AddScreen({ onAdded, toast }: AddScreenProps) {
  const messages = getMessages();
  const inputId = useId();
  const [domain, setDomain] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submitting = useRef(false);
  const active = useRef(true);
  useEffect(() => {
    active.current = true;
    return () => { active.current = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!domain.trim() || submitting.current) return;
    submitting.current = true;
    setPending(true);
    setError(null);
    try {
      const result = await addDomain(domain.trim());
      if (!active.current) return;
      const success = result.status === 'added_pending'
        ? messages.domainAddedPending
        : result.status === 'already_tracked'
          ? messages.domainAlreadyTracked : messages.domainAdded;
      toast(success.replace('{domain}', result.domain), 'check_circle');
      onAdded();
    } catch (reason) {
      if (!active.current) return;
      const code = reason instanceof Error ? reason.message : '';
      const status = reason && typeof reason === 'object' && 'status' in reason ? reason.status : null;
      setError(status === 401 ? messages.telegramRequired
        : code === 'invalid_domain' ? messages.invalidDomain
          : code === 'limit_reached' ? messages.domainLimitReached
            : code === 'queue_unavailable' ? messages.queueUnavailable
              : messages.addDomainFailed);
    } finally {
      submitting.current = false;
      if (active.current) setPending(false);
    }
  }

  return <form className="tg-add-domain" onSubmit={submit} aria-busy={pending}>
    <h2>{messages.addDomainTitle}</h2>
    <p>{messages.addDomainDescription}</p>
    <label htmlFor={inputId}>{messages.domainLabel}</label>
    <input id={inputId} value={domain} onChange={event => {
      setDomain(event.target.value);
      setError(null);
    }} placeholder={messages.domainPlaceholder} inputMode="url" autoCapitalize="none"
      autoComplete="off" spellCheck={false} disabled={pending}
      aria-invalid={Boolean(error)} aria-describedby={error ? `${inputId}-error` : undefined} />
    {error && <p id={`${inputId}-error`} role="alert">{error}</p>}
    <button className="pv-btn primary" type="submit" disabled={pending || !domain.trim()}>
      {pending ? messages.addingDomain : messages.addDomainTitle}
    </button>
  </form>;
}

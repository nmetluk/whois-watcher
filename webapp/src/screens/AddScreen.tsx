import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { addDomain } from '../lib/api';
import { getMessages, useMessages } from '../locales';

interface AddScreenProps {
  onAdded: () => void;
  toast: (message: string, icon?: string) => void;
}

export function AddScreen({ onAdded, toast }: AddScreenProps) {
  const messages = useMessages();
  const inputId = useId();
  const [domain, setDomain] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<'telegramRequired' | 'invalidDomain' | 'domainLimitReached' | 'queueUnavailable' | 'addDomainFailed' | null>(null);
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
      const currentMessages = getMessages();
      const success = result.status === 'added_pending'
        ? currentMessages.domainAddedPending
        : result.status === 'already_tracked'
          ? currentMessages.domainAlreadyTracked : currentMessages.domainAdded;
      toast(success.replace('{domain}', result.domain), 'check_circle');
      onAdded();
    } catch (reason) {
      if (!active.current) return;
      const code = reason instanceof Error ? reason.message : '';
      const status = reason && typeof reason === 'object' && 'status' in reason ? reason.status : null;
      setError(status === 401 ? 'telegramRequired'
        : code === 'invalid_domain' ? 'invalidDomain'
          : code === 'limit_reached' ? 'domainLimitReached'
            : code === 'queue_unavailable' ? 'queueUnavailable'
              : 'addDomainFailed');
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
    {error && <p id={`${inputId}-error`} role="alert">{messages[error]}</p>}
    <button className="pv-btn primary" type="submit" disabled={pending || !domain.trim()}>
      {pending ? messages.addingDomain : messages.addDomainTitle}
    </button>
  </form>;
}

import type { getMessages } from '../locales';
export class ApiError extends Error {
  readonly status: number; readonly code: string; readonly retryAfter: number | null;
  constructor(status: number, code: string, retryAfter: number | null, message = code) { super(message); this.status=status; this.code=code; this.retryAfter=retryAfter; }
}
export function readRetryAfter(value: string | null): number | null {
  if (!value || !/^\d+$/.test(value)) return null;
  const seconds = Number(value);
  return Number.isSafeInteger(seconds) && seconds > 0 ? seconds : null;
}
export type Failure = false | { reason: unknown };
export const failure = (reason: unknown): Failure => ({reason});
export function presentError(value: unknown, messages: ReturnType<typeof getMessages>, fallback: string): string {
  const reason = value && typeof value === 'object' && 'reason' in value ? value.reason : value;
  if (!(reason instanceof ApiError)) return fallback;
  if (reason.status === 503 && reason.code === 'commit_unknown') return messages.commitUnknown;
  if (!((reason.status === 429 && reason.code === 'rate_limited') || (reason.status === 503 && reason.code === 'rate_limit_unavailable'))) return fallback;
  const text = reason.code === 'rate_limited' ? messages.rateLimited : messages.rateUnavailable;
  return text + ' ' + (reason.retryAfter === null ? messages.rateRetry : messages.rateWait.replace('{seconds}', String(reason.retryAfter)));
}

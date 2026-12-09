import type { Language } from '../locales';

export type SettingsLimits = { maxSubdomainIntervalDays: number };
export type UserProfile = { firstName: string | null; lastName: string | null; username: string | null; domainsCount: number; wishlistCount: number };
export type UserPreferences = { language: Language; timezone: string; notifyHour: number; notifyDays: number[]; notifySslDays: number[]; subdomainIntervalDays: number };
export type UserSettings = UserPreferences & { profile: UserProfile; limits: SettingsLimits };
export type UserSettingsPatch = Partial<UserPreferences>;

export const DOMAIN_BOOLEAN_FIELDS = [
  'notify_expiry', 'notify_ns_change', 'notify_registrar_change', 'notify_status_change',
  'notify_registrant_change', 'notify_problem', 'is_muted', 'track_ssl', 'notify_ssl_expiry',
  'notify_ssl_change_issuer', 'track_dns', 'notify_dns_a_change', 'notify_dns_aaaa_change',
  'notify_dns_ns_change', 'notify_dns_unreachable', 'mute_ip_same_ns', 'track_email',
  'notify_email_change', 'track_subdomains', 'notify_subdomain_new', 'notify_subdomain_removed',
] as const;
export type DomainBooleanField = typeof DOMAIN_BOOLEAN_FIELDS[number];
export type DomainPreferences = Record<DomainBooleanField, boolean> & {
  notify_days: number[] | null; notify_ssl_days_override: number[] | null; subdomain_check_interval_override: number | null;
};
export type DomainSettings = { domainId: number; settings: DomainPreferences; effective: { notify_days: number[]; notify_ssl_days: number[]; subdomain_check_interval_days: number }; limits: SettingsLimits };
export type DomainSettingsPatch = Partial<DomainPreferences>;

function object(value: unknown): value is Record<string, unknown> { return Boolean(value) && typeof value === 'object' && !Array.isArray(value); }
function integer(value: unknown): value is number { return typeof value === 'number' && Number.isInteger(value); }
function days(value: unknown): value is number[] { return Array.isArray(value) && value.length >= 1 && value.length <= 10 && value.every(n => integer(n) && n >= 1 && n <= 365); }
function limits(value: unknown): value is SettingsLimits { return object(value) && integer(value.maxSubdomainIntervalDays) && value.maxSubdomainIntervalDays >= 1; }
function profile(value: unknown): value is UserProfile {
  return object(value) && ['firstName', 'lastName', 'username'].every(key => value[key] === null || typeof value[key] === 'string')
    && integer(value.domainsCount) && value.domainsCount >= 0 && integer(value.wishlistCount) && value.wishlistCount >= 0;
}
function isUserSettings(value: unknown): value is UserSettings {
  return object(value) && (value.language === 'ru' || value.language === 'en') && typeof value.timezone === 'string'
    && integer(value.notifyHour) && value.notifyHour >= 0 && value.notifyHour <= 23
    && days(value.notifyDays) && days(value.notifySslDays) && integer(value.subdomainIntervalDays) && value.subdomainIntervalDays >= 1
    && limits(value.limits) && value.subdomainIntervalDays <= value.limits.maxSubdomainIntervalDays && profile(value.profile);
}
export function readUserSettings(value: unknown): UserSettings {
  if (!isUserSettings(value)) throw new Error('invalid_response');
  return value;
}
function isDomainSettings(value: unknown): value is DomainSettings {
  if (!object(value) || !object(value.settings) || !object(value.effective) || !limits(value.limits) || !integer(value.domainId)) return false;
  const raw = value.settings;
  return DOMAIN_BOOLEAN_FIELDS.every(key => typeof raw[key] === 'boolean')
    && (raw.notify_days === null || days(raw.notify_days)) && (raw.notify_ssl_days_override === null || days(raw.notify_ssl_days_override))
    && (raw.subdomain_check_interval_override === null || (integer(raw.subdomain_check_interval_override) && raw.subdomain_check_interval_override >= 1 && raw.subdomain_check_interval_override <= value.limits.maxSubdomainIntervalDays))
    && days(value.effective.notify_days) && days(value.effective.notify_ssl_days) && integer(value.effective.subdomain_check_interval_days);
}
export function readDomainSettings(value: unknown): DomainSettings {
  if (!isDomainSettings(value)) throw new Error('invalid_response');
  return value;
}

export function parseDays(text: string): number[] {
  const parts = text.trim().split(/[\s,]+/);
  if (!parts.every(part => /^\d+$/.test(part))) throw new Error('invalid_settings');
  const parsed = parts.map(Number);
  if (!days(parsed)) throw new Error('invalid_settings');
  return parsed;
}
export function parseInteger(text: string, maximum: number, minimum = 1): number {
  if (!/^\d+$/.test(text)) throw new Error('invalid_settings');
  const parsed = Number(text);
  if (!integer(parsed) || parsed < minimum || parsed > maximum) throw new Error('invalid_settings');
  return parsed;
}

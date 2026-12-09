import { DOMAIN_BOOLEAN_FIELDS, type DomainSettings, type DomainBooleanField, type UserSettings } from '../lib/settings-contract';

export function userSettings(): UserSettings {
  return { language: 'ru', timezone: 'UTC', notifyHour: 9, notifyDays: [30, 7, 1], notifySslDays: [14, 7, 3, 1], subdomainIntervalDays: 7,
    limits: { maxSubdomainIntervalDays: 100 }, profile: { firstName: 'Actual', lastName: 'Owner', username: 'owner', domainsCount: 1234, wishlistCount: 456 } };
}
export function domainSettings(): DomainSettings {
  return { domainId: 23, settings: { ...Object.fromEntries(DOMAIN_BOOLEAN_FIELDS.map(field => [field, true])) as Record<DomainBooleanField, boolean>,
    notify_days: [45, 7], notify_ssl_days_override: null, subdomain_check_interval_override: 4 },
    effective: { notify_days: [45, 7], notify_ssl_days: [14, 7, 3, 1], subdomain_check_interval_days: 4 }, limits: { maxSubdomainIntervalDays: 100 } };
}

import { historyEn } from './history';
import { freshnessEn } from './freshness';
import { rateEn } from './rate';
import { readsEn } from './reads';
import { transferEn } from './transfer';
import { wishlistEn } from './wishlist';
import { groupsEn } from './groups';
import { settingsEn } from './settings';
import type { messages as russian } from './ru';

export const messages: { [K in keyof typeof russian]: typeof russian[K] } = {
  ...historyEn,
  ...freshnessEn,
  ...rateEn,
  ...readsEn,
  ...transferEn,
  ...wishlistEn,
  ...groupsEn,
  ...settingsEn,
  telegramRequired: 'Open the app using the button in the Telegram bot. If it is already open in Telegram, close and reopen it.',
  startupErrorTitle: 'Could not open the app',
  startupErrorBody: 'Reload the page. If the error persists, close the app and reopen it from the bot menu.',
  reload: 'Reload',
  addDomainTitle: 'Add domain',
  addDomainDescription: 'Add a domain or subdomain to your portfolio. International domain names are supported.',
  domainLabel: 'Domain name',
  domainPlaceholder: 'example.com',
  addingDomain: 'Adding…',
  domainAdded: '{domain} added to your portfolio.',
  domainAddedPending: '{domain} saved. The first WHOIS check is pending in the background.',
  domainAlreadyTracked: '{domain} is already in your portfolio.',
  invalidDomain: 'Enter a domain such as example.com, without a URL path.',
  domainLimitReached: 'Your domain limit has been reached. Remove an unused domain and try again.',
  queueUnavailable: 'Checks are temporarily unavailable. Please try again later.',
  addDomainFailed: 'Could not add the domain. Check your connection and try again.',
  addDomainEmptyHelp: 'Use the add button to add your first domain.',
};

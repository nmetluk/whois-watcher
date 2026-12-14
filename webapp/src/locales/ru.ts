import { historyRu } from './history';
import { freshnessRu } from './freshness';
import { rateRu } from './rate';
import { readsRu } from './reads';
import { transferRu } from './transfer';
import { wishlistRu } from './wishlist';
import { groupsRu } from './groups';
import { settingsRu } from './settings';

export const messages = {
  ...historyRu,
  ...freshnessRu,
  ...rateRu,
  ...readsRu,
  ...transferRu,
  ...wishlistRu,
  ...groupsRu,
  ...settingsRu,
  telegramRequired: 'Откройте приложение кнопкой в Telegram-боте. Если оно уже открыто в Telegram, закройте его и запустите заново.',
  startupErrorTitle: 'Не удалось открыть приложение',
  startupErrorBody: 'Перезагрузите страницу. Если ошибка повторится, закройте приложение и снова откройте его из меню бота.',
  reload: 'Перезагрузить',
  addDomainTitle: 'Добавить домен',
  addDomainDescription: 'Добавьте домен или поддомен в портфель. Поддерживаются кириллические и другие международные имена.',
  domainLabel: 'Имя домена',
  domainPlaceholder: 'example.com',
  addingDomain: 'Добавляем…',
  domainAdded: '{domain} добавлен в портфель.',
  domainAddedPending: '{domain} сохранён. Первичная WHOIS-проверка ожидает выполнения в фоне.',
  domainAlreadyTracked: '{domain} уже есть в вашем портфеле.',
  invalidDomain: 'Введите домен, например example.com, без пути к странице.',
  domainLimitReached: 'Достигнут лимит доменов. Удалите ненужный домен и повторите попытку.',
  queueUnavailable: 'Проверки временно недоступны. Попробуйте позже.',
  addDomainFailed: 'Не удалось добавить домен. Проверьте соединение и попробуйте ещё раз.',
  addDomainEmptyHelp: 'Нажмите кнопку добавления, чтобы добавить первый домен.',
};

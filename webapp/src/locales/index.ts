import { messages as ru } from './ru';
import { messages as en } from './en';

type TelegramLanguage = { Telegram?: { WebApp?: { initDataUnsafe?: { user?: { language_code?: string } } } } };

export function getMessages() {
  const language = (window as TelegramLanguage).Telegram?.WebApp?.initDataUnsafe?.user?.language_code;
  return language?.toLowerCase().startsWith('en') ? en : ru;
}

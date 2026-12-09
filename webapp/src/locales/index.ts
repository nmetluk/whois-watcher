import { useSyncExternalStore } from 'react';
import { messages as ru } from './ru';
import { messages as en } from './en';

export type Language = 'ru' | 'en';
let savedLanguage: Language | null = null;
let languageRevision = 0;
export function getLanguageRevision() { return languageRevision; }
const listeners = new Set<() => void>();

export function setSavedLanguage(language: Language | null) {
  languageRevision++;
  if (savedLanguage === language) return;
  savedLanguage = language;
  listeners.forEach(listener => listener());
}

function currentLanguage(): Language {
  if (savedLanguage) return savedLanguage;
  const language = window.Telegram?.WebApp?.initDataUnsafe?.user?.language_code;
  return typeof language === 'string' && language.toLowerCase().startsWith('en') ? 'en' : 'ru';
}

export function getMessages() { return currentLanguage() === 'en' ? en : ru; }
export function useMessages() {
  useSyncExternalStore(listener => { listeners.add(listener); return () => { listeners.delete(listener); }; }, currentLanguage);
  return getMessages();
}

export function getLanguage() { return currentLanguage(); }

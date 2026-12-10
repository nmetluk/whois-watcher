/* eslint-disable @typescript-eslint/no-explicit-any */
declare global {
  interface Window {
    Telegram?: {
      WebApp: any;
    };
  }
}

let _inited = false;

export function getTg(): any | null {
  return (window as any).Telegram?.WebApp || null;
}

export function initTelegram(): { isTelegram: boolean } {
  const tg = getTg();
  if (tg && !_inited) {
    try {
      tg.ready?.();
      tg.expand?.();
      tg.enableClosingConfirmation?.();
      _inited = true;
    } catch { /* Telegram integration is optional in browser/unsupported clients. */ }
  }
  return { isTelegram: !!tg };
}

type Dispose = () => void;
interface ThemeSdk {
  colorScheme?: 'light' | 'dark';
  onEvent?: (event: 'themeChanged', callback: () => void) => void;
  offEvent?: (event: 'themeChanged', callback: () => void) => void;
}
interface BackButtonSdk {
  show?: () => void;
  hide?: () => void;
  onClick?: (callback: () => void) => void;
  offClick?: (callback: () => void) => void;
}

export function syncTheme(setTheme: (theme: 'light' | 'dark') => void): Dispose {
  const tg: ThemeSdk | null = getTg();
  if (!tg) return () => {};
  let active = true;
  const apply = () => {
    if (!active) return;
    const theme = tg.colorScheme || 'light';
    setTheme(theme);
    document.documentElement.setAttribute('data-theme', theme);
  };
  apply();
  try { tg.onEvent?.('themeChanged', apply); }
  catch { /* Optional SDK subscription may be unsupported. */ }
  return () => {
    if (!active) return;
    active = false;
    try { tg.offEvent?.('themeChanged', apply); }
    catch { /* Inactive callback is harmless even if removal is unavailable. */ }
  };
}

export function setupBackButton(back: () => void, show: boolean): Dispose {
  const button: BackButtonSdk | undefined = getTg()?.BackButton;
  if (!button) return () => {};
  let active = true;
  const onClick = () => { if (active) back(); };
  try {
    if (show) {
      button.show?.();
      button.onClick?.(onClick);
    } else {
      button.hide?.();
    }
  } catch { /* Telegram integration is optional in browser/unsupported clients. */ }
  return () => {
    if (!active) return;
    active = false;
    if (!show) return;
    try { button.offClick?.(onClick); }
    catch { /* Deactivate even when physical removal is unsupported. */ }
    try { button.hide?.(); }
    catch { /* Optional SDK visibility method may be unsupported. */ }
  };
}

export function setupMainButton(opts: { text?: string; onClick?: () => void; visible?: boolean }) {
  const tg = getTg();
  const mb = tg?.MainButton;
  if (!mb) return;
  try {
    if (opts.visible === false) {
      mb.hide();
      return;
    }
    if (opts.text) mb.setText(opts.text);
    if (opts.onClick) {
      // remove previous if possible, but TG API is limited; caller should manage
      mb.onClick(opts.onClick);
    }
    mb.show();
  } catch { /* Telegram integration is optional in browser/unsupported clients. */ }
}

export function haptic(type: 'success' | 'error' | 'warning' | 'light' | 'medium' | 'heavy' = 'success') {
  const tg = getTg();
  try {
    if (type === 'success' || type === 'error' || type === 'warning') {
      tg?.HapticFeedback?.notificationOccurred?.(type);
    } else {
      tg?.HapticFeedback?.impactOccurred?.(type);
    }
  } catch { /* Telegram integration is optional in browser/unsupported clients. */ }
}

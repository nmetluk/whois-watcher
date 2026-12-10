import { StrictMode, useEffect } from 'react';
import { act, render } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import { setupBackButton, syncTheme } from './telegram';

function sdkDouble() {
  const themes = new Set<() => void>();
  const backs = new Set<() => void>();
  const removedThemes: (() => void)[] = [];
  const removedBacks: (() => void)[] = [];
  const sdk = {
    colorScheme: 'dark',
    onEvent(event: string, callback: () => void) {
      expect(this).toBe(sdk); expect(event).toBe('themeChanged'); themes.add(callback);
    },
    offEvent(event: string, callback: () => void) {
      expect(this).toBe(sdk); expect(event).toBe('themeChanged');
      removedThemes.push(callback); themes.delete(callback);
    },
    BackButton: {
      visible: false,
      show() { this.visible = true; },
      hide() { this.visible = false; },
      onClick(callback: () => void) { expect(this).toBe(sdk.BackButton); backs.add(callback); },
      offClick(callback: () => void) {
        expect(this).toBe(sdk.BackButton); removedBacks.push(callback); backs.delete(callback);
      },
    },
  };
  return { sdk, themes, backs, removedThemes, removedBacks,
    emitTheme() { for (const callback of [...themes]) callback(); },
    emitBack() { for (const callback of [...backs]) callback(); },
  };
}

beforeEach(() => { vi.stubGlobal('Telegram', undefined); });

it('captures SDK and callback identities, preserves foreign handlers and disposes once', () => {
  const old = sdkDouble(), next = sdkDouble();
  const foreignTheme = vi.fn(), foreignBack = vi.fn();
  old.themes.add(foreignTheme); old.backs.add(foreignBack);
  vi.stubGlobal('Telegram', { WebApp: old.sdk });
  const setter = vi.fn(), back = vi.fn();
  const themeCleanup = syncTheme(setter), backCleanup = setupBackButton(back, true);
  const ownedTheme = [...old.themes].find(callback => callback !== foreignTheme)!;
  const ownedBack = [...old.backs].find(callback => callback !== foreignBack)!;
  expect(setter.mock.calls).toEqual([['dark']]);
  old.sdk.colorScheme = 'light'; old.emitTheme(); old.emitBack();
  expect(setter.mock.calls).toEqual([['dark'], ['light']]);
  expect(back).toHaveBeenCalledTimes(1);
  next.themes.add(ownedTheme); next.backs.add(ownedBack);
  vi.stubGlobal('Telegram', { WebApp: next.sdk });
  themeCleanup(); backCleanup(); themeCleanup(); backCleanup();
  expect(old.removedThemes).toEqual([ownedTheme]); expect(old.removedBacks).toEqual([ownedBack]);
  expect(old.themes).toEqual(new Set([foreignTheme])); expect(old.backs).toEqual(new Set([foreignBack]));
  expect(next.themes.has(ownedTheme)).toBe(true); expect(next.backs.has(ownedBack)).toBe(true);
  expect(next.removedThemes).toEqual([]); expect(next.removedBacks).toEqual([]);
  expect(old.sdk.BackButton.visible).toBe(false);
  document.documentElement.setAttribute('data-theme', 'sentinel');
  old.emitTheme(); old.emitBack(); next.emitTheme(); next.emitBack();
  expect(setter).toHaveBeenCalledTimes(2); expect(back).toHaveBeenCalledTimes(1);
  expect(document.documentElement.getAttribute('data-theme')).toBe('sentinel');
  expect(foreignTheme).toHaveBeenCalledTimes(2); expect(foreignBack).toHaveBeenCalledTimes(2);
});

function Bridge({ setter, back, show }: { setter: (theme: 'light' | 'dark') => void; back: () => void; show: boolean }) {
  useEffect(() => syncTheme(setter), [setter]);
  useEffect(() => setupBackButton(back, show), [back, show]);
  return null;
}

it('replaces setters/back callbacks, show/hide and unmount without stale delivery', () => {
  const double = sdkDouble(); vi.stubGlobal('Telegram', { WebApp: double.sdk });
  const setter = vi.fn(), nextSetter = vi.fn(), back = vi.fn(), nextBack = vi.fn();
  const view = render(<StrictMode><Bridge setter={setter} back={back} show /></StrictMode>);
  expect(double.themes.size).toBe(1); expect(double.backs.size).toBe(1);
  const staleTheme = [...double.themes], staleBack = [...double.backs];
  view.rerender(<StrictMode><Bridge setter={nextSetter} back={nextBack} show /></StrictMode>);
  const oldCalls = setter.mock.calls.length;
  act(() => { double.emitTheme(); double.emitBack(); staleTheme.forEach(callback => callback()); staleBack.forEach(callback => callback()); });
  expect(setter).toHaveBeenCalledTimes(oldCalls); expect(back).not.toHaveBeenCalled();
  expect(nextSetter).toHaveBeenCalledTimes(2); expect(nextBack).toHaveBeenCalledTimes(1);
  expect(double.themes.size).toBe(1); expect(double.backs.size).toBe(1);
  view.rerender(<StrictMode><Bridge setter={nextSetter} back={nextBack} show={false} /></StrictMode>);
  expect(double.backs.size).toBe(0); expect(double.sdk.BackButton.visible).toBe(false);
  act(() => double.emitBack()); expect(nextBack).toHaveBeenCalledTimes(1);
  view.unmount(); expect(double.themes.size).toBe(0); expect(double.backs.size).toBe(0);
});

it.each(['absent', 'partial', 'no-off', 'throwing-off', 'throwing-on'] as const)('handles %s SDK and deactivates callbacks when removal is unavailable', variant => {
  const double = sdkDouble();
  if (variant === 'absent') vi.stubGlobal('Telegram', undefined);
  else if (variant === 'partial') vi.stubGlobal('Telegram', { WebApp: { BackButton: {} } });
  else {
    const unavailable = variant === 'no-off' ? undefined : () => { throw new Error('unsupported'); };
    vi.stubGlobal('Telegram', { WebApp: { ...double.sdk,
      onEvent: variant === 'throwing-on' ? () => { throw new Error('unsupported'); } : (_event: string, callback: () => void) => double.themes.add(callback),
      offEvent: unavailable,
      BackButton: { ...double.sdk.BackButton,
        onClick: variant === 'throwing-on' ? () => { throw new Error('unsupported'); } : (callback: () => void) => double.backs.add(callback),
        offClick: unavailable,
      },
    } });
  }
  const setter = vi.fn(), back = vi.fn();
  const themeCleanup = syncTheme(setter), backCleanup = setupBackButton(back, true);
  const calls = setter.mock.calls.length;
  expect(() => { themeCleanup(); backCleanup(); themeCleanup(); backCleanup(); }).not.toThrow();
  document.documentElement.setAttribute('data-theme', 'sentinel');
  double.emitTheme(); double.emitBack();
  expect(setter).toHaveBeenCalledTimes(calls); expect(back).not.toHaveBeenCalled();
  expect(document.documentElement.getAttribute('data-theme')).toBe('sentinel');
  if (variant === 'no-off' || variant === 'throwing-off') {
    // These callbacks physically remain in the SDK; cleanup can only deactivate them.
    expect(double.themes.size).toBe(1); expect(double.backs.size).toBe(1);
  }
});

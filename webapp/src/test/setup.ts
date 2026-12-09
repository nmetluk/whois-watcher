import { afterEach } from 'vitest';
import { cleanup } from '@testing-library/react';
import { setSavedLanguage } from '../locales';

afterEach(() => { cleanup(); setSavedLanguage(null); });

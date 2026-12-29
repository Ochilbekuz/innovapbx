import { describe, expect, it } from 'vitest';
import { hasFeature, isFeatureLocked } from './license';
import { SCREENS } from '@/shell/screens';

describe('hasFeature / isFeatureLocked', () => {
  it('slug ro‘yxatda bo‘lsa true, yo‘q yoki ro‘yxat yo‘q bo‘lsa false', () => {
    expect(hasFeature(['autodialer'], 'autodialer')).toBe(true);
    expect(hasFeature(['autodialer'], 'integratsiya')).toBe(false);
    expect(hasFeature(undefined, 'autodialer')).toBe(false);
  });
  it('qulf faqat litsenziya yuklangach (yuklanayotganda emas)', () => {
    expect(isFeatureLocked(undefined, 'autodialer')).toBe(false);
    expect(isFeatureLocked([], 'autodialer')).toBe(true);
    expect(isFeatureLocked(['autodialer'], 'autodialer')).toBe(false);
  });
  it('ekranlar to‘g‘ri imkoniyatga bog‘langan', () => {
    const f = Object.fromEntries(SCREENS.filter((s) => s.feature).map((s) => [s.id, s.feature]));
    expect(f).toEqual({ campaigns: 'autodialer', integrations: 'integratsiya' });
  });
});

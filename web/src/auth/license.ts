import { useLicense } from '@/api/queries';
import type { Feature } from '@/shell/screens';

/** Sof: `imkoniyat` ro'yxatida `slug` bormi. Ro'yxat yo'q (yuklanmagan) bo'lsa — false. */
export function hasFeature(imkoniyat: string[] | undefined, slug: string): boolean {
  return Boolean(imkoniyat?.includes(slug));
}

/** Imkoniyat QULFLANGANmi: faqat litsenziya yuklangach va slug yo'q bo'lsa true (yuklanayotganda qulf "yonib" ketmasin). */
export function isFeatureLocked(imkoniyat: string[] | undefined, slug: string): boolean {
  return imkoniyat !== undefined && !hasFeature(imkoniyat, slug);
}

export function useFeatureLocked(feature: Feature): boolean {
  return isFeatureLocked(useLicense().data?.imkoniyat, feature);
}

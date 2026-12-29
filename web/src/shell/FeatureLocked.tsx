import { useTranslation } from 'react-i18next';
import { Lock } from 'lucide-react';
import { useFeatureLocked } from '@/auth/license';
import { AppShellPage } from './AppShellPage';
import type { Feature } from './screens';

/** Imkoniyat tarifda yo'q — sahifa kontenti o'rniga ko'rsatiladigan panel. */
export function FeatureLocked({ feature, title }: { feature: Feature; title: string }) {
  const { t } = useTranslation('shell');
  return (
    <AppShellPage title={title}>
      <section data-testid="feature-locked" data-feature={feature} className="mx-auto mt-8 flex max-w-md flex-col items-center gap-3 rounded-lg border border-border p-8 text-center">
        <Lock aria-hidden className="size-8 text-muted" />
        <h2 className="text-lg font-semibold">{t('featureLocked.title')}</h2>
        <p className="text-sm text-muted">{t('featureLocked.body')}</p>
        <a href="/settings/license" className="text-sm font-medium text-accent underline">{t('featureLocked.cta')}</a>
      </section>
    </AppShellPage>
  );
}

/** Sahifani imkoniyat bilan o'raydi: qulflangan bo'lsa panel, aks holda `children`. */
export function FeatureGate({ feature, title, children }: { feature: Feature; title: string; children: React.ReactNode }) {
  return useFeatureLocked(feature) ? <FeatureLocked feature={feature} title={title} /> : <>{children}</>;
}

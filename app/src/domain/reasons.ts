import type { TFunction } from 'i18next';

import type { Reason } from '../api/types';
import type { Label } from '../i18n';
import { categoryLabel, isHomeConcern, languageLabel, reasonTable } from './codes';

export function formatDate(iso: string, language: 'en' | 'ms'): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(language === 'ms' ? 'ms-MY' : 'en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

/** A service with no known address is only shown when it comes to the home. */
export function distanceText(km: number | null, t: TFunction): string {
  if (km === null) return t('results.comesToYou');
  // Distances run between the middles of two postcodes, so 0 means the same postcode, not next door.
  return km === 0 ? t('results.samePostcode') : t('results.distance', { km });
}

/** For a label used mid-sentence. Keeps names such as NGO as they are. */
export const lowerFirst = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);

export const reasonKind = (r: Reason) =>
  isHomeConcern(r.code) ? 'boost' : (reasonTable.get(r.code)?.kind ?? 'info');

/** A service found by a wider search is further than the caregiver asked, so its distance is not a fit. */
export const truthful = (reasons: Reason[]) =>
  reasons.some((r) => r.code === 'RELAXED_DISTANCE')
    ? reasons.filter((r) => r.code !== 'MATCHED_DISTANCE')
    : reasons;

/** The sentences are in en.json and ms.json. The API and the database hold codes only. */
export function reasonText(reason: Reason, t: TFunction, language: 'en' | 'ms'): string {
  const p = (reason.params ?? {}) as Record<string, unknown>;
  const label = (x: Label) => x[language];
  return t(`reason.${isHomeConcern(reason.code) ? 'BOOST_HOME_CONCERN' : reason.code}`, {
    defaultValue: t('reason.UNKNOWN_CODE'),
    context: p.points ? 'points' : reason.code === 'MATCHED_DISTANCE' && Number(p.km) === 0 ? 'near' : undefined,
    category: p.category ? lowerFirst(label(categoryLabel(String(p.category)))) : '',
    languages: ((p.languages as string[] | undefined) ?? []).map((c) => label(languageLabel(c))).join(', '),
    capability: p.capability ? t(`capability.${p.capability}`) : '',
    attribute: p.attribute ? t(`attribute.${p.attribute}`) : '',
    unit: p.unit ? t(`unit.${p.unit}`) : '',
    date: p.date ? formatDate(String(p.date), language) : '',
    km: p.km ?? '',
    points: p.points ?? '',
  });
}

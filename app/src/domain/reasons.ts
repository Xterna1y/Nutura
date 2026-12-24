import type { TFunction } from 'i18next';

import type { Reason } from '../api/types';
import type { Label } from '../i18n';
import { categoryLabel, languageLabel, reasonTable } from './codes';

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

export const reasonKind = (r: Reason) => reasonTable.get(r.code)?.kind ?? 'info';

/** Fills in a template from contracts/codes/reasons.json. */
export function reasonText(reason: Reason, t: TFunction, language: 'en' | 'ms'): string {
  const entry = reasonTable.get(reason.code);
  if (!entry) return reason.code;
  const p = (reason.params ?? {}) as Record<string, unknown>;
  const label = (x: Label) => x[language];
  const values: Record<string, string> = {
    category: p.category ? lowerFirst(label(categoryLabel(String(p.category)))) : '',
    languages: ((p.languages as string[] | undefined) ?? []).map((c) => label(languageLabel(c))).join(', '),
    capability: p.capability ? t(`capability.${p.capability}`) : '',
    attribute: p.attribute ? t(`attribute.${p.attribute}`) : '',
    unit: p.unit ? t(`unit.${p.unit}`) : '',
    date: p.date ? formatDate(String(p.date), language) : '',
    km: String(p.km ?? ''),
    points: String(p.points ?? ''),
  };
  return label(entry.text).replace(/\{\{(\w+)\}\}/g, (_, key: string) => values[key] ?? '');
}

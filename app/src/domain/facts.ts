import type { TFunction } from 'i18next';

import type { ServiceDetail } from '../api/types';
import type { Language } from '../i18n';
import { languageLabel, questions } from './codes';

/** The onboarding question whose options name the values of each eligibility rule. */
const FIELD: Record<string, string> = {
  citizenship: 'citizenship',
  income: 'income_band',
  oku: 'oku_status',
  diagnosis: 'diagnosis_status',
  referral: 'referral_status',
};
const upperFirst = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** What the record says about a service (FR-18). Unknown details are left out here and listed under "To check". */
export function serviceFacts(d: ServiceDetail, t: TFunction, language: Language): [string, string][] {
  const option = (field: string | undefined, code: string) =>
    questions.find((q) => q.field === field)?.options.find((o) => o.code === code)?.label[language] ?? code;
  const ringgit = (n: number) => `RM${n.toLocaleString('en')}`;

  const rules = d.rules
    .filter((r) => r.operator !== 'unknown')
    .map((r) => {
      const values =
        r.operator === 'in'
          ? r.value.map((v) => option(FIELD[r.attribute], v)).join(', ')
          : t(`service.${r.operator}`, { n: r.value[0] });
      return `${upperFirst(t(`attribute.${r.attribute}`))}: ${values}`;
    });
  const amounts = [...new Set([d.cost_min, d.cost_max].filter((n) => n !== null))].map(ringgit);
  const cost =
    d.cost_unit === 'free'
      ? t('service.free')
      : amounts.length && d.cost_unit !== 'unknown'
        ? `${amounts.join(` ${t('service.to')} `)} ${t(`unit.${d.cost_unit}`)}`
        : '';

  const facts: [string, string][] = [
    [t('service.who'), rules.join('\n')],
    [t('service.cost'), cost],
    [t('service.times'), d.schedule.map((s) => option('schedule_slots', s)).join(', ')],
    [t('service.languages'), d.languages.map((l) => languageLabel(l)[language]).join(', ')],
    [t('service.stepFree'), d.step_free === 'unknown' ? '' : t(`service.${d.step_free}`)],
  ];
  return facts.filter(([, value]) => value);
}

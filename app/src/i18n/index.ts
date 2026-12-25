import AsyncStorage from '@react-native-async-storage/async-storage';
import { getLocales } from 'expo-localization';
import i18n from 'i18next';
import { initReactI18next, useTranslation } from 'react-i18next';

import en from './en.json';
import ms from './ms.json';

export type Language = 'en' | 'ms';
/** A label from contracts/codes, which carries both languages. */
export type Label = { en: string; ms: string };

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ms: { translation: ms } },
  lng: getLocales()[0]?.languageCode === 'ms' ? 'ms' : 'en',
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
});

/** The language button wins over the phone's language, also after the app is closed. */
const LANGUAGE_KEY = 'nutura.language';
void AsyncStorage.getItem(LANGUAGE_KEY).then((saved) => {
  if (saved) void i18n.changeLanguage(saved);
  i18n.on('languageChanged', (language) => void AsyncStorage.setItem(LANGUAGE_KEY, language));
});

export default i18n;

/** `t` is for text in en.json and ms.json. `label` is for text in contracts/codes. */
export function useText() {
  const { t, i18n: instance } = useTranslation();
  const language: Language = instance.language === 'ms' ? 'ms' : 'en';
  return { t, language, label: (text: Label) => text[language] };
}

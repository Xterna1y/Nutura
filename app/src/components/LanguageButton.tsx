import i18n, { useText } from '../i18n';
import { Button } from './ui';

/** Labelled with the language it switches to. */
export function LanguageButton() {
  const { t, language } = useText();
  return (
    <Button
      kind="plain"
      label={t('common.language')}
      onPress={() => void i18n.changeLanguage(language === 'en' ? 'ms' : 'en')}
    />
  );
}

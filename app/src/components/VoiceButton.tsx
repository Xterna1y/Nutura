/**
 * Answer one question by voice. The rules are in src/domain/voice.ts and the microphone in
 * src/domain/listen.ts. Shows nothing where the phone has no speech module, as in Expo Go.
 */
import { useFocusEffect } from '@react-navigation/native';
import * as Speech from 'expo-speech';
import { useCallback, useEffect, useReducer, useRef, useState } from 'react';
import { AccessibilityInfo, ActivityIndicator, AppState } from 'react-native';

import { api } from '../api/client';
import type { Question } from '../domain/codes';
import { canListen, listen, type Heard, type Listening } from '../domain/listen';
import { add } from '../domain/onboarding';
import { initialVoice, voiceReducer } from '../domain/voice';
import { useText } from '../i18n';
import { useSession } from '../state/session';
import { colors } from '../theme';
import { ListenButton, speak, SPEECH_LOCALE } from './ListenButton';
import { Body, Button, Card, Notice, Title } from './ui';

type Props = {
  question: Question;
  selected: string[];
  onAnswer: (codes: string[]) => void;
  onCommand: (command: 'REPEAT' | 'BACK') => void;
  /** Tells the screen when the microphone is open, so nothing is read into it. */
  onListening: (open: boolean) => void;
};

export function VoiceButton(props: Props) {
  const { language } = useText();
  // The answer mapper knows English phrases only (docs/DECISIONS.md).
  return canListen && language === 'en' ? <Voice {...props} /> : null;
}

function Voice({ question, selected, onAnswer, onCommand, onListening }: Props) {
  const { t, label, language } = useText();
  const handle = useSession((s) => s.handle);
  const [state, dispatch] = useReducer(voiceReducer, initialVoice);
  const [words, setWords] = useState('');
  const session = useRef<Listening | null>(null);

  const cancel = useCallback(() => {
    session.current?.cancel();
    session.current = null;
    void Speech.stop();
    dispatch({ type: 'tapInstead' });
  }, []);
  // The question stays mounted under the next one, so leaving it is a loss of focus.
  useFocusEffect(useCallback(() => cancel, [cancel]));
  // Tapping an answer ends the voice attempt.
  const chosen = selected.join();
  useEffect(cancel, [cancel, chosen]);
  const listening = state.step === 'listening';
  // The microphone never stays open behind another app.
  useEffect(() => {
    const watch = AppState.addEventListener('change', (now) => {
      if (listening && now === 'background') cancel();
    });
    return () => watch.remove();
  }, [listening, cancel]);
  useEffect(() => {
    onListening(listening);
    return () => onListening(false);
  }, [listening, onListening]);

  // Read back only what will be saved: "weekends, I'm flexible" saves Flexible alone.
  const kept = (codes: string[]) => (question.type === 'multi' ? add([], codes) : codes.slice(0, 1));

  const named = (codes: string[]) =>
    codes.map((c) => label(question.options.find((o) => o.code === c)!.label)).join(', ');

  const readBack = (codes: string[]) =>
    void AccessibilityInfo.isScreenReaderEnabled().then((on) => {
      // A screen reader already reads the read-back, so two voices would overlap.
      if (!on && session.current) {
        speak(`${t('voice.isThisRight')} ${named(kept(codes))}`, language);
      }
    });

  const understand = async (heard: Heard, mine: Listening) => {
    if ('problem' in heard) return dispatch({ type: heard.problem });
    setWords(heard.text);
    try {
      const result = await api.interpret(question.id, heard.text, language);
      if (session.current !== mine) return;
      dispatch({ type: 'heard', result });
      if (result.command) return onCommand(result.command);
      const next = voiceReducer(initialVoice, { type: 'heard', result });
      if (next.step === 'confirm') readBack(next.codes);
    } catch (e) {
      if (session.current !== mine) return;
      handle(e);
      dispatch({ type: 'unavailable' });
    }
  };

  const start = () => {
    cancel();
    const mine = listen(
      SPEECH_LOCALE[language],
      question.options.map((o) => label(o.label)),
      {
        started: () => dispatch({ type: 'start' }),
        stopped: () => dispatch({ type: 'stopped' }),
        heard: (result) => void understand(result, mine),
      },
    );
    session.current = mine;
  };

  const save = (codes: string[]) => {
    cancel();
    onAnswer(codes);
  };
  const wrong = () => {
    cancel();
    dispatch({ type: 'saidNo' });
  };
  // The mapper knows every option by its own label, so any of them is an answer that works.
  const example = <Body muted>{t('voice.example', { answer: named([question.options[0]!.code]) })}</Body>;
  const tapInstead = <Button kind="plain" label={t('voice.tapInstead')} onPress={cancel} />;

  switch (state.step) {
    case 'idle':
    case 'retry':
      return (
        <>
          {state.step === 'retry' ? <Notice>{t('voice.retry')}</Notice> : null}
          <Button kind={selected.length ? 'secondary' : 'primary'} label={t('voice.speak')} onPress={start} />
          {example}
        </>
      );
    case 'listening':
      return (
        <Card>
          <Notice>{t('voice.listening')}</Notice>
          {example}
          <Button label={t('voice.finished')} onPress={() => session.current?.finish()} />
          {tapInstead}
          <Body muted>{t('voice.note')}</Body>
        </Card>
      );
    case 'recognising':
      return (
        <Card>
          <ActivityIndicator color={colors.primary} />
          <Notice>{t('voice.recognising')}</Notice>
          {tapInstead}
        </Card>
      );
    case 'confirm':
      return (
        <Card>
          <Title>{t('voice.isThisRight')}</Title>
          <Body muted>{t('voice.heard', { words })}</Body>
          <Notice>{t('voice.willSave', { answer: named(kept(state.codes)) })}</Notice>
          <ListenButton text={`${t('voice.isThisRight')} ${named(kept(state.codes))}`} />
          <Button label={t('voice.yes')} onPress={() => save(kept(state.codes))} />
          <Button kind="secondary" label={t('voice.no')} onPress={wrong} />
          {tapInstead}
        </Card>
      );
    case 'choose':
      return (
        <Card>
          <Title>{t('voice.didYouMean')}</Title>
          <Body muted>{t('voice.heard', { words })}</Body>
          {state.codes.map((code) => (
            <Button key={code} kind="secondary" label={named([code])} onPress={() => save([code])} />
          ))}
          <Button kind="plain" label={t('voice.none')} onPress={wrong} />
          {tapInstead}
        </Card>
      );
    case 'tapOnly':
      return <Notice>{t(state.notice ? `voice.${state.notice}` : 'voice.tap')}</Notice>;
  }
}

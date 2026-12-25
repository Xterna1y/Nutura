/** Module B demo slice: consent, room, photos or manual report, result, confirm. Owner: Reo. */
import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { Image, StyleSheet, View } from 'react-native';

import { api } from '../api/client';
import type { Assessment } from '../api/types';
import { OptionList } from '../components/OptionList';
import { Body, Button, Card, Heading, Notice, Screen, Title } from '../components/ui';
import { concernLabel, concerns, rooms } from '../domain/codes';
import { issuesFromError, issuesFromResult, type PhotoIssue } from '../domain/photos';
import { useText } from '../i18n';
import { toUploadFile } from '../lib/photos';
import type { TabProps } from '../navigation';
import { useSession } from '../state/session';
import { colors, RADIUS, space } from '../theme';

const MAX_PHOTOS = 3;

export function SafetyCheckScreen({ navigation }: TabProps<'Safety'>) {
  const { t, label } = useText();
  const handle = useSession((s) => s.handle);
  // Asked on every visit until the app can read the saved consent back from the API.
  const [agreed, setAgreed] = useState(false);
  const [room, setRoom] = useState('');
  const [photos, setPhotos] = useState<ImagePicker.ImagePickerAsset[]>([]);
  const [manual, setManual] = useState<string[]>([]);
  const [result, setResult] = useState<Assessment | null>(null);
  const [issues, setIssues] = useState<PhotoIssue[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const attempt = async (work: () => Promise<void>) => {
    setBusy(true);
    setError('');
    try {
      await work();
    } catch (e) {
      const photoProblems = issuesFromError(e);
      if (photoProblems) {
        setIssues(photoProblems);
        setError(t('safety.fixPhotos'));
        return;
      }
      setError(t(`errors.${handle(e)}`, { defaultValue: t('errors.UNKNOWN') }));
    } finally {
      setBusy(false);
    }
  };

  const pick = () =>
    attempt(async () => {
      const picked = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ['images'],
        allowsMultipleSelection: true,
        selectionLimit: MAX_PHOTOS,
        quality: 0.7,
        exif: false,
      });
      // The API checks each photo for blur, brightness and size, and says which ones it left out.
      if (!picked.canceled) {
        setPhotos(picked.assets.slice(0, MAX_PHOTOS));
        setIssues([]);
      }
    });

  const check = () =>
    attempt(async () => {
      const form = new FormData();
      form.append('room_type', room);
      manual.forEach((code) => form.append('manual_concerns', code));
      photos.forEach((photo) => form.append('photos', toUploadFile(photo)));
      const checked = await api.assess(form);
      setIssues(issuesFromResult(checked));
      setResult(checked);
    });

  const act = (id: string, action: 'confirm' | 'dismiss') =>
    attempt(async () => {
      const updated = await api.updateConcern(id, action);
      setResult((r) => r && { ...r, concerns: r.concerns.map((c) => (c.id === id ? updated : c)) });
    });

  const restart = () => {
    setRoom('');
    setPhotos([]);
    setManual([]);
    setResult(null);
    setIssues([]);
  };

  const remove = (index: number) => {
    setPhotos((p) => p.filter((_, i) => i !== index));
    // Problems are numbered by photo, so they no longer match once one is removed.
    setIssues([]);
  };

  /** One line for each photo that was left out or has a note, such as "Photo 1: Too dark." */
  const issueText = (issue: PhotoIssue) =>
    [
      issue.problem ? t(`safety.problem_${issue.problem}`, { defaultValue: issue.problem }) : null,
      ...issue.notes.map((n) => t(`safety.note_${n}`, { defaultValue: n })),
    ]
      .filter(Boolean)
      .join(' ');

  const problem = error ? <Notice error>{error}</Notice> : null;

  if (!agreed) {
    const agree = () =>
      attempt(async () => {
        await api.setConsent('home_photo', true);
        setAgreed(true);
      });
    return (
      <Screen top footer={<Button label={t('safety.agree')} busy={busy} onPress={agree} />}>
        <Heading>{t('safety.title')}</Heading>
        <Body>{t('safety.consent')}</Body>
        {problem}
      </Screen>
    );
  }

  if (result) {
    const isSample = photos.length > 0 && result.model_version === 'stub';
    return (
      <Screen
        top
        footer={
          <>
            <Button label={t('safety.see')} onPress={() => navigation.navigate('ForYou')} />
            <Button kind="plain" label={t('safety.another')} onPress={restart} />
          </>
        }
      >
        <Heading>{t('safety.title')}</Heading>
        <Notice>{t('safety.disclaimer')}</Notice>
        {isSample ? <Notice>{t('safety.sample')}</Notice> : null}
        {result.status === 'partial' ? <Notice>{t('safety.leftOut')}</Notice> : null}
        {issues.map((issue) => (
          <Body key={issue.index}>
            {t('safety.photo', { n: issue.index + 1 })}: {issueText(issue)}
          </Body>
        ))}
        {problem}
        {result.concerns.length === 0 ? <Body>{t('safety.none')}</Body> : null}
        {result.concerns.map((c) => (
          <Card key={c.id}>
            <Title>{label(concernLabel(c.concern_code))}</Title>
            <Body muted>{t(`safety.${c.status}`)}</Body>
            <Body>{label(concerns.find((x) => x.code === c.concern_code)!.advice)}</Body>
            {c.status === 'potential' ? (
              <>
                <Button
                  kind="secondary"
                  label={t('safety.confirm')}
                  busy={busy}
                  onPress={() => act(c.id, 'confirm')}
                />
                <Button
                  kind="plain"
                  label={t('safety.dismiss')}
                  disabled={busy}
                  onPress={() => act(c.id, 'dismiss')}
                />
              </>
            ) : null}
          </Card>
        ))}
      </Screen>
    );
  }

  return (
    <Screen
      top
      footer={
        <Button
          label={t('safety.run')}
          busy={busy}
          disabled={!room || (!photos.length && !manual.length)}
          onPress={check}
        />
      }
    >
      <Heading>{t('safety.room')}</Heading>
      <OptionList options={rooms} selected={[room]} onPress={setRoom} />
      {room ? (
        <>
          <Title>{t('safety.photos')}</Title>
          <Body muted>{t('safety.tips')}</Body>
          <Button kind="secondary" label={t('safety.choose')} onPress={pick} />
          {photos.map((photo, i) => {
            const issue = issues.find((x) => x.index === i);
            return (
              <View key={photo.uri} style={styles.photo}>
                <Image
                  source={{ uri: photo.uri }}
                  style={styles.thumb}
                  accessibilityLabel={t('safety.photo', { n: i + 1 })}
                />
                <View style={styles.photoText}>
                  <Body>{t('safety.photo', { n: i + 1 })}</Body>
                  {issue ? <Body muted>{issueText(issue)}</Body> : null}
                  <Button kind="plain" label={t('safety.remove', { n: i + 1 })} onPress={() => remove(i)} />
                </View>
              </View>
            );
          })}
          <Title>{t('safety.manual')}</Title>
          <OptionList
            multi
            options={concerns}
            selected={manual}
            onPress={(code) =>
              setManual((m) => (m.includes(code) ? m.filter((c) => c !== code) : [...m, code]))
            }
          />
        </>
      ) : null}
      {problem}
    </Screen>
  );
}

const styles = StyleSheet.create({
  photo: { flexDirection: 'row', gap: space.m, alignItems: 'center' },
  thumb: { width: 96, height: 96, borderRadius: RADIUS, backgroundColor: colors.border },
  photoText: { flex: 1, alignItems: 'flex-start' },
});

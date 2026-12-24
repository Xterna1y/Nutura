import { useState } from 'react';
import { Image, type ImageSourcePropType, Pressable, StyleSheet, Text, View } from 'react-native';

import type { ServicePhoto } from '../api/types';
import { useText } from '../i18n';
import { colors, font, RADIUS, space, TOUCH } from '../theme';

const drawings: Record<string, ImageSourcePropType> = {
  MEMORY_CLINIC: require('../../assets/care/MEMORY_CLINIC.png'),
  HOME_CARE: require('../../assets/care/HOME_CARE.png'),
  DAY_CARE: require('../../assets/care/DAY_CARE.png'),
  RESPITE: require('../../assets/care/RESPITE.png'),
  NURSING_HOME: require('../../assets/care/NURSING_HOME.png'),
  REHAB: require('../../assets/care/REHAB.png'),
  NGO_SUPPORT: require('../../assets/care/NGO_SUPPORT.png'),
  PATIENT_TRANSPORT: require('../../assets/care/PATIENT_TRANSPORT.png'),
  EQUIPMENT_HOME_MOD: require('../../assets/care/EQUIPMENT_HOME_MOD.png'),
};

const site = (url: string) => url.replace(/^https?:\/\/(www\.)?/, '').split('/')[0];

type Props = { photos: ServicePhoto[]; category: string; name: string; onOpen: (url: string) => void };

/** Photos load from the provider's own website. A drawing takes over when there are none, or none load. */
export function ServicePhotos({ photos, category, name, onOpen }: Props) {
  const { t } = useText();
  const [failed, setFailed] = useState<string[]>([]);
  const [index, setIndex] = useState(0);
  const shown = photos.filter((p) => !failed.includes(p.url));
  const at = index % (shown.length || 1);
  const photo = shown[at];

  if (!photo) {
    if (!drawings[category]) return null;
    return (
      <View style={styles.box}>
        <View style={styles.drawing}>
          <Image accessible={false} source={drawings[category]} style={styles.fill} />
        </View>
        <Text style={[styles.text, styles.note]}>{t('photos.none')}</Text>
      </View>
    );
  }

  const shows = t(`photos.shows.${photo.shows}`);
  const step = (by: number) => setIndex((at + by + shown.length) % shown.length);
  return (
    <View style={styles.box}>
      <Image
        key={photo.url}
        accessibilityLabel={t('photos.of', { name, shows })}
        source={{ uri: photo.url }}
        style={styles.photo}
        onError={() => {
          setFailed((f) => [...f, photo.url]);
          setIndex(at);
        }}
      />
      <View style={styles.row}>
        {shown.length > 1 ? <Arrow label={t('photos.previous')} sign="‹" onPress={() => step(-1)} /> : null}
        <Text accessibilityLiveRegion="polite" style={[styles.text, styles.caption]}>
          {shown.length > 1 ? t('photos.count', { shows, at: at + 1, of: shown.length }) : shows}
        </Text>
        {shown.length > 1 ? <Arrow label={t('photos.next')} sign="›" onPress={() => step(1)} /> : null}
      </View>
      <Pressable accessibilityRole="link" onPress={() => onOpen(photo.page_url)} style={styles.credit}>
        <Text style={[styles.text, styles.link]}>{t('photos.credit', { site: site(photo.page_url) })}</Text>
      </Pressable>
    </View>
  );
}

function Arrow({ label, sign, onPress }: { label: string; sign: string; onPress: () => void }) {
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={onPress} style={styles.arrow}>
      <Text style={styles.sign}>{sign}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  box: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderRadius: RADIUS,
    borderWidth: 1,
    overflow: 'hidden',
  },
  photo: { backgroundColor: colors.selected, height: 240, width: '100%' },
  drawing: { aspectRatio: 2, width: '100%' },
  fill: { height: '100%', width: '100%' },
  row: { alignItems: 'center', flexDirection: 'row', minHeight: TOUCH, paddingHorizontal: space.s },
  arrow: { alignItems: 'center', height: TOUCH, justifyContent: 'center', width: TOUCH },
  sign: { color: colors.primary, fontSize: 36, lineHeight: 40 },
  caption: { color: colors.text, flex: 1, textAlign: 'center' },
  credit: { alignItems: 'center', justifyContent: 'center', minHeight: TOUCH, paddingHorizontal: space.m },
  note: { padding: space.m, textAlign: 'center' },
  text: { color: colors.muted, fontSize: font.small },
  link: { textDecorationLine: 'underline' },
});

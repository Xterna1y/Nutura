import { useEffect, useState } from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';

import { api } from '../api/client';
import type { ServicePhoto } from '../api/types';
import { useText } from '../i18n';
import { colors, RADIUS, space, TOUCH } from '../theme';

type Props = { serviceId: string; name: string; onOpen: (url: string) => void };

/** Shows nothing when there is no photo. Google requires the credits and "Google Maps" beside the photo. */
export function PlacePhoto({ serviceId, name, onOpen }: Props) {
  const { t } = useText();
  const [photo, setPhoto] = useState<ServicePhoto | null>(null);

  useEffect(() => {
    let current = true;
    api
      .photo(serviceId)
      .then((found) => current && setPhoto(found))
      .catch(() => undefined);
    return () => {
      current = false;
    };
  }, [serviceId]);

  if (!photo) return null;
  return (
    <View style={styles.box}>
      <Image
        accessibilityLabel={t('service.photo', { name })}
        source={{ uri: photo.url }}
        style={styles.image}
        onError={() => setPhoto(null)}
      />
      <View style={styles.credits}>
        {photo.credits.map((c) => (
          <Pressable
            key={c.url || c.name}
            accessibilityRole="link"
            disabled={!c.url}
            onPress={() => onOpen(c.url)}
            style={styles.credit}
          >
            <Text style={[styles.text, c.url ? styles.link : null]}>{t('service.photoBy', { name: c.name })}</Text>
          </Pressable>
        ))}
        {/* Google's wording and grey. Never translated. */}
        <Text numberOfLines={1} style={styles.text}>
          Google Maps
        </Text>
      </View>
    </View>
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
  image: { height: 200, width: '100%' },
  credits: {
    alignItems: 'center',
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: space.s,
    justifyContent: 'space-between',
    minHeight: TOUCH,
    paddingHorizontal: space.m,
  },
  credit: { flexShrink: 1, justifyContent: 'center', minHeight: TOUCH },
  text: { color: '#5E5E5E', fontSize: 16 },
  link: { textDecorationLine: 'underline' },
});

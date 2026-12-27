import { createBottomTabNavigator, type BottomTabScreenProps } from '@react-navigation/bottom-tabs';
import {
  DefaultTheme,
  NavigationContainer,
  type CompositeScreenProps,
  type NavigatorScreenParams,
} from '@react-navigation/native';
import { createNativeStackNavigator, type NativeStackScreenProps } from '@react-navigation/native-stack';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { PlaceToCall, ResultItem } from './api/types';
import { Button, LanguageSwitch } from './components/ui';
import { useText } from './i18n';
import { BeforeQuestionsScreen } from './screens/BeforeQuestions';
import { ConsentScreen } from './screens/Consent';
import { ForYouScreen } from './screens/ForYou';
import { HomeScreen } from './screens/Home';
import { DiscoverScreen, SavedScreen } from './screens/Placeholder';
import { QuestionScreen } from './screens/Question';
import { ReviewScreen } from './screens/Review';
import { SafetyCheckScreen } from './screens/SafetyCheck';
import { ServiceDetailScreen } from './screens/ServiceDetail';
import { SignInScreen } from './screens/SignIn';
import { SuggestionsScreen } from './screens/Suggestions';
import { useSession } from './state/session';
import { colors, space } from './theme';

type TabParams = {
  Home: undefined;
  ForYou: undefined;
  Discover: undefined;
  Saved: undefined;
  Safety: undefined;
};
type StackParams = {
  SignIn: undefined;
  Consent: undefined;
  Tabs: NavigatorScreenParams<TabParams> | undefined;
  BeforeQuestions: undefined;
  Question: { id: string; fromReview?: boolean };
  Suggestions: undefined;
  Review: undefined;
  ServiceDetail: { item: ResultItem | PlaceToCall };
};
export type ScreenProps<T extends keyof StackParams> = NativeStackScreenProps<StackParams, T>;
export type TabProps<T extends keyof TabParams> = CompositeScreenProps<
  BottomTabScreenProps<TabParams, T>,
  NativeStackScreenProps<StackParams>
>;

const Stack = createNativeStackNavigator<StackParams>();
const Tab = createBottomTabNavigator<TabParams>();
const theme = { ...DefaultTheme, colors: { ...DefaultTheme.colors, primary: colors.primary } };
const ICONS: Record<keyof TabParams, string> = {
  Home: '⌂',
  ForYou: '★',
  Discover: '⌕',
  Saved: '♥',
  // A list and not a tick, which could suggest a certified home.
  Safety: '☰',
};

function Tabs() {
  const { t } = useText();
  const { bottom } = useSafeAreaInsets();
  return (
    <Tab.Navigator
      screenOptions={({ route, navigation }) => ({
        title: t(`tabs.${route.name}`),
        headerShown: false,
        tabBarStyle: { height: 64 + bottom },
        // The line and the bold label mean colour is never the only sign of the chosen tab.
        tabBarItemStyle: {
          borderTopWidth: 4,
          borderTopColor: navigation.isFocused() ? colors.primary : 'transparent',
          // The longest Malay label is given more room. English labels are short, so those tabs are equal.
          flex: Math.max(t(`tabs.${route.name}`).length, 9),
        },
        // The label and icon are drawn as text, so without this a screen reader also reads the icon.
        tabBarAccessibilityLabel: t(`tabs.${route.name}`),
        // The bar has a fixed height, so the icon and label do not grow. On a narrow phone the longest Malay
        // label also needs the tab's 5 px padding, and shrinks if the phone's own letters are wider.
        tabBarLabel: ({ color, focused }) => (
          <Text
            allowFontScaling={false}
            numberOfLines={1}
            adjustsFontSizeToFit
            style={[styles.tabLabel, { color }, focused && { fontWeight: '700' }]}
          >
            {t(`tabs.${route.name}`)}
          </Text>
        ),
        tabBarInactiveTintColor: colors.muted,
        tabBarIcon: ({ color }) => <Text allowFontScaling={false} style={{ color, fontSize: 20 }}>{ICONS[route.name]}</Text>,
      })}
    >
      <Tab.Screen name="Home" component={HomeScreen} />
      <Tab.Screen name="ForYou" component={ForYouScreen} />
      <Tab.Screen name="Discover" component={DiscoverScreen} />
      <Tab.Screen name="Saved" component={SavedScreen} />
      <Tab.Screen name="Safety" component={SafetyCheckScreen} />
    </Tab.Navigator>
  );
}

/** The answers are saved as they are given, so "Stop for now" only has to leave (FR-05). */
function HeaderEnd({ onStop }: { onStop?: () => void }) {
  const { t } = useText();
  return (
    <View style={styles.headerEnd}>
      {onStop ? <Button kind="plain" inHeader label={t('question.stop')} onPress={onStop} /> : null}
      <LanguageSwitch />
    </View>
  );
}

export function Navigation() {
  const status = useSession((s) => s.status);
  const { t } = useText();
  if (status === 'loading') return null;
  return (
    <NavigationContainer theme={theme}>
      <Stack.Navigator
        screenOptions={{
          title: '',
          headerBackTitle: t('common.back'),
          headerShadowVisible: false,
          headerRight: () => <HeaderEnd />, // FR-04: switch at any time
        }}
      >
        {status === 'signedOut' ? (
          <Stack.Screen name="SignIn" component={SignInScreen} options={{ headerShown: false }} />
        ) : status === 'needsConsent' ? (
          <Stack.Screen name="Consent" component={ConsentScreen} options={{ headerShown: false }} />
        ) : (
          <>
            <Stack.Screen name="Tabs" component={Tabs} options={{ headerShown: false }} />
            <Stack.Screen name="BeforeQuestions" component={BeforeQuestionsScreen} />
            <Stack.Screen
              name="Question"
              component={QuestionScreen}
              options={({ navigation }) => ({
                headerRight: () => <HeaderEnd onStop={() => navigation.popTo('Tabs', { screen: 'Home' })} />,
              })}
            />
            <Stack.Screen name="Suggestions" component={SuggestionsScreen} />
            <Stack.Screen name="Review" component={ReviewScreen} />
            <Stack.Screen name="ServiceDetail" component={ServiceDetailScreen} />
          </>
        )}
      </Stack.Navigator>
    </NavigationContainer>
  );
}

const styles = StyleSheet.create({
  // Phones keep the end of the header off the edge by themselves. Browsers do not.
  headerEnd: { flexDirection: 'row', alignItems: 'center', marginRight: Platform.OS === 'web' ? space.m : 0 },
  tabLabel: {
    fontSize: 13,
    alignSelf: 'stretch',
    textAlign: 'center',
    marginHorizontal: -5,
    maxWidth: '120%', // A browser caps it at 100%, which leaves out the margins.
  },
});

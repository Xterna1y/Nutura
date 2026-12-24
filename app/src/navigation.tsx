import { createBottomTabNavigator, type BottomTabScreenProps } from '@react-navigation/bottom-tabs';
import {
  DefaultTheme,
  NavigationContainer,
  type CompositeScreenProps,
  type NavigatorScreenParams,
} from '@react-navigation/native';
import { createNativeStackNavigator, type NativeStackScreenProps } from '@react-navigation/native-stack';
import { Text } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { PlaceToCall, ResultItem } from './api/types';
import { useText } from './i18n';
import { BeforeQuestionsScreen } from './screens/BeforeQuestions';
import { ConsentScreen } from './screens/Consent';
import { ForYouScreen } from './screens/ForYou';
import { HomeScreen } from './screens/Home';
import { PlaceholderScreen } from './screens/Placeholder';
import { QuestionScreen } from './screens/Question';
import { ReviewScreen } from './screens/Review';
import { SafetyCheckScreen } from './screens/SafetyCheck';
import { ServiceDetailScreen } from './screens/ServiceDetail';
import { SignInScreen } from './screens/SignIn';
import { SuggestionsScreen } from './screens/Suggestions';
import { useSession } from './state/session';
import { colors } from './theme';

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
  Safety: '✓',
};

function Tabs() {
  const { t } = useText();
  const { bottom } = useSafeAreaInsets();
  return (
    <Tab.Navigator
      screenOptions={({ route }) => ({
        title: t(`tabs.${route.name}`),
        headerShown: false,
        tabBarStyle: { height: 64 + bottom },
        tabBarLabelStyle: { fontSize: 13 },
        tabBarInactiveTintColor: colors.muted,
        tabBarIcon: ({ color }) => <Text style={{ color, fontSize: 20 }}>{ICONS[route.name]}</Text>,
      })}
    >
      <Tab.Screen name="Home" component={HomeScreen} />
      <Tab.Screen name="ForYou" component={ForYouScreen} />
      <Tab.Screen name="Discover" component={PlaceholderScreen} />
      <Tab.Screen name="Saved" component={PlaceholderScreen} />
      <Tab.Screen name="Safety" component={SafetyCheckScreen} />
    </Tab.Navigator>
  );
}

export function Navigation() {
  const status = useSession((s) => s.status);
  const { t } = useText();
  if (status === 'loading') return null;
  return (
    <NavigationContainer theme={theme}>
      <Stack.Navigator screenOptions={{ title: '', headerBackTitle: t('common.back'), headerShadowVisible: false }}>
        {status === 'signedOut' ? (
          <Stack.Screen name="SignIn" component={SignInScreen} options={{ headerShown: false }} />
        ) : status === 'needsConsent' ? (
          <Stack.Screen name="Consent" component={ConsentScreen} options={{ headerShown: false }} />
        ) : (
          <>
            <Stack.Screen name="Tabs" component={Tabs} options={{ headerShown: false }} />
            <Stack.Screen name="BeforeQuestions" component={BeforeQuestionsScreen} />
            <Stack.Screen name="Question" component={QuestionScreen} />
            <Stack.Screen name="Suggestions" component={SuggestionsScreen} />
            <Stack.Screen name="Review" component={ReviewScreen} />
            <Stack.Screen name="ServiceDetail" component={ServiceDetailScreen} />
          </>
        )}
      </Stack.Navigator>
    </NavigationContainer>
  );
}

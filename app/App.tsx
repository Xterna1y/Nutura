import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { KeyboardAvoidingView } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import './src/i18n';
import { Navigation } from './src/navigation';
import { useSession } from './src/state/session';

export default function App() {
  const restore = useSession((s) => s.restore);
  useEffect(() => {
    void restore();
  }, [restore]);
  return (
    // Outside the provider, so the bottom inset drops to 0 while the keyboard covers the navigation bar.
    <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
      <SafeAreaProvider>
        <Navigation />
        <StatusBar style="dark" />
      </SafeAreaProvider>
    </KeyboardAvoidingView>
  );
}

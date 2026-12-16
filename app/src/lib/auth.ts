/** Sign-in. "dev" mode needs no Supabase project and only works with AUTH_MODE=dev in the API. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { createClient, type SupabaseClient } from '@supabase/supabase-js';

const DEV_KEY = 'nutura.dev-email';
export const isDevAuth = process.env.EXPO_PUBLIC_AUTH_MODE !== 'supabase';

let client: SupabaseClient | undefined;
function supabase(): SupabaseClient {
  client ??= createClient(
    process.env.EXPO_PUBLIC_SUPABASE_URL ?? '',
    process.env.EXPO_PUBLIC_SUPABASE_KEY ?? '',
    { auth: { storage: AsyncStorage, persistSession: true, autoRefreshToken: true, detectSessionInUrl: false } },
  );
  return client;
}

export async function sendCode(email: string): Promise<void> {
  if (isDevAuth) return;
  const { error } = await supabase().auth.signInWithOtp({ email });
  if (error) throw error;
}

export async function verifyCode(email: string, code: string): Promise<void> {
  if (isDevAuth) {
    if (!/^\d{6}$/.test(code)) throw new Error('INVALID_CODE');
    await AsyncStorage.setItem(DEV_KEY, email.trim().toLowerCase());
    return;
  }
  const { error } = await supabase().auth.verifyOtp({ email, token: code, type: 'email' });
  if (error) throw error;
}

export async function getToken(): Promise<string | null> {
  if (isDevAuth) {
    const email = await AsyncStorage.getItem(DEV_KEY);
    return email ? `dev:${email}` : null;
  }
  const { data } = await supabase().auth.getSession();
  return data.session?.access_token ?? null;
}

export async function signOut(): Promise<void> {
  if (isDevAuth) await AsyncStorage.removeItem(DEV_KEY);
  else await supabase().auth.signOut();
}

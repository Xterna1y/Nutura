/** The only file that talks to the API. Types come from contracts/openapi.yaml (npm run api:types). */
import Constants from 'expo-constants';

import { getToken } from '../lib/auth';
import type {
  Assessment,
  Concern,
  FieldError,
  Interpretation,
  MatchingProfile,
  Run,
  ServiceDetail,
} from './types';

/** The phone sets no limit of its own, so a blocked connection would leave the button spinning. */
const TIMEOUT_MS = 15_000;
const UPLOAD_TIMEOUT_MS = 60_000;

function baseUrl(): string {
  if (process.env.EXPO_PUBLIC_API_URL) return process.env.EXPO_PUBLIC_API_URL;
  // While developing, the API normally runs on the same computer as Expo.
  const host = Constants.expoConfig?.hostUri?.split(':')[0] ?? 'localhost';
  return `http://${host}:8000`;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly fields: FieldError[] = [],
  ) {
    super(message);
  }
}

async function request<T>(method: string, path: string, body?: object): Promise<T> {
  const headers: Record<string, string> = {};
  const token = await getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const isForm = body instanceof FormData;
  if (body && !isForm) headers['Content-Type'] = 'application/json';

  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), isForm ? UPLOAD_TIMEOUT_MS : TIMEOUT_MS);
  let response: Response;
  let data;
  try {
    response = await fetch(`${baseUrl()}/v1${path}`, {
      method,
      headers,
      body: isForm ? body : body && JSON.stringify(body),
      signal: abort.signal,
    });
    data = await response.json().catch((e) => {
      if (abort.signal.aborted) throw e;
      return null;
    });
  } catch {
    throw new ApiError(0, 'OFFLINE', `Cannot reach ${baseUrl()}`);
  } finally {
    clearTimeout(timer);
  }
  if (!response.ok) {
    const error = data?.error;
    throw new ApiError(response.status, error?.code ?? 'UNKNOWN', error?.message ?? '', error?.fields);
  }
  return data as T;
}

export const api = {
  setConsent: (purpose: 'general' | 'home_photo', granted: boolean) =>
    request('POST', '/consents', { purpose, granted, notice_version: '2' }),
  saveProfile: (profile: MatchingProfile) =>
    request<{ profile_version_id: string }>('POST', '/profile/versions', profile),
  interpret: (question_id: string, transcript: string, language: 'en' | 'ms') =>
    request<Interpretation>('POST', '/voice/interpret', { question_id, transcript, language }),
  recommend: (profile_version_id: string, approved_categories: string[], relaxed_distance_km?: number) =>
    request<Run>('POST', '/recommendations', { profile_version_id, approved_categories, relaxed_distance_km }),
  currentRun: () => request<Run>('GET', '/recommendations/current'),
  service: (id: string) => request<ServiceDetail>('GET', `/services/${id}`),
  assess: (form: FormData) => request<Assessment>('POST', '/assessments', form),
  updateConcern: (id: string, action: 'confirm' | 'dismiss') =>
    request<Concern>('PATCH', `/concerns/${id}`, { action }),
};

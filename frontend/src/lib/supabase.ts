import {
  createClient,
  type Session,
  type SupabaseClient,
} from '@supabase/supabase-js';

const url = import.meta.env.VITE_SUPABASE_URL?.trim();
const key = import.meta.env.VITE_SUPABASE_ANON_KEY?.trim();

export let supabaseConfigError = !url || !key
  ? 'Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in frontend/.env.'
  : '';

export let supabase: SupabaseClient | null = null;

if (url && key) {
  try {
    supabase = createClient(url, key);
  } catch {
    supabase = null;
    supabaseConfigError = 'Supabase could not be initialized. Check VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.';
  }
}

export class AuthSessionError extends Error {
  constructor(message = 'Your session has expired. Please sign in again.') {
    super(message);
    this.name = 'AuthSessionError';
  }
}

export async function getValidSession(forceRefresh = false): Promise<Session | null> {
  if (!supabase) return null;

  const { data, error } = await supabase.auth.getSession();
  if (error) {
    await supabase.auth.signOut().catch(() => undefined);
    throw new AuthSessionError();
  }

  let session = data.session;
  const expiresSoon = session?.expires_at
    ? session.expires_at <= Math.floor(Date.now() / 1000) + 30
    : false;

  if (session && (forceRefresh || expiresSoon)) {
    const refreshed = await supabase.auth.refreshSession();
    if (refreshed.error || !refreshed.data.session) {
      await supabase.auth.signOut().catch(() => undefined);
      throw new AuthSessionError();
    }
    session = refreshed.data.session;
  }

  return session;
}

export async function getAccessToken(forceRefresh = false): Promise<string> {
  const session = await getValidSession(forceRefresh);
  if (!session) throw new AuthSessionError();
  return session.access_token;
}

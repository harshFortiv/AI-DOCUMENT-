import {
  AuthSessionError,
  getAccessToken,
  supabase,
} from './supabase';
const API = (
  import.meta.env.VITE_API_BASE_URL
  || 'http://localhost:8000'
).replace(/\/$/, '');
const NETWORK_TIMEOUT_MS = 60000;

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status?: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

async function request(path: string, options: RequestInit, token: string) {
  const headers = new Headers(options.headers || {});
  headers.set('Authorization', `Bearer ${token}`);
  if (
    typeof options.body === 'string'
    && !headers.has('Content-Type')
  ) {
    headers.set('Content-Type', 'application/json');
  }
  let response: Response;
  try {
    response = await fetch(`${API}/api${path}`, {
      ...options,
      headers,
      signal: AbortSignal.timeout(NETWORK_TIMEOUT_MS),
    });
  } catch (error) {
    if (
      error instanceof DOMException
      && error.name === 'TimeoutError'
    ) {
      throw new ApiError(
        'The PropertyDoc AI backend request timed out.',
      );
    }

    let healthResponse: Response | undefined;
    try {
      healthResponse = await fetch(`${API}/health`, {
        signal: AbortSignal.timeout(NETWORK_TIMEOUT_MS),
      });
    } catch {
      try {
        await fetch(`${API}/health`, {
          mode: 'no-cors',
          signal: AbortSignal.timeout(NETWORK_TIMEOUT_MS),
        });
        throw new ApiError(
          'The backend is reachable, but CORS is blocking the frontend origin.',
        );
      } catch (probeError) {
        if (probeError instanceof ApiError) throw probeError;
        throw new ApiError(
          'Unable to reach the PropertyDoc AI backend. '
          + 'Confirm that the FastAPI server is running on port 8000.',
        );
      }
    }

    if (healthResponse.ok) {
      throw new ApiError(
        'The backend is reachable, but CORS blocked this protected API request.',
      );
    }

    throw new ApiError(
      `The backend health endpoint returned HTTP ${healthResponse.status}.`,
      healthResponse.status,
    );
  }
  return response;
}

async function authenticatedRequest(path: string, options: RequestInit) {
  if (!supabase) {
    throw new Error('Supabase is unavailable. Check the frontend Supabase configuration.');
  }

  let token: string;
  try {
    token = await getAccessToken();
  } catch (error) {
    if (error instanceof AuthSessionError) throw error;
    throw new Error('Unable to retrieve the authenticated session.');
  }

  let response = await request(path, options, token);
  if (response.status === 401) {
    try {
      token = await getAccessToken(true);
      response = await request(path, options, token);
    } catch (error) {
      if (error instanceof AuthSessionError) throw error;
      throw new Error('Unable to refresh the authenticated session.');
    }
  }

  return response;
}

async function apiError(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => ({}));
  const detail = typeof body.detail === 'string' ? body.detail : '';
  if (detail.includes('Contractual deviation schema is not installed')) {
    return new ApiError(
      'Contractual deviation schema is missing. '
      + 'Apply supabase/migrations/006_contractual_deviations.sql '
      + 'to the Supabase database, then reload the schema cache.',
      response.status,
    );
  }
  if (response.status === 401) {
    return new ApiError(detail || 'Authentication required.', response.status);
  }
  if (response.status === 404) {
    return new ApiError(detail || 'API endpoint not found.', response.status);
  }
  if (response.status >= 500) {
    return new ApiError(detail || 'The backend encountered an internal error.', response.status);
  }
  return new ApiError(detail || 'Request failed.', response.status);
}

export async function api(path: string, options: RequestInit = {}) {
  const response = await authenticatedRequest(path, options);
  if (!response.ok) throw await apiError(response);
  return response.json();
}

export async function apiBlob(path: string, options: RequestInit = {}) {
  const response = await authenticatedRequest(path, options);
  if (!response.ok) throw await apiError(response);

  const disposition = response.headers.get('Content-Disposition') || '';
  const utf8Filename = disposition.match(/filename\*=UTF-8''([^;]+)/i)?.[1];
  const plainFilename = disposition.match(/filename="?([^";]+)"?/i)?.[1];
  const filename = utf8Filename
    ? decodeURIComponent(utf8Filename)
    : plainFilename || 'document';

  return {
    blob: await response.blob(),
    filename,
  };
}

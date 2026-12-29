import { env } from '@/utils/env';
import { ApiError, ApiErrorResponse } from '@/types/api';

type ApiNamespace = 'v0' | 'v1';

interface RequestOptions extends RequestInit {
  namespace?: ApiNamespace;
  timeoutMs?: number;
}

let onUnauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorizedHandler = handler;
}

export async function apiRequest<T>(
  endpoint: string,
  options: RequestOptions = {},
): Promise<T> {
  const { namespace = 'v0', timeoutMs = 15000, headers, ...rest } = options;
  const baseUrl = namespace === 'v1' ? env.apiV1BaseUrl : env.apiBaseUrl;
  const separator = endpoint.includes('?') ? '&' : '?';
  const url = `${baseUrl}${endpoint}${separator}_cb=${Date.now()}`;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url, {
      credentials: 'include',
      ...rest,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...headers,
      },
    });

    const contentType = response.headers.get('content-type') || '';
    const data =
      contentType.includes('application/json') && response.status !== 204
        ? await response.json()
        : null;

    if (!response.ok) {
      if (response.status === 401 && endpoint !== '/auth/login' && onUnauthorizedHandler) {
        onUnauthorizedHandler();
      }
      const errData = data as ApiErrorResponse | null;
      const message =
        errData?.error || errData?.msg || errData?.message || `HTTP ${response.status}`;
      throw new ApiError(message, response.status, data);
    }

    return data as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError('Request timed out', 408);
    }
    throw new ApiError('Unable to reach the server', 0, err);
  } finally {
    clearTimeout(timer);
  }
}

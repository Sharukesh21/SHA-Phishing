import { env } from '@/utils/env';
import { ApiError, ApiErrorResponse } from '@/types/api';

type ApiNamespace = 'v0' | 'v1';

interface RequestOptions extends RequestInit {
  namespace?: ApiNamespace;
  timeoutMs?: number;
  retries?: number;
}

let onUnauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorizedHandler = handler;
}

function normalizeHttpError(status: number, data: ApiErrorResponse | null): string {
  const serverMsg = data?.error || data?.msg || data?.message;
  if (serverMsg && status < 500) return serverMsg;
  switch (status) {
    case 400:
      return 'Invalid request. Please check your input.';
    case 401:
      return 'Session expired. Please sign in again.';
    case 403:
      return 'You do not have permission to perform this action.';
    case 404:
      return 'Requested resource was not found.';
    case 409:
      return 'A conflict occurred with the current state.';
    case 422:
      return 'The submitted data could not be processed.';
    case 429:
      return 'Rate limit exceeded. Please wait a moment and try again.';
    default:
      return status >= 500
        ? 'The server encountered an error. Please try again later.'
        : `HTTP ${status}`;
  }
}

export async function apiRequest<T>(
  endpoint: string,
  options: RequestOptions = {},
): Promise<T> {
  const { namespace = 'v0', timeoutMs = 15000, retries, headers, signal, ...rest } = options;
  const method = (rest.method ?? 'GET').toUpperCase();
  const maxRetries = retries ?? (method === 'GET' ? 2 : 0);
  const baseUrl = namespace === 'v1' ? env.apiV1BaseUrl : env.apiBaseUrl;
  const separator = endpoint.includes('?') ? '&' : '?';
  const url = `${baseUrl}${endpoint}${separator}_cb=${Date.now()}`;

  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    const controller = new AbortController();
    const onAbort = () => controller.abort();
    signal?.addEventListener('abort', onAbort, { once: true });
    const timer = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const response = await fetch(url, {
        credentials: 'include',
        ...rest,
        method,
        signal: controller.signal,
        headers: {
          'Content-Type': 'application/json',
          ...headers,
        },
      });

      const contentType = response.headers.get('content-type') || '';
      const data =
        contentType.includes('application/json') && response.status !== 204
          ? ((await response.json()) as ApiErrorResponse)
          : null;

      if (!response.ok) {
        if (response.status === 401 && endpoint !== '/auth/login' && onUnauthorizedHandler) {
          onUnauthorizedHandler();
        }
        if ((response.status === 429 || response.status >= 500) && attempt < maxRetries) {
          const delay = Math.min(1000 * 2 ** attempt, 4000);
          await new Promise((r) => setTimeout(r, delay));
          continue;
        }
        throw new ApiError(normalizeHttpError(response.status, data), response.status, data);
      }

      return data as T;
    } catch (err) {
      if (err instanceof ApiError) throw err;
      if (err instanceof DOMException && err.name === 'AbortError') {
        if (signal?.aborted) throw new ApiError('Request cancelled.', 499);
        throw new ApiError('Request timed out.', 408);
      }
      if (attempt < maxRetries) {
        await new Promise((r) => setTimeout(r, 1000 * 2 ** attempt));
        continue;
      }
      throw new ApiError('Unable to reach the server. Check your connection.', 0, err);
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener('abort', onAbort);
    }
  }

  throw new ApiError('Request failed after retries.', 503);
}

export const env = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || '/api',
  apiV1BaseUrl: import.meta.env.VITE_API_V1_BASE_URL || '/api/v1',
  appName: import.meta.env.VITE_APP_NAME || 'SHA Core',
} as const;

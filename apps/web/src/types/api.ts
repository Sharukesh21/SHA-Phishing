export interface User {
  id: number;
  username: string;
  email: string;
  role?: string;
  tier?: string;
  auth_provider?: string;
}

export interface ApiErrorResponse {
  error?: string;
  msg?: string;
  message?: string;
}

export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(message: string, status: number, data?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

export interface ScanJobResponse {
  job_id?: string;
  status?: 'pending' | 'started' | 'complete' | 'failed';
  error?: string;
  [key: string]: unknown;
}

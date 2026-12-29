import { apiRequest } from '@/services/api/client';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { ScanJobResponse } from '@/types/api';

const ACTIVE_JOB_KEY = 'sha_active_scan_job';

export async function submitAndPollScan(
  endpoint: string,
  body: Record<string, unknown>,
  signal?: AbortSignal,
): Promise<ScanJobResponse> {
  const submitResp = await apiRequest<ScanJobResponse>(endpoint, {
    method: 'POST',
    body: JSON.stringify(body),
    signal,
  });

  if (!submitResp?.job_id) {
    return submitResp;
  }

  localStorage.setItem(ACTIVE_JOB_KEY, submitResp.job_id);
  try {
    return await pollExistingJob(submitResp.job_id, signal);
  } finally {
    localStorage.removeItem(ACTIVE_JOB_KEY);
  }
}

export async function pollExistingJob(
  jobId: string,
  signal?: AbortSignal,
): Promise<ScanJobResponse> {
  const maxRetries = 40;
  for (let i = 0; i < maxRetries; i++) {
    if (signal?.aborted) throw new Error('Scan cancelled.');
    await new Promise((r) => setTimeout(r, 1500));
    const poll = await apiRequest<ScanJobResponse>(API_ENDPOINTS.scan.result(jobId), {
      signal,
    });
    if (poll.status === 'complete') return poll;
    if (poll.status === 'failed') {
      throw new Error(poll.error || 'Scan job failed on server.');
    }
  }
  throw new Error('Scan timed out after 60 seconds.');
}

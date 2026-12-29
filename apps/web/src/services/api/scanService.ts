import { apiRequest } from '@/services/api/client';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { ScanJobResponse } from '@/types/api';

export async function submitAndPollScan(
  endpoint: string,
  body: Record<string, unknown>,
): Promise<ScanJobResponse> {
  const submitResp = await apiRequest<ScanJobResponse>(endpoint, {
    method: 'POST',
    body: JSON.stringify(body),
  });

  if (!submitResp?.job_id) {
    return submitResp;
  }

  const maxRetries = 40;
  for (let i = 0; i < maxRetries; i++) {
    await new Promise((r) => setTimeout(r, 1500));
    const poll = await apiRequest<ScanJobResponse>(
      API_ENDPOINTS.scan.result(submitResp.job_id),
    );
    if (poll.status === 'complete') return poll;
    if (poll.status === 'failed') {
      throw new Error(poll.error || 'Scan job failed on server.');
    }
  }

  throw new Error('Scan timed out after 60 seconds.');
}

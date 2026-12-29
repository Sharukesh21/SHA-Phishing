import { useEffect, useState } from 'react';
import { apiRequest } from '@/services/api/client';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, Skeleton, StatusBadge } from '@/components/ui';

interface ScanRecord {
  id: number;
  url?: string;
  target?: string;
  verdict?: string;
  created_at?: string;
}

export function HistoryPage() {
  const [scans, setScans] = useState<ScanRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function loadHistory() {
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest<ScanRecord[] | { scans?: ScanRecord[] }>(
        API_ENDPOINTS.reports.history,
      );
      setScans(Array.isArray(data) ? data : data.scans ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load scan history.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadHistory();
  }, []);

  if (loading) return <Skeleton className="h-48 w-full" />;
  if (error) return <ErrorState message={error} onRetry={loadHistory} />;
  if (scans.length === 0) {
    return <EmptyState title="No scan history" description="Run a URL or email scan to see records here." />;
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Scan History</CardTitle>
      </CardHeader>
      <CardContent className="divide-y divide-border p-0">
        {scans.map((scan) => (
          <div key={scan.id} className="flex items-center justify-between px-5 py-3 text-sm">
            <span className="truncate font-mono text-slate-200">{scan.url ?? scan.target ?? `Scan #${scan.id}`}</span>
            <StatusBadge status="info" label={scan.verdict ?? 'completed'} />
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

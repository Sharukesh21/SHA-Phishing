import { useEffect, useMemo, useState } from 'react';
import { apiRequest } from '@/services/api/client';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  Input,
  Skeleton,
  StatusBadge,
} from '@/components/ui';

interface ScanRecord {
  id: number;
  url?: string;
  target?: string;
  scan_type?: string;
  verdict?: string;
  risk_score?: number;
  created_at?: string;
}

const PAGE_SIZE = 10;

export function HistoryPage() {
  const [scans, setScans] = useState<ScanRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [riskFilter, setRiskFilter] = useState('all');
  const [page, setPage] = useState(1);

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

  const filtered = useMemo(() => {
    return scans.filter((s) => {
      const target = (s.url ?? s.target ?? '').toLowerCase();
      const verdict = (s.verdict ?? '').toLowerCase();
      const matchesSearch = !search.trim() || target.includes(search.trim().toLowerCase());
      const matchesRisk = riskFilter === 'all' || verdict.includes(riskFilter);
      return matchesSearch && matchesRisk;
    });
  }, [scans, search, riskFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const paginated = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  if (loading) return <Skeleton className="h-48 w-full" />;
  if (error) return <ErrorState message={error} onRetry={loadHistory} />;

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 gap-2">
          <Input
            placeholder="Search URL or target..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
          <select
            aria-label="Filter by risk"
            value={riskFilter}
            onChange={(e) => {
              setRiskFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-border bg-surface px-3 py-2 text-xs text-slate-200 focus:outline-none"
          >
            <option value="all">All Verdicts</option>
            <option value="safe">Safe</option>
            <option value="suspicious">Suspicious</option>
            <option value="phish">Malicious</option>
          </select>
        </div>
        <Button variant="secondary" size="sm" onClick={loadHistory}>
          Refresh
        </Button>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No matching scans"
          description="Try adjusting your search or filter, or run a new scan."
        />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Scan History ({filtered.length})</CardTitle>
          </CardHeader>
          <CardContent className="divide-y divide-border p-0">
            {paginated.map((scan) => {
              const v = (scan.verdict ?? 'unknown').toLowerCase();
              const status =
                v.includes('phish') || v.includes('malicious')
                  ? 'malicious'
                  : v.includes('suspicious')
                    ? 'suspicious'
                    : v.includes('safe') || v.includes('legit')
                      ? 'safe'
                      : 'unknown';
              return (
                <div
                  key={scan.id}
                  className="flex flex-col gap-1 px-5 py-3 text-sm sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <p className="truncate font-mono text-xs text-slate-200">
                      {scan.url ?? scan.target ?? `Scan #${scan.id}`}
                    </p>
                    {scan.created_at && (
                      <p className="text-xs text-slate-500">{scan.created_at}</p>
                    )}
                  </div>
                  <StatusBadge status={status} label={scan.verdict ?? 'completed'} />
                </div>
              );
            })}
          </CardContent>
        </Card>
      )}

      {totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span>
            Page {page} of {totalPages}
          </span>
          <div className="flex gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
            >
              Previous
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

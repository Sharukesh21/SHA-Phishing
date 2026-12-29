import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest } from '@/services/api/client';
import { Button, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, Skeleton, StatusBadge } from '@/components/ui';

interface AlertItem {
  id: number;
  type?: string;
  severity?: 'info' | 'warning' | 'critical';
  title: string;
  message?: string;
  link?: string;
  is_read: boolean;
  created_at?: string;
}

export function AlertsPage() {
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [severity, setSeverity] = useState('');
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadAlerts = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = new URLSearchParams({ limit: '50' });
      if (unreadOnly) params.set('unread_only', 'true');
      if (severity) params.set('severity', severity);
      const res = await apiRequest<{ data?: AlertItem[] }>(`/notifications/?${params.toString()}`, {
        namespace: 'v1',
      });
      setAlerts(res.data ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load alerts.');
    } finally {
      setLoading(false);
    }
  }, [severity, unreadOnly]);

  useEffect(() => {
    void loadAlerts();
  }, [loadAlerts]);

  async function handleMarkRead(id: number) {
    try {
      await apiRequest(`/notifications/${id}/read`, { namespace: 'v1', method: 'POST' });
      setAlerts((prev) => prev.map((a) => (a.id === id ? { ...a, is_read: true } : a)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to mark alert as read.');
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by severity"
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="rounded-lg border border-border bg-surface px-3 py-2 text-xs text-slate-200 focus:outline-none"
          >
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="warning">Warning</option>
            <option value="info">Info</option>
          </select>
          <Button
            variant={unreadOnly ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => setUnreadOnly((u) => !u)}
          >
            {unreadOnly ? 'Unread Only' : 'All Alerts'}
          </Button>
        </div>
        <Button variant="secondary" size="sm" onClick={loadAlerts}>
          Refresh
        </Button>
      </div>

      {loading ? (
        <Skeleton className="h-40 w-full" />
      ) : error ? (
        <ErrorState message={error} onRetry={loadAlerts} />
      ) : alerts.length === 0 ? (
        <EmptyState title="No alerts" description="You have no matching security alerts." />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Alert Center ({alerts.length})</CardTitle>
          </CardHeader>
          <CardContent className="divide-y divide-border p-0">
            {alerts.map((a) => {
              const badge =
                a.severity === 'critical'
                  ? 'malicious'
                  : a.severity === 'warning'
                    ? 'suspicious'
                    : 'info';
              return (
                <div
                  key={a.id}
                  className="flex flex-col gap-2 px-5 py-3 text-sm sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <StatusBadge status={badge} label={a.severity ?? 'info'} />
                      <span className={`font-medium ${a.is_read ? 'text-slate-400' : 'text-slate-100'}`}>
                        {a.title}
                      </span>
                    </div>
                    {a.message && <p className="text-xs text-slate-400">{a.message}</p>}
                    <div className="flex items-center gap-3 text-[11px] text-slate-500">
                      {a.created_at && <span>{new Date(a.created_at).toLocaleString()}</span>}
                      {a.link && a.link.startsWith('/') && (
                        <Link to={a.link} className="text-sky-400 hover:text-sky-300">
                          Investigate →
                        </Link>
                      )}
                    </div>
                  </div>
                  {!a.is_read && (
                    <Button variant="ghost" size="sm" onClick={() => handleMarkRead(a.id)}>
                      Mark Read
                    </Button>
                  )}
                </div>
              );
            })}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

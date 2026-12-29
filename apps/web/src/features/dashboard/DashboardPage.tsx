import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest } from '@/services/api/client';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorState, Skeleton } from '@/components/ui';
import { OnboardingBanner } from '@/features/dashboard/OnboardingBanner';

interface DashboardStats {
  total_scans?: number;
  phishing_count?: number;
  suspicious_count?: number;
  safe_count?: number;
  safe_urls?: number;
}

export function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function loadDashboard() {
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest<DashboardStats>(API_ENDPOINTS.reports.stats);
      setStats(data);
      setLastUpdated(new Date().toLocaleTimeString());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard stats.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, []);

  return (
    <div className="space-y-6">
      <OnboardingBanner />

      <div className="flex items-center justify-between">
        <p className="text-xs text-slate-400">
          {lastUpdated ? `Last updated at ${lastUpdated}` : 'Loading telemetry...'}
        </p>
        <Button variant="secondary" size="sm" onClick={loadDashboard} disabled={loading}>
          Refresh
        </Button>
      </div>

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
      ) : error ? (
        <ErrorState message={error} onRetry={loadDashboard} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Link to="/history">
            <Card className="transition-colors hover:border-sky-500/40">
              <CardHeader>
                <CardTitle>Total Scans</CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-semibold">{stats?.total_scans ?? 0}</CardContent>
            </Card>
          </Link>
          <Link to="/history">
            <Card className="transition-colors hover:border-red-500/40">
              <CardHeader>
                <CardTitle>Phishing Detected</CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-risk-malicious">
                {stats?.phishing_count ?? 0}
              </CardContent>
            </Card>
          </Link>
          <Link to="/history">
            <Card className="transition-colors hover:border-amber-500/40">
              <CardHeader>
                <CardTitle>Suspicious</CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-risk-suspicious">
                {stats?.suspicious_count ?? 0}
              </CardContent>
            </Card>
          </Link>
          <Link to="/history">
            <Card className="transition-colors hover:border-emerald-500/40">
              <CardHeader>
                <CardTitle>Safe</CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-risk-safe">
                {stats?.safe_count ?? stats?.safe_urls ?? 0}
              </CardContent>
            </Card>
          </Link>
        </div>
      )}
    </div>
  );
}

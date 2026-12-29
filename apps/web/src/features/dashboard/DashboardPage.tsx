import { useEffect, useState } from 'react';
import { apiRequest } from '@/services/api/client';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { Card, CardContent, CardHeader, CardTitle, ErrorState, Skeleton } from '@/components/ui';
import { OnboardingBanner } from '@/features/dashboard/OnboardingBanner';

interface DashboardStats {
  total_scans?: number;
  phishing_detected?: number;
  safe_urls?: number;
  suspicious_urls?: number;
}

export function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function loadStats() {
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest<DashboardStats>(API_ENDPOINTS.reports.stats);
      setStats(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard stats.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadStats();
  }, []);

  return (
    <div className="space-y-6">
      <OnboardingBanner />
      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
      ) : error ? (
        <ErrorState message={error} onRetry={loadStats} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader>
              <CardTitle>Total Scans</CardTitle>
            </CardHeader>
            <CardContent className="text-2xl font-semibold">{stats?.total_scans ?? 0}</CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Phishing Detected</CardTitle>
            </CardHeader>
            <CardContent className="text-2xl font-semibold text-risk-malicious">
              {stats?.phishing_detected ?? 0}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Suspicious</CardTitle>
            </CardHeader>
            <CardContent className="text-2xl font-semibold text-risk-suspicious">
              {stats?.suspicious_urls ?? 0}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Safe</CardTitle>
            </CardHeader>
            <CardContent className="text-2xl font-semibold text-risk-safe">
              {stats?.safe_urls ?? 0}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

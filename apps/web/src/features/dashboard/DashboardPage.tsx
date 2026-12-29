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

interface TimelineResponse {
  labels: string[];
  safe: number[];
  threats: number[];
}

interface DistributionResponse {
  safe: number;
  suspicious: number;
  phishing: number;
  total: number;
}

export function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null);
  const [distribution, setDistribution] = useState<DistributionResponse | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function loadDashboard() {
    setLoading(true);
    setError('');
    try {
      const [statsRes, timelineRes, distRes] = await Promise.allSettled([
        apiRequest<DashboardStats>(API_ENDPOINTS.reports.stats),
        apiRequest<TimelineResponse>(API_ENDPOINTS.reports.timeline),
        apiRequest<DistributionResponse>(API_ENDPOINTS.reports.distribution),
      ]);

      if (statsRes.status === 'fulfilled') setStats(statsRes.value);
      if (timelineRes.status === 'fulfilled') setTimeline(timelineRes.value);
      if (distRes.status === 'fulfilled') setDistribution(distRes.value);

      if (
        statsRes.status === 'rejected' &&
        timelineRes.status === 'rejected' &&
        distRes.status === 'rejected'
      ) {
        setError('Failed to load dashboard telemetry.');
      } else {
        setLastUpdated(new Date().toLocaleTimeString());
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, []);

  const distTotal = distribution?.total ?? 0;

  return (
    <div className="space-y-6">
      <OnboardingBanner />

      <div className="flex items-center justify-between">
        <p className="text-xs text-slate-400">
          {lastUpdated ? `Last updated at ${lastUpdated} (UTC reporting)` : 'Loading telemetry...'}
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
        <>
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

          <div className="grid gap-6 lg:grid-cols-2">
            {/* 7-Day Timeline: Safe vs Combined Threats */}
            <Card>
              <CardHeader>
                <CardTitle>7-Day Scan Volume (Safe vs. Combined Threats)</CardTitle>
              </CardHeader>
              <CardContent>
                {!timeline || timeline.labels.length === 0 ? (
                  <p className="text-xs text-slate-400">No timeline data available.</p>
                ) : (
                  <div className="space-y-3" aria-label="7-day scan volume chart">
                    {timeline.labels.map((label, idx) => {
                      const safeVal = timeline.safe[idx] ?? 0;
                      const threatVal = timeline.threats[idx] ?? 0;
                      const rowTotal = Math.max(1, safeVal + threatVal);
                      return (
                        <div key={label} className="space-y-1 text-xs">
                          <div className="flex justify-between text-slate-400">
                            <span>{label}</span>
                            <span>
                              {safeVal} safe / {threatVal} threats
                            </span>
                          </div>
                          <div className="flex h-2 w-full overflow-hidden rounded-full bg-slate-800">
                            <div
                              className="bg-risk-safe"
                              style={{ width: `${(safeVal / rowTotal) * 100}%` }}
                            />
                            <div
                              className="bg-risk-malicious"
                              style={{ width: `${(threatVal / rowTotal) * 100}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Threat Distribution */}
            <Card>
              <CardHeader>
                <CardTitle>Threat Distribution</CardTitle>
              </CardHeader>
              <CardContent>
                {!distribution || distTotal === 0 ? (
                  <p className="text-xs text-slate-400">No distribution data available.</p>
                ) : (
                  <div className="space-y-4 text-xs" aria-label="Threat distribution breakdown">
                    {[
                      { label: 'Safe', value: distribution.safe, color: 'bg-risk-safe' },
                      { label: 'Suspicious', value: distribution.suspicious, color: 'bg-risk-suspicious' },
                      { label: 'Phishing', value: distribution.phishing, color: 'bg-risk-malicious' },
                    ].map((item) => {
                      const pct = Math.round((item.value / distTotal) * 100);
                      return (
                        <div key={item.label} className="space-y-1">
                          <div className="flex justify-between text-slate-300">
                            <span>{item.label}</span>
                            <span>
                              {item.value} ({pct}%)
                            </span>
                          </div>
                          <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
                            <div className={`h-full ${item.color}`} style={{ width: `${pct}%` }} />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}

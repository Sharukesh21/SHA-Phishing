import { FormEvent, useState } from 'react';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { submitAndPollScan } from '@/services/api/scanService';
import { ScanJobResponse } from '@/types/api';
import { Button, Card, CardContent, CardHeader, CardTitle, Input, RiskMeter, StatusBadge } from '@/components/ui';

export function ScannerPage() {
  const [url, setUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ScanJobResponse | null>(null);

  async function handleScan(e: FormEvent) {
    e.preventDefault();
    if (!url.trim() || loading) return;
    setLoading(true);
    setError('');
    setResult(null);
    try {
      const data = await submitAndPollScan(API_ENDPOINTS.scan.url, { url: url.trim() });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'URL scan failed.');
    } finally {
      setLoading(false);
    }
  }

  const score = Number(result?.risk_score ?? result?.confidence ?? 0);
  const verdict = String(result?.verdict ?? result?.prediction ?? 'unknown').toLowerCase();
  const badgeStatus =
    verdict.includes('phish') || verdict.includes('malicious')
      ? 'malicious'
      : verdict.includes('suspicious')
        ? 'suspicious'
        : verdict.includes('safe') || verdict.includes('legit')
          ? 'safe'
          : 'unknown';

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>URL Phishing Scanner</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleScan} className="flex flex-col gap-3 sm:flex-row">
            <Input
              placeholder="https://example.com/login"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              required
            />
            <Button type="submit" isLoading={loading} className="shrink-0">
              Scan URL
            </Button>
          </form>
          {error && <p role="alert" className="mt-3 text-xs text-red-400">{error}</p>}
        </CardContent>
      </Card>

      {result && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Scan Result</CardTitle>
            <StatusBadge status={badgeStatus} label={verdict} />
          </CardHeader>
          <CardContent className="space-y-4">
            <RiskMeter score={score} />
          </CardContent>
        </Card>
      )}
    </div>
  );
}

import { FormEvent, useState } from 'react';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { submitAndPollScan } from '@/services/api/scanService';
import { ScanJobResponse } from '@/types/api';
import { Button, Card, CardContent, CardHeader, CardTitle, RiskMeter, StatusBadge } from '@/components/ui';

export function EmailPage() {
  const [content, setContent] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ScanJobResponse | null>(null);

  async function handleAnalyze(e: FormEvent) {
    e.preventDefault();
    if (!content.trim() || loading) return;
    setLoading(true);
    setError('');
    setResult(null);
    try {
      const data = await submitAndPollScan(API_ENDPOINTS.scan.email, { email_content: content.trim() });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Email analysis failed.');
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
          <CardTitle>Email Phishing Analyzer</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleAnalyze} className="space-y-4">
            <textarea
              rows={6}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Paste raw email headers or body..."
              className="w-full rounded-lg border border-border bg-canvas p-3 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              required
            />
            <Button type="submit" isLoading={loading}>
              Analyze Email
            </Button>
          </form>
          {error && <p role="alert" className="mt-3 text-xs text-red-400">{error}</p>}
        </CardContent>
      </Card>

      {result && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Analysis Result</CardTitle>
            <StatusBadge status={badgeStatus} label={verdict} />
          </CardHeader>
          <CardContent>
            <RiskMeter score={score} />
          </CardContent>
        </Card>
      )}
    </div>
  );
}

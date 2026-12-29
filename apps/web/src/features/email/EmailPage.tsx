import { FormEvent, useRef, useState } from 'react';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { submitAndPollScan } from '@/services/api/scanService';
import { ScanJobResponse } from '@/types/api';
import { Button, Card, CardContent, CardHeader, CardTitle } from '@/components/ui';
import { ScanResultView } from '@/components/ui/ScanResultView';

export function EmailPage() {
  const [content, setContent] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ScanJobResponse | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  async function handleAnalyze(e: FormEvent) {
    e.preventDefault();
    if (loading) return;
    setError('');
    setResult(null);

    if (!content.trim()) {
      setError('Paste raw email headers or body content before analyzing.');
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setLoading(true);
    try {
      const data = await submitAndPollScan(
        API_ENDPOINTS.scan.email,
        { email_content: content.trim() },
        controller.signal,
      );
      if (!controller.signal.aborted) {
        setResult(data);
      }
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err instanceof Error ? err.message : 'Email analysis failed.');
      }
    } finally {
      setLoading(false);
    }
  }

  function handleReset() {
    abortRef.current?.abort();
    setContent('');
    setResult(null);
    setError('');
    setLoading(false);
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Email Phishing Analyzer</CardTitle>
          <p className="mt-1 text-xs text-slate-400">
            Paste raw email headers or message body. Remove any sensitive personal data before submitting.
          </p>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleAnalyze} className="space-y-4">
            <textarea
              rows={7}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              disabled={loading}
              placeholder="From: security@example-verify.com&#10;Subject: Urgent: Verify your account&#10;&#10;Click here to confirm..."
              className="w-full rounded-lg border border-border bg-canvas p-3 font-mono text-xs text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              required
            />
            <div className="flex flex-wrap gap-2">
              <Button type="submit" isLoading={loading}>
                {loading ? 'Analyzing...' : 'Analyze Email'}
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() =>
                  setContent(
                    'From: support@paypa1-security.com\nSubject: Immediate Action Required\n\nYour account has been limited. Verify at https://paypa1-verify.example.com',
                  )
                }
                disabled={loading}
              >
                Sample Email
              </Button>
              {(content || result) && (
                <Button type="button" variant="ghost" size="sm" onClick={handleReset}>
                  Clear
                </Button>
              )}
            </div>
          </form>

          {error && (
            <p role="alert" className="text-xs text-red-400">
              {error}
            </p>
          )}
        </CardContent>
      </Card>

      {result && (
        <ScanResultView result={result} scanType="Email" onReset={handleReset} />
      )}
    </div>
  );
}

import { FormEvent, useRef, useState } from 'react';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { submitAndPollScan } from '@/services/api/scanService';
import { ScanJobResponse } from '@/types/api';
import { Button, Card, CardContent, CardHeader, CardTitle, Input } from '@/components/ui';
import { ScanResultView } from '@/components/ui/ScanResultView';

function normalizeUrl(raw: string): string | null {
  const trimmed = raw.trim();
  if (!trimmed || trimmed.length > 2048) return null;
  const withProtocol = /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
  try {
    const parsed = new URL(withProtocol);
    if (!['http:', 'https:'].includes(parsed.protocol) || !parsed.hostname.includes('.')) {
      return null;
    }
    return parsed.toString();
  } catch {
    return null;
  }
}

export function ScannerPage() {
  const [url, setUrl] = useState('');
  const [submittedUrl, setSubmittedUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ScanJobResponse | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  async function handleScan(e: FormEvent) {
    e.preventDefault();
    if (loading) return;
    setError('');
    setResult(null);

    const normalized = normalizeUrl(url);
    if (!normalized) {
      setError('Enter a valid http(s) URL (max 2048 characters).');
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setSubmittedUrl(normalized);
    setLoading(true);
    try {
      const data = await submitAndPollScan(
        API_ENDPOINTS.scan.url,
        { url: normalized },
        controller.signal,
      );
      if (!controller.signal.aborted) {
        setResult(data);
      }
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err instanceof Error ? err.message : 'URL scan failed.');
      }
    } finally {
      setLoading(false);
    }
  }

  async function handlePaste() {
    try {
      const text = await navigator.clipboard?.readText();
      if (text) setUrl(text.trim());
    } catch {
      setError('Clipboard access denied. Paste manually.');
    }
  }

  function handleReset() {
    abortRef.current?.abort();
    setUrl('');
    setSubmittedUrl('');
    setResult(null);
    setError('');
    setLoading(false);
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>URL Phishing Scanner</CardTitle>
          <p className="mt-1 text-xs text-slate-400">
            Submitted URLs are analyzed by the backend threat engine. Never open suspicious links directly.
          </p>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleScan} className="flex flex-col gap-3 sm:flex-row">
            <Input
              placeholder="https://example.com/login"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              disabled={loading}
              required
            />
            <Button type="submit" isLoading={loading} className="shrink-0">
              {loading ? 'Scanning...' : 'Scan URL'}
            </Button>
          </form>

          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={handlePaste} disabled={loading}>
              Paste URL
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setUrl('https://login-verify-account-example.com/auth')}
              disabled={loading}
            >
              Sample URL
            </Button>
            {(url || result) && (
              <Button type="button" variant="ghost" size="sm" onClick={handleReset}>
                Clear
              </Button>
            )}
          </div>

          {loading && submittedUrl && (
            <p className="text-xs text-sky-400">
              Analyzing <span className="font-mono">{submittedUrl}</span>...
            </p>
          )}
          {error && (
            <p role="alert" className="text-xs text-red-400">
              {error}
            </p>
          )}
        </CardContent>
      </Card>

      {result && (
        <ScanResultView
          result={result}
          scanType="URL"
          targetLabel={submittedUrl}
          onReset={handleReset}
        />
      )}
    </div>
  );
}

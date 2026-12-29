import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest } from '@/services/api/client';
import { ScanJobResponse } from '@/types/api';
import { Button, Card, CardContent, CardHeader, CardTitle, RiskMeter, StatusBadge } from '@/components/ui';

interface ScanResultViewProps {
  result: ScanJobResponse;
  scanType: 'URL' | 'Email';
  targetLabel?: string;
  onReset?: () => void;
}

export function ScanResultView({ result, scanType, targetLabel, onReset }: ScanResultViewProps) {
  const [copied, setCopied] = useState(false);
  const [aiSummary, setAiSummary] = useState<string>('');
  const [timeline, setTimeline] = useState<Array<{ id: string; description: string; timestamp?: string }>>([]);

  const scanId = result.scan_id ?? result.id;

  useEffect(() => {
    if (!scanId) return;
    let active = true;
    void apiRequest<{ summary?: string }>('/scan/explain', {
      method: 'POST',
      body: JSON.stringify({ scan_id: scanId }),
    })
      .then((res) => {
        if (active && res.summary) setAiSummary(res.summary);
      })
      .catch(() => {});

    void apiRequest<{ events?: Array<{ id: string; description: string; timestamp?: string }> }>(
      `/scan/${String(scanId)}/timeline`,
    )
      .then((res) => {
        if (active && Array.isArray(res.events)) setTimeline(res.events);
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, [scanId]);

  const rawScore = result.risk_score ?? result.score;
  const score = rawScore !== undefined && rawScore !== null ? Number(rawScore) : null;
  const confidence = result.confidence !== undefined ? Number(result.confidence) : null;
  const verdict = String(result.verdict ?? result.prediction ?? 'unknown').toLowerCase();
  const badgeStatus =
    verdict.includes('phish') || verdict.includes('malicious')
      ? 'malicious'
      : verdict.includes('suspicious')
        ? 'suspicious'
        : verdict.includes('safe') || verdict.includes('legit')
          ? 'safe'
          : 'unknown';

  const indicators = Array.isArray(result.indicators)
    ? (result.indicators as string[])
    : Array.isArray(result.reasons)
      ? (result.reasons as string[])
      : [];

  const summaryText = `SHA Core ${scanType} Scan\nTarget: ${targetLabel ?? 'N/A'}\nVerdict: ${verdict}\nRisk Score: ${score !== null ? `${score}/100` : 'Unavailable'}`;

  async function handleCopy() {
    await navigator.clipboard?.writeText(summaryText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <Card>
      <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <CardTitle className="text-base">{scanType} Analysis Result</CardTitle>
          {targetLabel && (
            <p className="mt-1 break-all font-mono text-xs text-slate-400">{targetLabel}</p>
          )}
        </div>
        <StatusBadge status={badgeStatus} label={verdict} />
      </CardHeader>
      <CardContent className="space-y-5">
        {score !== null && !Number.isNaN(score) ? (
          <RiskMeter score={score} />
        ) : (
          <p className="text-xs text-slate-400">Risk Score: Unavailable</p>
        )}

        <div className="grid gap-3 text-xs text-slate-400 sm:grid-cols-3">
          <div>
            <span className="block text-slate-500">Scan Type</span>
            <span className="font-medium text-slate-200">{scanType}</span>
          </div>
          {confidence !== null && !Number.isNaN(confidence) && (
            <div>
              <span className="block text-slate-500">Model Confidence</span>
              <span className="font-medium text-slate-200">{Math.round(confidence)}%</span>
            </div>
          )}
          <div>
            <span className="block text-slate-500">Timestamp</span>
            <span className="font-medium text-slate-200">
              {result.created_at ? String(result.created_at) : 'Unavailable'}
            </span>
          </div>
        </div>

        {indicators.length > 0 && (
          <div className="space-y-2">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Verified Detection Evidence
            </h4>
            <ul className="list-inside list-disc space-y-1 text-xs text-slate-300">
              {indicators.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="rounded-lg border border-border bg-canvas p-3 text-xs">
          <span className="font-semibold text-slate-300">Verified Summary: </span>
          <span className="text-slate-400">
            {aiSummary ||
              (badgeStatus === 'malicious'
                ? 'This target exhibits strong phishing or malicious indicators. Do not open or trust it.'
                : badgeStatus === 'suspicious'
                  ? 'This target shows suspicious characteristics. Verify the sender or domain independently.'
                  : badgeStatus === 'safe'
                    ? 'No known phishing indicators were detected in this scan.'
                    : 'The scan returned an inconclusive status.')}
          </span>
        </div>

        {timeline.length > 0 && (
          <div className="space-y-2">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Investigation Timeline
            </h4>
            <ul className="space-y-1 text-xs text-slate-400">
              {timeline.map((ev) => (
                <li key={ev.id} className="flex justify-between">
                  <span>{ev.description}</span>
                  {ev.timestamp && <span className="font-mono text-slate-500">{ev.timestamp}</span>}
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="flex flex-wrap gap-2 border-t border-border pt-4">
          <Button variant="secondary" size="sm" onClick={handleCopy}>
            {copied ? 'Copied!' : 'Copy Summary'}
          </Button>
          <Button variant="secondary" size="sm" onClick={() => window.print()}>
            Print Report
          </Button>
          <Link to="/history">
            <Button variant="ghost" size="sm">
              Open History
            </Button>
          </Link>
          {onReset && (
            <Button variant="ghost" size="sm" onClick={onReset}>
              Scan Another
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

import { FormEvent, useEffect, useState } from 'react';
import { apiRequest } from '@/services/api/client';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorState, Input, Skeleton, StatusBadge } from '@/components/ui';

interface Simulation {
  id: number;
  name?: string;
  target_group?: string;
  status?: string;
}

interface Webhook {
  id: number;
  name?: string;
  url?: string;
  provider?: string;
}

interface InboxIntegration {
  id: number;
  provider?: string;
  email?: string;
  status?: string;
}

export function EnterprisePage() {
  const [simulations, setSimulations] = useState<Simulation[]>([]);
  const [webhooks, setWebhooks] = useState<Webhook[]>([]);
  const [inboxes, setInboxes] = useState<InboxIntegration[]>([]);
  const [webhookUrl, setWebhookUrl] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function loadEnterprise() {
    setLoading(true);
    setError('');
    try {
      const [simRes, whRes, inbRes] = await Promise.allSettled([
        apiRequest<{ data?: Simulation[] } | Simulation[]>(API_ENDPOINTS.v1.simulations, { namespace: 'v1' }),
        apiRequest<{ data?: Webhook[] } | Webhook[]>(API_ENDPOINTS.v1.webhooks, { namespace: 'v1' }),
        apiRequest<{ data?: InboxIntegration[] } | InboxIntegration[]>(API_ENDPOINTS.v1.inbox, { namespace: 'v1' }),
      ]);
      if (simRes.status === 'fulfilled') {
        const v = simRes.value;
        setSimulations(Array.isArray(v) ? v : v.data ?? []);
      }
      if (whRes.status === 'fulfilled') {
        const v = whRes.value;
        setWebhooks(Array.isArray(v) ? v : v.data ?? []);
      }
      if (inbRes.status === 'fulfilled') {
        const v = inbRes.value;
        setInboxes(Array.isArray(v) ? v : v.data ?? []);
      }
      if (simRes.status === 'rejected' && whRes.status === 'rejected' && inbRes.status === 'rejected') {
        setError('Enterprise features require a Pro/Enterprise plan or admin access.');
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadEnterprise();
  }, []);

  async function handleAddWebhook(e: FormEvent) {
    e.preventDefault();
    if (!webhookUrl.trim().startsWith('https://')) {
      setError('Webhook URL must use HTTPS.');
      return;
    }
    try {
      await apiRequest(API_ENDPOINTS.v1.webhooks, {
        namespace: 'v1',
        method: 'POST',
        body: JSON.stringify({ url: webhookUrl.trim(), provider: 'custom' }),
      });
      setWebhookUrl('');
      await loadEnterprise();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create webhook.');
    }
  }

  if (loading) return <Skeleton className="h-48 w-full" />;
  if (error && simulations.length === 0 && webhooks.length === 0 && inboxes.length === 0) {
    return <ErrorState message={error} onRetry={loadEnterprise} />;
  }

  return (
    <div className="space-y-6">
      {error && <p role="alert" className="text-xs text-red-400">{error}</p>}

      <Card>
        <CardHeader>
          <CardTitle>SIEM Webhooks ({webhooks.length})</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleAddWebhook} className="flex flex-col gap-3 sm:flex-row">
            <Input
              type="url"
              placeholder="https://siem.company.com/webhook"
              value={webhookUrl}
              onChange={(e) => setWebhookUrl(e.target.value)}
              required
            />
            <Button type="submit" className="shrink-0">Add Webhook</Button>
          </form>
          {webhooks.map((w) => (
            <div key={w.id} className="flex items-center justify-between border-t border-border pt-2 text-xs">
              <span className="truncate font-mono text-slate-300">{w.url ?? w.name}</span>
              <StatusBadge status="info" label={w.provider ?? 'webhook'} />
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Phishing Simulations ({simulations.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs text-slate-400">
            {simulations.length === 0 ? (
              <p>No simulation campaigns found.</p>
            ) : (
              simulations.map((s) => (
                <div key={s.id} className="flex justify-between border-b border-border pb-2">
                  <span className="text-slate-200">{s.name ?? `Campaign #${s.id}`}</span>
                  <StatusBadge status="info" label={s.status ?? 'active'} />
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Inbox Integrations ({inboxes.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs text-slate-400">
            {inboxes.length === 0 ? (
              <p>No connected inboxes.</p>
            ) : (
              inboxes.map((i) => (
                <div key={i.id} className="flex justify-between border-b border-border pb-2">
                  <span className="text-slate-200">{i.email ?? i.provider}</span>
                  <StatusBadge status="safe" label={i.status ?? 'connected'} />
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

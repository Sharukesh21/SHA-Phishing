import { FormEvent, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { apiRequest } from '@/services/api/client';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { Button, Card, CardContent, CardHeader, CardTitle, Input, Skeleton, StatusBadge } from '@/components/ui';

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
  is_active?: boolean;
}

export function EnterprisePage() {
  const [searchParams] = useSearchParams();
  const oauthStatus = searchParams.get('oauth');

  const [simulations, setSimulations] = useState<Simulation[]>([]);
  const [webhooks, setWebhooks] = useState<Webhook[]>([]);
  const [inboxes, setInboxes] = useState<InboxIntegration[]>([]);

  const [simError, setSimError] = useState('');
  const [whError, setWhError] = useState('');
  const [inbError, setInbError] = useState('');
  const [actionError, setActionError] = useState('');

  const [webhookName, setWebhookName] = useState('');
  const [webhookProvider, setWebhookProvider] = useState('custom');
  const [webhookUrl, setWebhookUrl] = useState('');
  const [simName, setSimName] = useState('');
  const [simTemplate, setSimTemplate] = useState('Password Reset Request');
  const [simTargets, setSimTargets] = useState('');
  const [loading, setLoading] = useState(true);

  async function loadEnterprise() {
    setLoading(true);
    setSimError('');
    setWhError('');
    setInbError('');
    try {
      const [simRes, whRes, inbRes] = await Promise.allSettled([
        apiRequest<{ data?: Simulation[] } | Simulation[]>(API_ENDPOINTS.v1.simulations, { namespace: 'v1' }),
        apiRequest<{ data?: Webhook[] } | Webhook[]>(API_ENDPOINTS.v1.webhooks, { namespace: 'v1' }),
        apiRequest<{ data?: InboxIntegration[] } | InboxIntegration[]>(API_ENDPOINTS.v1.inbox, { namespace: 'v1' }),
      ]);

      if (simRes.status === 'fulfilled') {
        const v = simRes.value;
        setSimulations(Array.isArray(v) ? v : v.data ?? []);
      } else {
        setSimError(simRes.reason instanceof Error ? simRes.reason.message : 'Failed to load simulations.');
      }

      if (whRes.status === 'fulfilled') {
        const v = whRes.value;
        setWebhooks(Array.isArray(v) ? v : v.data ?? []);
      } else {
        setWhError(whRes.reason instanceof Error ? whRes.reason.message : 'Failed to load webhooks.');
      }

      if (inbRes.status === 'fulfilled') {
        const v = inbRes.value;
        setInboxes(Array.isArray(v) ? v : v.data ?? []);
      } else {
        setInbError(inbRes.reason instanceof Error ? inbRes.reason.message : 'Failed to load inbox integrations.');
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
    setActionError('');
    if (!webhookName.trim() || !webhookUrl.trim().startsWith('https://')) {
      setActionError('Webhook name and an HTTPS URL are required.');
      return;
    }
    try {
      await apiRequest(API_ENDPOINTS.v1.webhooks, {
        namespace: 'v1',
        method: 'POST',
        body: JSON.stringify({
          name: webhookName.trim(),
          provider: webhookProvider,
          url: webhookUrl.trim(),
        }),
      });
      setWebhookName('');
      setWebhookUrl('');
      await loadEnterprise();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to create webhook.');
    }
  }

  async function handleCreateSimulation(e: FormEvent) {
    e.preventDefault();
    setActionError('');
    const targets = simTargets
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    if (!simName.trim() || targets.length === 0) {
      setActionError('Campaign name and at least one target email are required.');
      return;
    }
    try {
      await apiRequest(API_ENDPOINTS.v1.simulations, {
        namespace: 'v1',
        method: 'POST',
        body: JSON.stringify({
          name: simName.trim(),
          template: simTemplate,
          target_emails: targets,
        }),
      });
      setSimName('');
      setSimTargets('');
      await loadEnterprise();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to create simulation.');
    }
  }

  async function handleConnectInbox(provider: 'microsoft' | 'google') {
    setActionError('');
    try {
      const res = await apiRequest<{ url?: string }>(API_ENDPOINTS.v1.inboxOAuthLogin(provider), {
        namespace: 'v1',
      });
      if (res.url) window.location.href = res.url;
    } catch (err) {
      setActionError(err instanceof Error ? err.message : `Failed to initiate ${provider} OAuth.`);
    }
  }

  if (loading) return <Skeleton className="h-48 w-full" />;

  return (
    <div className="space-y-6">
      {oauthStatus === 'success' && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
          Inbox connected successfully.
        </div>
      )}
      {oauthStatus === 'error' && (
        <div role="alert" className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2 text-xs text-red-400">
          Inbox OAuth connection failed or expired.
        </div>
      )}
      {actionError && (
        <p role="alert" className="text-xs text-red-400">
          {actionError}
        </p>
      )}

      <Card>
        <CardHeader>
          <CardTitle>SIEM Webhooks ({webhooks.length})</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleAddWebhook} className="grid gap-3 sm:grid-cols-4">
            <Input
              placeholder="Webhook name"
              value={webhookName}
              onChange={(e) => setWebhookName(e.target.value)}
              required
            />
            <select
              aria-label="Webhook provider"
              value={webhookProvider}
              onChange={(e) => setWebhookProvider(e.target.value)}
              className="rounded-lg border border-border bg-canvas px-3 py-2 text-sm text-slate-200 focus:outline-none"
            >
              <option value="custom">Custom</option>
              <option value="datadog">Datadog</option>
              <option value="splunk">Splunk</option>
              <option value="sentinel">Sentinel</option>
            </select>
            <Input
              type="url"
              placeholder="https://siem.company.com/webhook"
              value={webhookUrl}
              onChange={(e) => setWebhookUrl(e.target.value)}
              required
            />
            <Button type="submit">Add Webhook</Button>
          </form>
          {whError ? (
            <p role="alert" className="text-xs text-red-400">{whError}</p>
          ) : (
            webhooks.map((w) => (
              <div key={w.id} className="flex items-center justify-between border-t border-border pt-2 text-xs">
                <span className="truncate font-mono text-slate-300">{w.name ?? w.url}</span>
                <StatusBadge status="info" label={w.provider ?? 'webhook'} />
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Phishing Simulations ({simulations.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-xs text-slate-400">
            <form onSubmit={handleCreateSimulation} className="space-y-2">
              <div className="flex gap-2">
                <Input
                  placeholder="Campaign name"
                  value={simName}
                  onChange={(e) => setSimName(e.target.value)}
                  required
                />
                <select
                  aria-label="Simulation template"
                  value={simTemplate}
                  onChange={(e) => setSimTemplate(e.target.value)}
                  className="rounded-lg border border-border bg-canvas px-2 py-2 text-xs text-slate-200 focus:outline-none"
                >
                  <option value="Password Reset Request">Password Reset Request</option>
                  <option value="CEO Wire Transfer">CEO Wire Transfer</option>
                  <option value="Package Delivery">Package Delivery</option>
                  <option value="Microsoft 365 Login">Microsoft 365 Login</option>
                  <option value="IT Security Alert">IT Security Alert</option>
                </select>
              </div>
              <div className="flex gap-2">
                <Input
                  placeholder="Target emails (comma-separated)"
                  value={simTargets}
                  onChange={(e) => setSimTargets(e.target.value)}
                  required
                />
                <Button type="submit" size="sm" className="shrink-0">Create</Button>
              </div>
            </form>
            {simError ? (
              <p role="alert" className="text-red-400">{simError}</p>
            ) : simulations.length === 0 ? (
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
          <CardContent className="space-y-4 text-xs text-slate-400">
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" onClick={() => handleConnectInbox('microsoft')}>
                Connect Microsoft 365
              </Button>
              <Button variant="secondary" size="sm" onClick={() => handleConnectInbox('google')}>
                Connect Google Workspace
              </Button>
            </div>
            {inbError ? (
              <p role="alert" className="text-red-400">{inbError}</p>
            ) : inboxes.length === 0 ? (
              <p>No connected inboxes.</p>
            ) : (
              inboxes.map((i) => (
                <div key={i.id} className="flex justify-between border-b border-border pb-2">
                  <span className="text-slate-200">{i.email ?? i.provider}</span>
                  <StatusBadge
                    status={i.is_active ? 'safe' : 'unknown'}
                    label={i.is_active ? 'active' : 'inactive'}
                  />
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

import { FormEvent, useEffect, useState } from 'react';
import { apiRequest } from '@/services/api/client';
import { Button, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, Input, Skeleton } from '@/components/ui';

interface ApiKeyItem {
  id: number;
  name?: string;
  key_prefix?: string;
  created_at?: string;
}

export function ApiKeysPage() {
  const [keys, setKeys] = useState<ApiKeyItem[]>([]);
  const [name, setName] = useState('');
  const [newSecret, setNewSecret] = useState('');
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState('');

  async function loadKeys() {
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest<ApiKeyItem[] | { api_keys?: ApiKeyItem[] }>('/api-keys', {
        namespace: 'v1',
      });
      setKeys(Array.isArray(data) ? data : data.api_keys ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load API keys.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadKeys();
  }, []);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!name.trim() || creating) return;
    setCreating(true);
    setError('');
    setNewSecret('');
    try {
      const res = await apiRequest<{ api_key?: string; key?: string }>('/api-keys', {
        namespace: 'v1',
        method: 'POST',
        body: JSON.stringify({ name: name.trim() }),
      });
      setNewSecret(res.api_key ?? res.key ?? '');
      setName('');
      await loadKeys();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create API key.');
    } finally {
      setCreating(false);
    }
  }

  async function handleRevoke(id: number) {
    if (!window.confirm('Revoke this API key? This action cannot be undone.')) return;
    try {
      await apiRequest(`/api-keys/${id}`, { namespace: 'v1', method: 'DELETE' });
      await loadKeys();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to revoke API key.');
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Create API Key</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleCreate} className="flex flex-col gap-3 sm:flex-row">
            <Input
              placeholder="Key label (e.g. CI Scanner)"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
            <Button type="submit" isLoading={creating} className="shrink-0">
              Generate Key
            </Button>
          </form>
          {newSecret && (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs">
              <p className="font-semibold text-emerald-300">Copy your API key now (shown once):</p>
              <p className="mt-1 break-all font-mono text-slate-100">{newSecret}</p>
            </div>
          )}
        </CardContent>
      </Card>

      {loading ? (
        <Skeleton className="h-32 w-full" />
      ) : error ? (
        <ErrorState message={error} onRetry={loadKeys} />
      ) : keys.length === 0 ? (
        <EmptyState title="No API keys" description="Generate a key to integrate with SHA Core." />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Active API Keys</CardTitle>
          </CardHeader>
          <CardContent className="divide-y divide-border p-0">
            {keys.map((k) => (
              <div key={k.id} className="flex items-center justify-between px-5 py-3 text-sm">
                <div>
                  <p className="font-medium text-slate-200">{k.name ?? `Key #${k.id}`}</p>
                  <p className="font-mono text-xs text-slate-500">{k.key_prefix ?? 'sha_****'}</p>
                </div>
                <Button variant="danger" size="sm" onClick={() => handleRevoke(k.id)}>
                  Revoke
                </Button>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

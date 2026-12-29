import { FormEvent, useState } from 'react';
import { apiRequest } from '@/services/api/client';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { useAuth } from '@/hooks/useAuth';
import { Button, Card, CardContent, CardHeader, CardTitle, Input } from '@/components/ui';

export function SettingsPage() {
  const { user, refreshSession } = useAuth();
  const [username, setUsername] = useState(user?.username ?? '');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setMessage('');
    setError('');
    try {
      await apiRequest(API_ENDPOINTS.auth.profile, {
        method: 'PUT',
        body: JSON.stringify({ username: username.trim() }),
      });
      await refreshSession();
      setMessage('Profile updated.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Update failed.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="max-w-lg">
      <CardHeader>
        <CardTitle>Account Settings</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSave} className="space-y-4">
          <Input label="Email" value={user?.email ?? ''} disabled />
          <Input
            label="Username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
          />
          {message && <p className="text-xs text-emerald-400">{message}</p>}
          {error && <p role="alert" className="text-xs text-red-400">{error}</p>}
          <Button type="submit" isLoading={saving}>
            Save Profile
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

import { useCallback, useEffect, useState } from 'react';
import { apiRequest } from '@/services/api/client';
import { Button } from '@/components/ui';

interface NotificationItem {
  id: number | string;
  title?: string;
  message?: string;
  read?: boolean;
  created_at?: string;
}

export function NotificationsPopover() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [error, setError] = useState('');

  const fetchNotifications = useCallback(async () => {
    try {
      const data = await apiRequest<NotificationItem[] | { notifications?: NotificationItem[] }>(
        '/notifications',
        { namespace: 'v1', retries: 1 },
      );
      setItems(Array.isArray(data) ? data : data.notifications ?? []);
      setError('');
    } catch {
      setError('Notifications unavailable');
    }
  }, []);

  useEffect(() => {
    void fetchNotifications();
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') {
        void fetchNotifications();
      }
    }, 30000);
    return () => clearInterval(timer);
  }, [fetchNotifications]);

  const unreadCount = items.filter((n) => !n.read).length;

  return (
    <div className="relative">
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Notifications (${unreadCount} unread)`}
        onClick={() => setOpen((o) => !o)}
      >
        Alerts {unreadCount > 0 && <span className="rounded-full bg-sky-600 px-1.5 text-[10px]">{unreadCount}</span>}
      </Button>

      {open && (
        <div
          role="dialog"
          aria-label="Notifications"
          className="absolute right-0 z-50 mt-2 w-72 rounded-xl border border-border bg-surface p-3 shadow-lg"
        >
          <div className="mb-2 flex items-center justify-between border-b border-border pb-2">
            <span className="text-xs font-semibold text-slate-200">Notifications</span>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="text-xs text-slate-400 hover:text-white"
            >
              Close
            </button>
          </div>
          {error ? (
            <p className="text-xs text-slate-400">{error}</p>
          ) : items.length === 0 ? (
            <p className="text-xs text-slate-400">No notifications.</p>
          ) : (
            <ul className="max-h-60 space-y-2 overflow-y-auto">
              {items.slice(0, 10).map((n) => (
                <li key={n.id} className="rounded-lg bg-canvas p-2 text-xs">
                  <p className="font-medium text-slate-200">{n.title ?? 'Alert'}</p>
                  {n.message && <p className="mt-0.5 text-slate-400">{n.message}</p>}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

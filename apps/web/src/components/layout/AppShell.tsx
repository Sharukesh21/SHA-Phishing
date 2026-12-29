import { useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '@/hooks/useAuth';
import { Button } from '@/components/ui';
import { NotificationsPopover } from '@/features/notifications/NotificationsPopover';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/scanner', label: 'URL Scanner' },
  { to: '/email', label: 'Email Analyzer' },
  { to: '/history', label: 'Scan History' },
  { to: '/reports', label: 'Reports' },
  { to: '/alerts', label: 'Alerts' },
  { to: '/enterprise', label: 'Enterprise' },
  { to: '/api-keys', label: 'API Keys' },
  { to: '/settings', label: 'Settings' },
];

export function AppShell() {
  const { user, logout } = useAuth();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  const currentTitle =
    NAV_ITEMS.find((item) => location.pathname.startsWith(item.to))?.label ?? 'SHA Core';

  const navContent = (
    <nav aria-label="Main navigation" className="flex-1 space-y-1 px-3 py-4">
      {NAV_ITEMS.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          onClick={() => setMobileOpen(false)}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
              isActive
                ? 'bg-sky-500/15 text-sky-400'
                : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-100'
            }`
          }
        >
          <span className="truncate">{collapsed ? item.label.slice(0, 2) : item.label}</span>
        </NavLink>
      ))}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-canvas text-slate-100">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden flex-col border-r border-border bg-surface transition-all md:flex ${
          collapsed ? 'w-16' : 'w-60'
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-border px-4">
          {!collapsed && <span className="text-sm font-semibold tracking-wide">SHA Core</span>}
          <button
            type="button"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => setCollapsed((c) => !c)}
            className="rounded p-1 text-xs text-slate-400 hover:bg-slate-800 hover:text-slate-100"
          >
            {collapsed ? '→' : '←'}
          </button>
        </div>
        {navContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div
            className="fixed inset-0 bg-black/60"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 flex w-64 flex-col border-r border-border bg-surface">
            <div className="flex h-14 items-center justify-between border-b border-border px-4">
              <span className="text-sm font-semibold">SHA Core</span>
              <button
                type="button"
                aria-label="Close navigation"
                onClick={() => setMobileOpen(false)}
                className="rounded p-1 text-slate-400 hover:text-white"
              >
                ✕
              </button>
            </div>
            {navContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col">
        <header className="flex h-14 items-center justify-between border-b border-border bg-surface px-4 md:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Open navigation"
              onClick={() => setMobileOpen(true)}
              className="rounded p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white md:hidden"
            >
              ☰
            </button>
            <h1 className="text-sm font-semibold text-slate-100">{currentTitle}</h1>
          </div>
          <div className="flex items-center gap-3">
            <NotificationsPopover />
            <span className="hidden text-xs text-slate-400 sm:inline">
              {user?.email ?? 'Operator'}
            </span>
            <Button variant="ghost" size="sm" onClick={logout}>
              Sign out
            </Button>
          </div>
        </header>

        <main className="flex-1 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom';
import { useAuth } from '@/hooks/useAuth';
import { AppShell } from '@/components/layout/AppShell';
import { LoginPage } from '@/features/auth/LoginPage';
import { RegisterPage } from '@/features/auth/RegisterPage';
import { ForgotPasswordPage } from '@/features/auth/ForgotPasswordPage';
import { OnboardingBanner } from '@/features/dashboard/OnboardingBanner';

function ProtectedRoute() {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas text-sm text-slate-400">
        Verifying session...
      </div>
    );
  }

  return isAuthenticated ? (
    <Outlet />
  ) : (
    <Navigate to="/login" state={{ from: location }} replace />
  );
}

function PlaceholderPage({ title, showOnboarding = false }: { title: string; showOnboarding?: boolean }) {
  return (
    <div>
      {showOnboarding && <OnboardingBanner />}
      <div className="rounded-xl border border-border bg-surface p-6">
        <h2 className="text-lg font-semibold text-slate-100">{title}</h2>
        <p className="mt-1 text-sm text-slate-400">Ready for feature implementation.</p>
      </div>
    </div>
  );
}

export function AppRouter() {
  return (
    <Routes>
      {/* Public Auth Routes */}
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ForgotPasswordPage />} />
      <Route path="/unauthorized" element={<PlaceholderPage title="401 — Unauthorized" />} />

      {/* Protected Application Routes */}
      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/dashboard" element={<PlaceholderPage title="Security Dashboard" showOnboarding />} />
          <Route path="/scanner" element={<PlaceholderPage title="URL Scanner" />} />
          <Route path="/email" element={<PlaceholderPage title="Email Analyzer" />} />
          <Route path="/history" element={<PlaceholderPage title="Scan History" />} />
          <Route path="/reports" element={<PlaceholderPage title="Reports" />} />
          <Route path="/api-keys" element={<PlaceholderPage title="API Keys" />} />
          <Route path="/settings" element={<PlaceholderPage title="Settings" />} />
        </Route>
      </Route>

      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="*" element={<PlaceholderPage title="404 — Page Not Found" />} />
    </Routes>
  );
}

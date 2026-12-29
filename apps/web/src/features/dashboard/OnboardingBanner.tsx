import { useState } from 'react';
import { Button, Card, CardContent } from '@/components/ui';

const ONBOARDING_KEY = 'sha_onboarding_dismissed';

export function OnboardingBanner() {
  const [dismissed, setDismissed] = useState(() => localStorage.getItem(ONBOARDING_KEY) === 'true');

  if (dismissed) return null;

  function handleDismiss() {
    localStorage.setItem(ONBOARDING_KEY, 'true');
    setDismissed(true);
  }

  return (
    <Card className="mb-6 border-sky-500/30 bg-sky-500/5">
      <CardContent className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-sm font-semibold text-sky-300">Welcome to SHA Core</h2>
          <p className="mt-1 text-xs text-slate-400">
            Scan suspicious URLs or raw emails, inspect 0–100 risk scores, and review past incidents
            in Scan History.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={handleDismiss}>
          Dismiss
        </Button>
      </CardContent>
    </Card>
  );
}

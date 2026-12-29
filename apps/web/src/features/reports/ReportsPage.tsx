import { env } from '@/utils/env';
import { API_ENDPOINTS } from '@/services/api/endpoints';
import { Button, Card, CardContent, CardHeader, CardTitle } from '@/components/ui';

export function ReportsPage() {
  function handleExportCsv() {
    window.open(`${env.apiBaseUrl}${API_ENDPOINTS.reports.csv}`, '_blank', 'noopener,noreferrer');
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Reports & Export</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-sm text-slate-400">
          Export your organization&apos;s scan history as a CSV report from the live backend.
        </p>
        <Button onClick={handleExportCsv}>Download CSV Report</Button>
      </CardContent>
    </Card>
  );
}

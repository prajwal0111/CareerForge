import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "../lib/api";
import { Badge, Card, ErrorAlert, LoadingState } from "../components/ui";

export function AdminPage() {
  const overview = useQuery({
    queryKey: ["admin-overview"],
    queryFn: () =>
      apiRequest<{
        system: { environment: string; ai_provider: string; sandbox_enabled: boolean; daily_token_budget: number };
        metrics: Record<string, number>;
      }>("/admin/overview"),
  });
  const logs = useQuery({
    queryKey: ["admin-audit"],
    queryFn: () =>
      apiRequest<{ logs: { id: number; action: string; outcome: string; ip_address: string; created_at: string }[] }>("/admin/audit-logs"),
  });

  if (overview.isLoading) return <LoadingState label="Loading admin console..." />;
  if (overview.error || !overview.data) {
    return <ErrorAlert message="Administrator access is required to view this page." />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Admin Operations Console</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Protected by server-side RBAC. Environment: {overview.data.system.environment}
          </p>
        </div>
        <div className="flex gap-2">
          <Badge variant="info">AI: {overview.data.system.ai_provider}</Badge>
          <Badge variant={overview.data.system.sandbox_enabled ? "warning" : "success"}>
            Sandbox: {overview.data.system.sandbox_enabled ? "Enabled" : "Disabled (Safe)"}
          </Badge>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {Object.entries(overview.data.metrics).map(([k, v]) => (
          <Card key={k}>
            <p className="text-xs font-medium uppercase text-slate-500">{k.replace(/_/g, " ")}</p>
            <p className="mt-1.5 text-2xl font-bold">{v}</p>
          </Card>
        ))}
      </div>

      <Card>
        <h2 className="mb-3 text-base font-semibold">Recent Security Audit Events</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs" aria-label="Security audit logs">
            <thead className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800">
              <tr>
                <th scope="col" className="py-2 pr-4">Action</th>
                <th scope="col" className="py-2 pr-4">Outcome</th>
                <th scope="col" className="py-2 pr-4">IP</th>
                <th scope="col" className="py-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {(logs.data?.logs ?? []).map((log) => (
                <tr key={log.id}>
                  <td className="py-2 pr-4 font-mono">{log.action}</td>
                  <td className="py-2 pr-4">{log.outcome}</td>
                  <td className="py-2 pr-4">{log.ip_address}</td>
                  <td className="py-2 text-slate-500">{new Date(log.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

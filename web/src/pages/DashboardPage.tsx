import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "../lib/api";
import { Badge, Card, EmptyState, ErrorAlert, LoadingState, ProgressBar } from "../components/ui";

interface DashboardOverview {
  placement_readiness: number;
  summary: {
    latest_skill_score: number;
    skill_reports_count: number;
    latest_ats_estimate: number;
    resume_analyses_count: number;
    avg_interview_score: number;
    interviews_count: number;
    coding_solved_count: number;
    coding_attempts_count: number;
    roadmap_completion: number;
    saved_jobs_count: number;
    applications_count: number;
  };
  skill_trend: { date: string; score: number; career: string }[];
  next_steps: { title: string; href: string }[];
}

export function DashboardPage() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: () => apiRequest<DashboardOverview>("/dashboard/overview"),
  });

  if (isLoading) return <LoadingState label="Loading placement dashboard..." />;
  if (error || !data) {
    return <ErrorAlert message={error instanceof Error ? error.message : "Failed to load dashboard."} onRetry={() => void refetch()} />;
  }

  const s = data.summary;
  const stats = [
    { label: "Skill Readiness", value: `${s.latest_skill_score}%`, sub: `${s.skill_reports_count} reports` },
    { label: "Resume ATS Estimate", value: `${s.latest_ats_estimate}%`, sub: `${s.resume_analyses_count} analyses` },
    { label: "Mock Interviews", value: `${s.avg_interview_score}%`, sub: `${s.interviews_count} sessions` },
    { label: "Coding Solved", value: String(s.coding_solved_count), sub: `${s.coding_attempts_count} attempts` },
    { label: "Roadmap Done", value: `${s.roadmap_completion}%`, sub: "Active plan" },
    { label: "Jobs Tracked", value: String(s.applications_count), sub: `${s.saved_jobs_count} bookmarked` },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">Placement Readiness Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            All metrics are computed strictly from your recorded CareerForge activity.
          </p>
        </div>
        <Badge variant="info">Overall Readiness: {data.placement_readiness}%</Badge>
      </div>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm font-medium text-slate-700 dark:text-slate-300">Overall Placement Readiness</p>
          <span className="text-lg font-bold text-blue-600 dark:text-blue-400">{data.placement_readiness}%</span>
        </div>
        <div className="mt-3">
          <ProgressBar value={data.placement_readiness} label="Overall placement readiness" />
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {stats.map((item) => (
          <Card key={item.label}>
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">{item.label}</p>
            <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">{item.value}</p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{item.sub}</p>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <h2 className="mb-4 text-base font-semibold text-slate-900 dark:text-white">Skill Readiness Trend</h2>
          {data.skill_trend.length === 0 ? (
            <EmptyState title="No assessments yet" description="Run a Skill Gap Analysis to start tracking your progress over time." />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.skill_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.25} />
                  <XAxis dataKey="date" fontSize={12} />
                  <YAxis domain={[0, 100]} fontSize={12} />
                  <Tooltip />
                  <Line type="monotone" dataKey="score" stroke="#2563eb" strokeWidth={2.5} dot={{ r: 4 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card>
          <h2 className="mb-4 text-base font-semibold text-slate-900 dark:text-white">Recommended Next Steps</h2>
          <ul className="space-y-2.5">
            {data.next_steps.map((step) => (
              <li key={step.title}>
                <Link
                  to={step.href}
                  className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  <span>{step.title}</span>
                  <ArrowRight className="h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}

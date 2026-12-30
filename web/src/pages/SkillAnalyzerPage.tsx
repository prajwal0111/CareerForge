import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, ApiError } from "../lib/api";
import { Badge, Card, EmptyState, ErrorAlert, LoadingState, ProgressBar } from "../components/ui";

interface Career {
  id: number;
  title: string;
  description: string;
  required_skills: { name: string; priority: number }[];
}

interface SkillReport {
  id: number;
  career: string;
  readiness_score: number;
  matching_skills: string[];
  missing_skills: string[];
  extra_skills: string[];
  priority_recommendations: { skill: string; priority: string; reason: string }[];
  ai_explanation?: string | null;
  created_at: string;
}

export function SkillAnalyzerPage() {
  const qc = useQueryClient();
  const [career, setCareer] = useState("Software Developer");
  const [skillsInput, setSkillsInput] = useState("python, git, sql");
  const [latest, setLatest] = useState<SkillReport | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const careersQuery = useQuery({
    queryKey: ["careers"],
    queryFn: () => apiRequest<{ careers: Career[] }>("/skills/careers"),
  });
  const reportsQuery = useQuery({
    queryKey: ["skill-reports"],
    queryFn: () => apiRequest<{ reports: SkillReport[] }>("/skills/reports"),
  });

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const skills = skillsInput.split(",").map((s) => s.trim()).filter(Boolean);
      const res = await apiRequest<SkillReport>("/skills/analyze", {
        method: "POST",
        body: JSON.stringify({ career, skills, use_ai: true }),
      });
      setLatest(res);
      void qc.invalidateQueries({ queryKey: ["skill-reports"] });
      void qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not run analysis.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Skill Gap Analysis</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Compare your current skills against live career requirements with weighted readiness scoring and alias matching.
        </p>
      </div>

      {error && <ErrorAlert message={error} />}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-4 text-base font-semibold">Run Assessment</h2>
          <form onSubmit={onSubmit} className="space-y-4">
            <div>
              <label htmlFor="sg-career" className="mb-1 block text-sm font-medium">Target Career</label>
              <select
                id="sg-career"
                value={career}
                onChange={(e) => setCareer(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                {(careersQuery.data?.careers ?? []).map((c) => (
                  <option key={c.id} value={c.title}>{c.title}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="sg-skills" className="mb-1 block text-sm font-medium">Current Skills (comma-separated)</label>
              <textarea
                id="sg-skills"
                rows={4}
                required
                value={skillsInput}
                onChange={(e) => setSkillsInput(e.target.value)}
                placeholder="python, sql, git, ml, react"
                className="w-full rounded-lg border border-slate-300 bg-white p-3 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {busy ? "Analyzing..." : "Analyze Skills"}
            </button>
          </form>
        </Card>

        <Card>
          <h2 className="mb-4 text-base font-semibold">Latest Result</h2>
          {!latest ? (
            <EmptyState title="Select a career & run analysis" description="Your deterministic readiness score and priority recommendations will appear here." />
          ) : (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <span className="font-medium">{latest.career}</span>
                <Badge variant={latest.readiness_score >= 70 ? "success" : "warning"}>{latest.readiness_score}% Ready</Badge>
              </div>
              <ProgressBar value={latest.readiness_score} label="Skill readiness score" />
              <div>
                <h3 className="text-xs font-semibold uppercase text-slate-500">Matching Skills</h3>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {latest.matching_skills.map((s) => <Badge key={s} variant="success">{s}</Badge>)}
                </div>
              </div>
              <div>
                <h3 className="text-xs font-semibold uppercase text-slate-500">Priority Missing Skills</h3>
                <ul className="mt-1.5 space-y-1.5 text-sm">
                  {latest.priority_recommendations.map((rec) => (
                    <li key={rec.skill} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-1.5 dark:border-slate-800">
                      <span className="font-medium capitalize">{rec.skill}</span>
                      <Badge variant={rec.priority === "core" ? "danger" : "warning"}>{rec.priority}</Badge>
                    </li>
                  ))}
                </ul>
              </div>
              {latest.ai_explanation && (
                <p className="rounded-lg bg-slate-100 p-3 text-xs text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  {latest.ai_explanation}
                </p>
              )}
            </div>
          )}
        </Card>
      </div>

      <Card>
        <h2 className="mb-3 text-base font-semibold">Assessment History</h2>
        {reportsQuery.isLoading ? (
          <LoadingState />
        ) : !reportsQuery.data?.reports.length ? (
          <EmptyState title="No saved reports yet" description="Run your first assessment above." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm" aria-label="Skill assessment history">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th scope="col" className="py-2 pr-4">Career</th>
                  <th scope="col" className="py-2 pr-4">Score</th>
                  <th scope="col" className="py-2 pr-4">Missing</th>
                  <th scope="col" className="py-2">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {reportsQuery.data.reports.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2.5 pr-4 font-medium">{r.career}</td>
                    <td className="py-2.5 pr-4">{r.readiness_score}%</td>
                    <td className="py-2.5 pr-4 text-xs text-slate-500">{r.missing_skills.join(", ") || "None"}</td>
                    <td className="py-2.5 text-xs text-slate-500">{new Date(r.created_at).toLocaleDateString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

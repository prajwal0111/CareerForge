import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, ApiError } from "../lib/api";
import { Badge, Card, EmptyState, ErrorAlert, LoadingState, ProgressBar } from "../components/ui";

interface Milestone {
  id: number;
  phase: string;
  week_number: number;
  skill_name: string;
  title: string;
  prerequisites: string[];
  tasks: string[];
  practical_project: string;
  estimated_hours: number;
  completed: boolean;
}

interface Roadmap {
  id: number;
  title: string;
  target_career: string;
  weekly_hours: number;
  timeline_weeks: number;
  progress_percent: number;
  milestones: Milestone[];
}

export function RoadmapPage() {
  const qc = useQueryClient();
  const [career, setCareer] = useState("Software Developer");
  const [weeklyHours, setWeeklyHours] = useState(8);
  const [weeks, setWeeks] = useState(8);
  const [level, setLevel] = useState("beginner");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const careersQuery = useQuery({
    queryKey: ["careers"],
    queryFn: () => apiRequest<{ careers: { title: string }[] }>("/skills/careers"),
  });
  const roadmapsQuery = useQuery({
    queryKey: ["roadmaps"],
    queryFn: () => apiRequest<{ roadmaps: Roadmap[] }>("/roadmaps"),
  });

  const onGenerate = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await apiRequest("/roadmaps/generate", {
        method: "POST",
        body: JSON.stringify({ target_career: career, weekly_hours: weeklyHours, timeline_weeks: weeks, experience_level: level }),
      });
      void qc.invalidateQueries({ queryKey: ["roadmaps"] });
      void qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to generate roadmap.");
    } finally {
      setBusy(false);
    }
  };

  const toggle = async (roadmapId: number, milestoneId: number, completed: boolean) => {
    await apiRequest(`/roadmaps/${roadmapId}/milestones/${milestoneId}?completed=${completed}`, { method: "PATCH" });
    void qc.invalidateQueries({ queryKey: ["roadmaps"] });
    void qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
  };

  const active = roadmapsQuery.data?.roadmaps[0];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Personalized Learning Roadmap</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Tailored to your target career, study hours, experience level, and placement timeline.
        </p>
      </div>

      {error && <ErrorAlert message={error} />}

      <Card>
        <form onSubmit={onGenerate} className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label htmlFor="rm-career" className="mb-1 block text-xs font-medium">Target Career</label>
            <select id="rm-career" value={career} onChange={(e) => setCareer(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950">
              {(careersQuery.data?.careers ?? [{ title: "Software Developer" }]).map((c) => <option key={c.title} value={c.title}>{c.title}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="rm-hours" className="mb-1 block text-xs font-medium">Hours / week</label>
            <input id="rm-hours" type="number" min={2} max={60} value={weeklyHours} onChange={(e) => setWeeklyHours(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
          <div>
            <label htmlFor="rm-weeks" className="mb-1 block text-xs font-medium">Timeline (weeks)</label>
            <input id="rm-weeks" type="number" min={2} max={52} value={weeks} onChange={(e) => setWeeks(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
          <div>
            <label htmlFor="rm-level" className="mb-1 block text-xs font-medium">Level</label>
            <select id="rm-level" value={level} onChange={(e) => setLevel(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950">
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
            </select>
          </div>
          <div className="flex items-end">
            <button type="submit" disabled={busy} className="w-full rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60">
              {busy ? "Generating..." : "Generate Plan"}
            </button>
          </div>
        </form>
      </Card>

      {roadmapsQuery.isLoading ? (
        <LoadingState />
      ) : !active ? (
        <EmptyState title="No roadmap generated yet" description="Choose your career and timeline above to create a milestone-by-milestone study plan." />
      ) : (
        <div className="space-y-4">
          <Card>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-semibold">{active.title}</h2>
              <Badge variant="info">{active.progress_percent}% complete</Badge>
            </div>
            <div className="mt-3"><ProgressBar value={active.progress_percent} label="Roadmap completion" /></div>
          </Card>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {active.milestones.map((m) => (
              <Card key={m.id} className={m.completed ? "border-emerald-300 dark:border-emerald-900" : ""}>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-medium text-blue-600 dark:text-blue-400">Week {m.week_number} • {m.phase}</p>
                    <h3 className="mt-1 font-semibold">{m.title}</h3>
                  </div>
                  <label className="flex items-center gap-1.5 text-xs font-medium">
                    <input type="checkbox" checked={m.completed} onChange={(e) => void toggle(active.id, m.id, e.target.checked)} />
                    Done
                  </label>
                </div>
                {m.prerequisites.length > 0 && (
                  <p className="mt-2 text-xs text-slate-500">Prerequisites: {m.prerequisites.join(", ")}</p>
                )}
                <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-slate-700 dark:text-slate-300">
                  {m.tasks.map((t) => <li key={t}>{t}</li>)}
                </ul>
                <p className="mt-2.5 rounded-lg bg-slate-100 p-2 text-xs dark:bg-slate-800">
                  <strong>Mini-project:</strong> {m.practical_project}
                </p>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

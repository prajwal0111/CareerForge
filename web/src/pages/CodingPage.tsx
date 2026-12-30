import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import { apiRequest, ApiError } from "../lib/api";
import { Badge, Card, EmptyState, ErrorAlert, LoadingState } from "../components/ui";

interface Problem {
  id: number;
  title: string;
  difficulty: string;
  topic: string;
  prompt: string;
  starter_code: string;
  hint: string;
  solved: boolean;
  explanation: string | null;
}

export function CodingPage() {
  const qc = useQueryClient();
  const [difficulty, setDifficulty] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [answer, setAnswer] = useState("");
  const [showHint, setShowHint] = useState(false);
  const [result, setResult] = useState<{ passed: boolean; feedback: string } | null>(null);
  const [error, setError] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["coding-problems", difficulty],
    queryFn: () =>
      apiRequest<{ sandbox_enabled: boolean; execution_notice: string; problems: Problem[] }>(
        `/coding/problems${difficulty ? `?difficulty=${difficulty}` : ""}`
      ),
  });

  const problems = data?.problems ?? [];
  const current = problems.find((p) => p.id === selectedId) ?? problems[0];

  const onSubmit = async () => {
    if (!current) return;
    setError("");
    setResult(null);
    try {
      const res = await apiRequest<{ passed: boolean; feedback: string }>(`/coding/problems/${current.id}/submit`, {
        method: "POST",
        body: JSON.stringify({ answer, mode: "output_trace", language: "python" }),
      });
      setResult(res);
      void qc.invalidateQueries({ queryKey: ["coding-problems"] });
      void qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Submission failed.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Coding Practice</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Sharpen Python output-tracing and DSA fundamentals safely.
        </p>
      </div>

      {data && (
        <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{data.execution_notice}</span>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {["", "easy", "medium", "hard"].map((d) => (
          <button
            key={d || "all"}
            type="button"
            onClick={() => {
              setDifficulty(d);
              setResult(null);
              setShowHint(false);
            }}
            className={`rounded-full px-3 py-1 text-xs font-medium capitalize ${
              difficulty === d
                ? "bg-blue-600 text-white"
                : "border border-slate-300 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            {d || "All levels"}
          </button>
        ))}
      </div>

      {error && <ErrorAlert message={error} />}

      {isLoading ? (
        <LoadingState />
      ) : !current ? (
        <EmptyState title="No problems match this filter" description="Try selecting another difficulty level." />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card className="space-y-1.5 p-3">
            {problems.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  setSelectedId(p.id);
                  setAnswer("");
                  setResult(null);
                  setShowHint(false);
                }}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm ${
                  current.id === p.id
                    ? "bg-blue-50 text-blue-700 dark:bg-blue-950/70 dark:text-blue-300"
                    : "hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                <span className="truncate font-medium">{p.title}</span>
                <Badge variant={p.solved ? "success" : "default"}>{p.solved ? "Solved" : p.difficulty}</Badge>
              </button>
            ))}
          </Card>

          <Card className="space-y-4 lg:col-span-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-semibold">{current.title}</h2>
              <div className="flex gap-2">
                <Badge>{current.topic}</Badge>
                <Badge variant={current.difficulty === "easy" ? "success" : current.difficulty === "medium" ? "warning" : "danger"}>
                  {current.difficulty}
                </Badge>
              </div>
            </div>
            <p className="text-sm text-slate-600 dark:text-slate-300">{current.prompt}</p>
            <pre className="overflow-x-auto rounded-lg bg-slate-900 p-4 font-mono text-xs text-slate-100">
              <code>{current.starter_code}</code>
            </pre>

            <div>
              <label htmlFor="code-answer" className="mb-1 block text-sm font-medium">Expected Output</label>
              <input
                id="code-answer"
                type="text"
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
                placeholder="Type the exact output..."
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 font-mono text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={() => void onSubmit()} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700">
                Check Output
              </button>
              <button type="button" onClick={() => setShowHint((h) => !h)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium dark:border-slate-700">
                {showHint ? "Hide Hint" : "Show Hint"}
              </button>
            </div>

            {showHint && <p className="rounded-lg bg-slate-100 p-3 text-xs dark:bg-slate-800"><strong>Hint:</strong> {current.hint}</p>}
            {result && (
              <div
                role="status"
                className={`rounded-lg p-3 text-sm ${
                  result.passed
                    ? "border border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200"
                    : "border border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-900 dark:bg-amber-950/60 dark:text-amber-200"
                }`}
              >
                {result.feedback}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}

import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Play, RotateCcw, ShieldCheck } from "lucide-react";
import { apiRequest, ApiError } from "../lib/api";
import { runPythonInBrowser, type BrowserRunResult } from "../lib/pyodide";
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
  const [code, setCode] = useState("");
  const [answer, setAnswer] = useState("");
  const [showHint, setShowHint] = useState(false);
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState<BrowserRunResult | null>(null);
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

  useEffect(() => {
    if (current) {
      setCode(current.starter_code);
    }
  }, [current?.id]);

  const onRunInBrowser = async () => {
    if (!code.trim()) return;
    setError("");
    setRunning(true);
    setRunResult(null);
    try {
      const res = await runPythonInBrowser(code);
      setRunResult(res);
      if (!res.stderr && res.stdout) {
        setAnswer(res.stdout);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not run Python in browser.");
    } finally {
      setRunning(false);
    }
  };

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
          Edit and run Python safely inside your browser, or trace output manually to verify answers.
        </p>
      </div>

      <div className="flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <span>
          <strong>In-browser Python Sandbox (WebAssembly) enabled:</strong> Code executes locally inside your own browser via Pyodide — never on the API server.
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {["", "easy", "medium", "hard"].map((d) => (
          <button
            key={d || "all"}
            type="button"
            aria-pressed={difficulty === d}
            onClick={() => {
              setDifficulty(d);
              setResult(null);
              setRunResult(null);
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
                aria-current={current.id === p.id ? "true" : undefined}
                onClick={() => {
                  setSelectedId(p.id);
                  setCode(p.starter_code);
                  setAnswer("");
                  setResult(null);
                  setRunResult(null);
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

            <div>
              <div className="mb-1 flex items-center justify-between">
                <label htmlFor="code-editor" className="text-sm font-medium">Python Editor (Runs in Browser)</label>
                <button
                  type="button"
                  onClick={() => {
                    setCode(current.starter_code);
                    setRunResult(null);
                  }}
                  className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
                >
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" /> Reset
                </button>
              </div>
              <textarea
                id="code-editor"
                rows={7}
                spellCheck={false}
                value={code}
                onChange={(e) => setCode(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-100 dark:border-slate-700"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={running}
                onClick={() => void onRunInBrowser()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
              >
                {running ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Play className="h-4 w-4" aria-hidden="true" />}
                {running ? "Running Python..." : "Run in Browser"}
              </button>
              <button type="button" onClick={() => setShowHint((h) => !h)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium dark:border-slate-700">
                {showHint ? "Hide Hint" : "Show Hint"}
              </button>
            </div>

            {runResult && (
              <div role="status" className="space-y-1.5 rounded-lg border border-slate-200 bg-slate-950 p-3 font-mono text-xs text-slate-100 dark:border-slate-700">
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span>Browser Console Output</span>
                  <span>{runResult.runtimeMs} ms</span>
                </div>
                {runResult.stdout && <pre className="whitespace-pre-wrap text-emerald-400">{runResult.stdout}</pre>}
                {runResult.stderr && <pre className="whitespace-pre-wrap text-rose-400">{runResult.stderr}</pre>}
                {!runResult.stdout && !runResult.stderr && <p className="text-slate-400">(no output)</p>}
              </div>
            )}

            <div>
              <label htmlFor="code-answer" className="mb-1 block text-sm font-medium">Expected Output</label>
              <input
                id="code-answer"
                type="text"
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
                placeholder="Click Run in Browser or type the exact output..."
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 font-mono text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>

            <button type="button" onClick={() => void onSubmit()} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700">
              Check Output
            </button>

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

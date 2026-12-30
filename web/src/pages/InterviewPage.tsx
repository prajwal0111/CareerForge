import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, ApiError } from "../lib/api";
import { Badge, Card, EmptyState, ErrorAlert, LoadingState } from "../components/ui";

interface Answer {
  id: number;
  question: string;
  follow_up_question: string | null;
  answer_text: string;
  score: number | null;
  criteria_breakdown: Record<string, number>;
  communication_feedback: string;
  model_answer: string | null;
  improvement_tips: string[];
  ai_provider_used: string;
  submitted_at: string | null;
}

interface Session {
  id: number;
  interview_type: string;
  difficulty: string;
  target_role: string;
  status: string;
  overall_score: number | null;
  created_at: string;
  answers: Answer[];
}

export function InterviewPage() {
  const qc = useQueryClient();
  const [type, setType] = useState("technical");
  const [difficulty, setDifficulty] = useState("medium");
  const [role, setRole] = useState("Software Developer");
  const [drafts, setDrafts] = useState<Record<number, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["interviews"],
    queryFn: () => apiRequest<{ sessions: Session[] }>("/interviews/sessions"),
  });

  const start = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await apiRequest("/interviews/sessions", {
        method: "POST",
        body: JSON.stringify({ interview_type: type, difficulty, target_role: role }),
      });
      void qc.invalidateQueries({ queryKey: ["interviews"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start interview.");
    } finally {
      setBusy(false);
    }
  };

  const submitAnswer = async (sessionId: number, answerId: number) => {
    const text = (drafts[answerId] ?? "").trim();
    if (text.length < 5) {
      setError("Please enter at least 5 characters before submitting.");
      return;
    }
    setError("");
    setBusy(true);
    try {
      await apiRequest(`/interviews/sessions/${sessionId}/answers/${answerId}`, {
        method: "POST",
        body: JSON.stringify({ answer_text: text, use_ai: true }),
      });
      void qc.invalidateQueries({ queryKey: ["interviews"] });
      void qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Submission failed.");
    } finally {
      setBusy(false);
    }
  };

  const active = data?.sessions[0];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">AI Mock Interview (Text-First)</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Practice HR, technical, behavioral, and role-specific questions with transparent rubric evaluation and model answers.
        </p>
      </div>

      {error && <ErrorAlert message={error} />}

      <Card>
        <form onSubmit={start} className="grid grid-cols-1 gap-4 sm:grid-cols-4">
          <div>
            <label htmlFor="iv-type" className="mb-1 block text-xs font-medium">Type</label>
            <select id="iv-type" value={type} onChange={(e) => setType(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950">
              <option value="technical">Technical</option>
              <option value="hr">HR</option>
              <option value="behavioral">Behavioral</option>
              <option value="role_specific">Role-Specific</option>
            </select>
          </div>
          <div>
            <label htmlFor="iv-diff" className="mb-1 block text-xs font-medium">Difficulty</label>
            <select id="iv-diff" value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950">
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>
          <div>
            <label htmlFor="iv-role" className="mb-1 block text-xs font-medium">Target Role</label>
            <input id="iv-role" value={role} onChange={(e) => setRole(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950" />
          </div>
          <div className="flex items-end">
            <button type="submit" disabled={busy} className="w-full rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60">
              Start Session
            </button>
          </div>
        </form>
      </Card>

      {isLoading ? (
        <LoadingState />
      ) : !active ? (
        <EmptyState title="No mock interviews yet" description="Choose a track and start your first text-based mock interview." />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold capitalize">
              {active.interview_type.replace("_", " ")} Interview — {active.target_role}
            </h2>
            <div className="flex items-center gap-2">
              <Badge>{active.difficulty}</Badge>
              {active.overall_score !== null && <Badge variant="info">Score: {active.overall_score}%</Badge>}
            </div>
          </div>

          {active.answers.map((ans, idx) => (
            <Card key={ans.id} className="space-y-3">
              <p className="text-sm font-semibold">Q{idx + 1}: {ans.question}</p>
              {ans.follow_up_question && (
                <p className="text-xs text-slate-500">Follow-up to consider: {ans.follow_up_question}</p>
              )}
              <textarea
                id={`ans-${ans.id}`}
                aria-label={`Answer for question ${idx + 1}`}
                rows={4}
                value={drafts[ans.id] ?? ans.answer_text}
                onChange={(e) => setDrafts((prev) => ({ ...prev, [ans.id]: e.target.value }))}
                placeholder="Write a structured response (STAR method or step-by-step reasoning)..."
                className="w-full rounded-lg border border-slate-300 bg-white p-3 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="button"
                disabled={busy}
                onClick={() => void submitAnswer(active.id, ans.id)}
                className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
              >
                Evaluate Answer
              </button>

              {ans.submitted_at && (
                <div className="space-y-2 rounded-lg bg-slate-100 p-3.5 text-sm dark:bg-slate-800">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={Number(ans.score) >= 70 ? "success" : "warning"}>Score: {ans.score}%</Badge>
                    <span className="text-xs text-slate-500">Evaluator: {ans.ai_provider_used}</span>
                  </div>
                  <p className="text-xs text-slate-700 dark:text-slate-300">{ans.communication_feedback}</p>
                  {ans.improvement_tips.length > 0 && (
                    <ul className="list-disc pl-5 text-xs text-slate-700 dark:text-slate-300">
                      {ans.improvement_tips.map((t) => <li key={t}>{t}</li>)}
                    </ul>
                  )}
                  {ans.model_answer && (
                    <p className="border-t border-slate-200 pt-2 text-xs dark:border-slate-700">
                      <strong>Sample strong answer:</strong> {ans.model_answer}
                    </p>
                  )}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

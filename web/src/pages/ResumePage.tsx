import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Trash2, Upload } from "lucide-react";
import { apiRequest, ApiError, getApiBase } from "../lib/api";
import { Badge, Card, EmptyState, ErrorAlert, LoadingState, ProgressBar } from "../components/ui";

interface ResumeListResponse {
  resumes: { id: number; filename: string; size_bytes: number; detected_sections: string[]; extracted_skills: string[]; created_at: string }[];
  analyses: {
    id: number;
    target_career: string;
    ats_score_estimate: number;
    matched_keywords: string[];
    missing_skills: string[];
    suggestions: string[];
    formatting_feedback: string[];
    ai_summary: string | null;
    ai_provider_used: string;
    disclaimer: string;
    created_at: string;
  }[];
}

export function ResumePage() {
  const qc = useQueryClient();
  const [career, setCareer] = useState("Software Developer");
  const [resumeText, setResumeText] = useState("");
  const [jd, setJd] = useState("");
  const [useAi, setUseAi] = useState(false);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["resumes"],
    queryFn: () => apiRequest<ResumeListResponse>("/resumes"),
  });
  const careersQuery = useQuery({
    queryKey: ["careers"],
    queryFn: () => apiRequest<{ careers: { title: string }[] }>("/skills/careers"),
  });

  const onUpload = async (file: File | null) => {
    if (!file) return;
    setError("");
    setStatus("");
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("target_career", career);
      const res = await apiRequest<{ resume: { extracted_text: string; filename: string } }>("/resumes/upload", {
        method: "POST",
        body: fd,
      });
      setResumeText(res.resume.extracted_text);
      setStatus(`Uploaded and extracted text from ${res.resume.filename} (stored privately).`);
      void qc.invalidateQueries({ queryKey: ["resumes"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  };

  const onAnalyze = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setStatus("");
    setBusy(true);
    try {
      await apiRequest("/resumes/analyze", {
        method: "POST",
        body: JSON.stringify({
          resume_text: resumeText,
          target_career: career,
          job_description: jd,
          use_ai: useAi,
        }),
      });
      setStatus("Analysis saved to your history.");
      void qc.invalidateQueries({ queryKey: ["resumes"] });
      void qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Analysis failed.");
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (id: number) => {
    await apiRequest(`/resumes/${id}`, { method: "DELETE" });
    void qc.invalidateQueries({ queryKey: ["resumes"] });
  };

  const latest = data?.analyses[0];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">AI Resume Analyzer</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Upload PDF or DOCX resumes securely (private storage, validated magic bytes). ATS scores are estimates only — not official employer scores.
        </p>
      </div>

      {error && <ErrorAlert message={error} onRetry={() => void refetch()} />}
      {status && (
        <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200">
          {status}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-4 text-base font-semibold text-slate-900 dark:text-white">Upload &amp; Analyze</h2>
          <form onSubmit={onAnalyze} className="space-y-4">
            <div>
              <label htmlFor="res-career" className="mb-1 block text-sm font-medium">Target Career</label>
              <select
                id="res-career"
                value={career}
                onChange={(e) => setCareer(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                {(careersQuery.data?.careers ?? [{ title: "Software Developer" }]).map((c) => (
                  <option key={c.title} value={c.title}>{c.title}</option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="res-file" className="mb-1 block text-sm font-medium">Upload Resume (.pdf or .docx, max 5 MB)</label>
              <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 p-4 text-sm text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800">
                <Upload className="h-4 w-4" aria-hidden="true" />
                <span>Choose PDF or DOCX file</span>
                <input
                  id="res-file"
                  type="file"
                  accept=".pdf,.docx"
                  className="sr-only"
                  onChange={(e) => void onUpload(e.target.files?.[0] ?? null)}
                />
              </label>
            </div>

            <div>
              <label htmlFor="res-text" className="mb-1 block text-sm font-medium">Resume Text</label>
              <textarea
                id="res-text"
                rows={6}
                required
                minLength={20}
                value={resumeText}
                onChange={(e) => setResumeText(e.target.value)}
                placeholder="Upload a file above or paste your resume text here..."
                className="w-full rounded-lg border border-slate-300 bg-white p-3 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>

            <div>
              <label htmlFor="res-jd" className="mb-1 block text-sm font-medium">Job Description (optional)</label>
              <textarea
                id="res-jd"
                rows={3}
                value={jd}
                onChange={(e) => setJd(e.target.value)}
                placeholder="Paste a job description to compare required keywords..."
                className="w-full rounded-lg border border-slate-300 bg-white p-3 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>

            <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-400">
              <input type="checkbox" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} className="mt-0.5" />
              <span>Request optional AI coaching notes (requires AI consent in Settings when using an external provider).</span>
            </label>

            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {busy ? "Analyzing..." : "Analyze Resume"}
            </button>
          </form>
        </Card>

        <Card>
          <h2 className="mb-4 text-base font-semibold text-slate-900 dark:text-white">Latest Analysis</h2>
          {isLoading ? (
            <LoadingState />
          ) : !latest ? (
            <EmptyState title="No resume analysis yet" description="Upload or paste your resume on the left to see keyword matching and an estimated ATS score." />
          ) : (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium">{latest.target_career}</span>
                <Badge variant={latest.ats_score_estimate >= 70 ? "success" : "warning"}>
                  Estimated ATS: {latest.ats_score_estimate}%
                </Badge>
              </div>
              <ProgressBar value={latest.ats_score_estimate} label="Estimated ATS score" />
              <p className="text-xs italic text-slate-500 dark:text-slate-400">{latest.disclaimer}</p>

              <div>
                <h3 className="text-xs font-semibold uppercase text-slate-500">Matched Keywords</h3>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {latest.matched_keywords.length ? latest.matched_keywords.map((k) => <Badge key={k} variant="success">{k}</Badge>) : <span className="text-xs text-slate-500">None yet</span>}
                </div>
              </div>
              <div>
                <h3 className="text-xs font-semibold uppercase text-slate-500">Missing Skills</h3>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {latest.missing_skills.length ? latest.missing_skills.map((k) => <Badge key={k} variant="danger">{k}</Badge>) : <Badge variant="success">All matched!</Badge>}
                </div>
              </div>
              <div>
                <h3 className="text-xs font-semibold uppercase text-slate-500">Suggestions</h3>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700 dark:text-slate-300">
                  {[...latest.suggestions, ...latest.formatting_feedback].map((s) => <li key={s}>{s}</li>)}
                </ul>
              </div>
              {latest.ai_summary && (
                <div className="rounded-lg bg-slate-100 p-3 text-sm dark:bg-slate-800">
                  <p className="mb-1 text-xs font-semibold text-slate-500">AI Feedback ({latest.ai_provider_used})</p>
                  <p>{latest.ai_summary}</p>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>

      {data && data.resumes.length > 0 && (
        <Card>
          <h2 className="mb-3 text-base font-semibold">Saved Private Resumes</h2>
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {data.resumes.map((r) => (
              <div key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
                <div>
                  <p className="font-medium text-slate-900 dark:text-white">{r.filename}</p>
                  <p className="text-xs text-slate-500">{Math.round(r.size_bytes / 1024)} KB • Sections: {r.detected_sections.join(", ") || "none detected"}</p>
                </div>
                <div className="flex items-center gap-2">
                  <a
                    href={`${getApiBase()}/resumes/${r.id}/download`}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    <Download className="h-3.5 w-3.5" aria-hidden="true" /> Download
                  </a>
                  <button
                    type="button"
                    onClick={() => void onDelete(r.id)}
                    aria-label={`Delete ${r.filename}`}
                    className="inline-flex items-center gap-1 rounded-md border border-rose-200 px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-50 dark:border-rose-900 dark:text-rose-300"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" /> Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

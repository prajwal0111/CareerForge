import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, BookmarkCheck } from "lucide-react";
import { apiRequest } from "../lib/api";
import { Badge, Card, EmptyState, LoadingState } from "../components/ui";

interface JobItem {
  id: number;
  title: string;
  company: string;
  career: string;
  job_type: string;
  location: string;
  stipend_or_ctc: string;
  description: string;
  required_skills: string[];
  matched_skills: string[];
  missing_skills: string[];
  match_score: number;
  match_explanation: string;
  is_demo: boolean;
  saved: boolean;
  application: { status: string; notes: string } | null;
}

export function JobsPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [jobType, setJobType] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["jobs", search, jobType],
    queryFn: () => {
      const p = new URLSearchParams();
      if (search) p.set("q", search);
      if (jobType) p.set("job_type", jobType);
      return apiRequest<{ jobs: JobItem[]; demo_notice: string }>(`/jobs?${p.toString()}`);
    },
  });

  const toggleBookmark = async (id: number) => {
    await apiRequest(`/jobs/${id}/bookmark`, { method: "POST" });
    void qc.invalidateQueries({ queryKey: ["jobs"] });
    void qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
  };

  const setStatus = async (id: number, status: string) => {
    if (!status) {
      await apiRequest(`/jobs/${id}/application`, { method: "DELETE" });
    } else {
      await apiRequest(`/jobs/${id}/application`, {
        method: "PUT",
        body: JSON.stringify({ status, notes: "" }),
      });
    }
    void qc.invalidateQueries({ queryKey: ["jobs"] });
    void qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Job &amp; Internship Recommendations</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          {data?.demo_notice ?? "Listings marked DEMO are sample records for demonstration only."}
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          aria-label="Search jobs"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search title, company, or skill..."
          className="min-w-[240px] flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        />
        <select
          aria-label="Filter by job type"
          value={jobType}
          onChange={(e) => setJobType(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        >
          <option value="">All types</option>
          <option value="internship">Internship</option>
          <option value="fresher">Fresher</option>
          <option value="full_time">Full-time</option>
        </select>
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !data?.jobs.length ? (
        <EmptyState title="No matching listings" description="Try clearing your search or type filter." />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {data.jobs.map((job) => (
            <Card key={job.id} className="flex flex-col justify-between gap-4">
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h2 className="font-semibold text-slate-900 dark:text-white">{job.title}</h2>
                    <p className="text-xs text-slate-500">{job.company} • {job.location} • {job.stipend_or_ctc}</p>
                  </div>
                  <button
                    type="button"
                    aria-label={job.saved ? "Remove bookmark" : "Bookmark job"}
                    onClick={() => void toggleBookmark(job.id)}
                    className="rounded-lg border border-slate-200 p-1.5 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    {job.saved ? <BookmarkCheck className="h-4 w-4 text-blue-600" /> : <Bookmark className="h-4 w-4" />}
                  </button>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {job.is_demo && <Badge variant="warning">DEMO DATA</Badge>}
                  <Badge variant="info">{job.match_score}% match</Badge>
                  <Badge>{job.job_type}</Badge>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300">{job.description}</p>
                <p className="text-xs font-medium text-slate-500">{job.match_explanation}</p>
              </div>

              <div className="flex items-center justify-between gap-3 border-t border-slate-200 pt-3 dark:border-slate-800">
                <label className="text-xs font-medium text-slate-500" htmlFor={`status-${job.id}`}>Status:</label>
                <select
                  id={`status-${job.id}`}
                  value={job.application?.status ?? ""}
                  onChange={(e) => void setStatus(job.id, e.target.value)}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="">Not tracked</option>
                  <option value="interested">Interested</option>
                  <option value="applied">Applied</option>
                  <option value="interviewing">Interviewing</option>
                  <option value="offer">Offer</option>
                  <option value="rejected">Rejected</option>
                </select>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

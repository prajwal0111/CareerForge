import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { apiRequest, ApiError } from "../lib/api";
import { Badge, Card, ErrorAlert } from "../components/ui";

interface RagAnswer {
  query: string;
  answer: string;
  provider: string;
  grounded: boolean;
  citations: { index: number; title: string; source: string; score: number; excerpt: string }[];
}

export function RagAssistantPage() {
  const qc = useQueryClient();
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<RagAnswer | null>(null);
  const [noteTitle, setNoteTitle] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const docsQuery = useQuery({
    queryKey: ["rag-docs"],
    queryFn: () => apiRequest<{ documents: { id: number; title: string; source: string; is_public: boolean; is_mine: boolean }[] }>("/rag/documents"),
  });

  const ask = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res = await apiRequest<RagAnswer>("/rag/ask", {
        method: "POST",
        body: JSON.stringify({ query }),
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Query failed.");
    } finally {
      setBusy(false);
    }
  };

  const addNote = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiRequest("/rag/documents", {
        method: "POST",
        body: JSON.stringify({ title: noteTitle, content: noteContent }),
      });
      setNoteTitle("");
      setNoteContent("");
      void qc.invalidateQueries({ queryKey: ["rag-docs"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save note.");
    }
  };

  const deleteNote = async (id: number) => {
    await apiRequest(`/rag/documents/${id}`, { method: "DELETE" });
    void qc.invalidateQueries({ queryKey: ["rag-docs"] });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Career Guidance Assistant (RAG)</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Answers are strictly grounded in public placement guides and your own private notes with citations.
        </p>
      </div>

      {error && <ErrorAlert message={error} />}

      <Card>
        <form onSubmit={ask} className="flex flex-col gap-3 sm:flex-row">
          <input
            type="text"
            aria-label="Ask a career guidance question"
            required
            minLength={3}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g., How should I prepare for technical and HR interviews?"
            className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <button type="submit" disabled={busy} className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60">
            {busy ? "Searching..." : "Ask"}
          </button>
        </form>

        {result && (
          <div className="mt-5 space-y-3 rounded-lg bg-slate-100 p-4 text-sm dark:bg-slate-800">
            <div className="flex items-center gap-2">
              <Badge variant={result.grounded ? "success" : "warning"}>{result.grounded ? "Grounded" : "Insufficient evidence"}</Badge>
              <span className="text-xs text-slate-500">Provider: {result.provider}</span>
            </div>
            <p>{result.answer}</p>
            {result.citations.length > 0 && (
              <div className="space-y-1.5 border-t border-slate-200 pt-3 text-xs dark:border-slate-700">
                <p className="font-semibold text-slate-500">Citations</p>
                {result.citations.map((c) => (
                  <p key={c.index}>
                    <strong>[{c.index}] {c.title}</strong> ({c.source}, relevance {c.score}): {c.excerpt}
                  </p>
                ))}
              </div>
            )}
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-base font-semibold">Add Private Study Note</h2>
          <form onSubmit={addNote} className="space-y-3">
            <input
              type="text"
              aria-label="Note title"
              required
              minLength={3}
              value={noteTitle}
              onChange={(e) => setNoteTitle(e.target.value)}
              placeholder="Note title (only visible to you)"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <textarea
              rows={4}
              aria-label="Note content"
              required
              minLength={20}
              value={noteContent}
              onChange={(e) => setNoteContent(e.target.value)}
              placeholder="Paste revision notes or interview prep points (minimum 20 chars)..."
              className="w-full rounded-lg border border-slate-300 bg-white p-3 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-blue-600">
              Save Private Note
            </button>
          </form>
        </Card>

        <Card>
          <h2 className="mb-3 text-base font-semibold">Indexed Knowledge Sources</h2>
          <ul className="divide-y divide-slate-200 text-sm dark:divide-slate-800">
            {(docsQuery.data?.documents ?? []).map((d) => (
              <li key={d.id} className="flex items-center justify-between gap-2 py-2.5">
                <div>
                  <p className="font-medium">{d.title}</p>
                  <p className="text-xs text-slate-500">{d.source}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={d.is_public ? "info" : "default"}>{d.is_public ? "Public" : "Private"}</Badge>
                  {d.is_mine && (
                    <button type="button" onClick={() => void deleteNote(d.id)} aria-label={`Delete ${d.title}`} className="text-rose-600">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}

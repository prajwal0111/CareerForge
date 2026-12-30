import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { apiRequest, ApiError } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { Badge, Card, ErrorAlert, LoadingState } from "../components/ui";

interface ProfileData {
  user: { name: string; email: string; mfa_enabled: boolean; ai_consent_given: boolean };
  profile: {
    college: string;
    degree: string;
    target_career: string;
    career_goals: string;
    skills: string[];
    weekly_study_hours: number;
  };
}

export function SettingsPage() {
  const qc = useQueryClient();
  const { refreshUser, clearSession } = useAuth();
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [mfaSecret, setMfaSecret] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [delPw, setDelPw] = useState("");

  const { data, isLoading, error: loadError, refetch } = useQuery({
    queryKey: ["profile"],
    queryFn: () => apiRequest<ProfileData>("/users/profile"),
  });
  const sessionsQuery = useQuery({
    queryKey: ["sessions"],
    queryFn: () => apiRequest<{ sessions: { id: string; user_agent: string; ip_address: string; current: boolean; last_used_at: string }[] }>("/auth/sessions"),
  });

  if (isLoading) return <LoadingState label="Loading settings..." />;
  if (loadError || !data) {
    return (
      <ErrorAlert
        message={loadError instanceof Error ? loadError.message : "Failed to load profile settings."}
        onRetry={() => void refetch()}
      />
    );
  }

  const toggleConsent = async (checked: boolean) => {
    setError("");
    await apiRequest("/users/profile", { method: "PUT", body: JSON.stringify({ ai_consent_given: checked }) });
    setNotice("AI consent preference saved.");
    void qc.invalidateQueries({ queryKey: ["profile"] });
    void refreshUser();
  };

  const setupMfa = async () => {
    const res = await apiRequest<{ secret: string }>("/auth/mfa/setup", { method: "POST" });
    setMfaSecret(res.secret);
  };

  const verifyMfa = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiRequest("/auth/mfa/verify", { method: "POST", body: JSON.stringify({ code: mfaCode }) });
      setNotice("Two-factor authentication enabled.");
      setMfaSecret("");
      setMfaCode("");
      void qc.invalidateQueries({ queryKey: ["profile"] });
      void refreshUser();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invalid MFA code.");
    }
  };

  const exportData = async () => {
    const payload = await apiRequest("/users/export");
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "careerforge-my-data.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  const logoutAll = async () => {
    await apiRequest("/auth/logout-all", { method: "POST" });
    clearSession();
  };

  const deleteAccount = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiRequest("/users/account", { method: "DELETE", body: JSON.stringify({ password: delPw }) });
      clearSession();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete account.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings, Security &amp; Privacy</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Manage AI data consent, two-factor authentication, active sessions, data export, and account deletion.
        </p>
      </div>

      {error && <ErrorAlert message={error} />}
      {notice && (
        <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200">
          {notice}
        </div>
      )}

      <Card className="space-y-3">
        <h2 className="text-base font-semibold">AI Provider Privacy Consent</h2>
        <label className="flex items-start gap-2.5 text-sm">
          <input
            type="checkbox"
            checked={data.user.ai_consent_given}
            onChange={(e) => void toggleConsent(e.target.checked)}
            className="mt-1"
          />
          <span>
            I consent to sending resume excerpts or interview text to the configured external AI provider (only when not in local mock mode).
          </span>
        </label>
      </Card>

      <Card className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold">Two-Factor Authentication (TOTP MFA)</h2>
          <Badge variant={data.user.mfa_enabled ? "success" : "warning"}>
            {data.user.mfa_enabled ? "Enabled" : "Not enabled"}
          </Badge>
        </div>
        {!data.user.mfa_enabled && !mfaSecret && (
          <button type="button" onClick={() => void setupMfa()} className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white">
            Set up TOTP Authenticator
          </button>
        )}
        {mfaSecret && (
          <form onSubmit={verifyMfa} className="space-y-3">
            <p className="text-xs text-slate-600 dark:text-slate-300">
              Add this secret key to your authenticator app: <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono dark:bg-slate-800">{mfaSecret}</code>
            </p>
            <div className="flex gap-2">
              <input
                type="text"
                aria-label="6-digit verification code"
                maxLength={6}
                required
                value={mfaCode}
                onChange={(e) => setMfaCode(e.target.value.replace(/\D/g, ""))}
                placeholder="123456"
                className="w-36 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-mono dark:border-slate-700 dark:bg-slate-950"
              />
              <button type="submit" className="rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white">Verify &amp; Enable</button>
            </div>
          </form>
        )}
      </Card>

      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold">Active Sessions</h2>
          <button type="button" onClick={() => void logoutAll()} className="rounded-lg border border-rose-300 px-3 py-1 text-xs font-medium text-rose-700 dark:border-rose-900 dark:text-rose-300">
            Log out from all devices
          </button>
        </div>
        <ul className="divide-y divide-slate-200 text-xs dark:divide-slate-800">
          {(sessionsQuery.data?.sessions ?? []).map((s) => (
            <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span>{s.user_agent || "Browser session"} ({s.ip_address})</span>
              {s.current && <Badge variant="success">Current</Badge>}
            </li>
          ))}
        </ul>
      </Card>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="text-base font-semibold">Export Personal Data</h2>
          <p className="text-xs text-slate-500">Download a JSON copy of your profile, reports, resumes metadata, roadmaps, interviews, and job tracking.</p>
          <button type="button" onClick={() => void exportData()} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800">
            <Download className="h-4 w-4" aria-hidden="true" /> Download My Data (JSON)
          </button>
        </Card>

        <Card className="space-y-3 border-rose-200 dark:border-rose-900">
          <h2 className="text-base font-semibold text-rose-700 dark:text-rose-300">Delete Account</h2>
          <p className="text-xs text-slate-500">Permanently delete your account, private resume files, and all associated records.</p>
          <form onSubmit={deleteAccount} className="flex flex-wrap gap-2">
            <input
              type="password"
              aria-label="Confirm password to delete account"
              required
              value={delPw}
              onChange={(e) => setDelPw(e.target.value)}
              placeholder="Current password"
              className="flex-1 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-sm dark:border-rose-800 dark:bg-slate-950"
            />
            <button type="submit" className="rounded-lg bg-rose-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-rose-700">
              Delete Forever
            </button>
          </form>
        </Card>
      </div>
    </div>
  );
}

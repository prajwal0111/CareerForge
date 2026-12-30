import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { apiRequest, ApiError } from "../lib/api";
import { useAuth, type AuthUser } from "../context/AuthContext";
import { ErrorAlert } from "../components/ui";

type Mode = "login" | "register" | "verify" | "forgot" | "reset";

export function AuthPage({ initialMode = "login" }: { initialMode?: Mode }) {
  const [mode, setMode] = useState<Mode>(initialMode);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [verifyToken, setVerifyToken] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const { setUser } = useAuth();
  const navigate = useNavigate();

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      if (mode === "login") {
        const res = await apiRequest<{ user: AuthUser }>("/auth/login", {
          method: "POST",
          body: JSON.stringify({ email, password, totp_code: totpCode || undefined }),
        });
        setUser(res.user);
        navigate("/");
      } else if (mode === "register") {
        const res = await apiRequest<{ message: string; dev_verification_token?: string }>("/auth/register", {
          method: "POST",
          body: JSON.stringify({ name, email, password }),
        });
        setNotice(res.message + (res.dev_verification_token ? ` (Dev verify token: ${res.dev_verification_token})` : ""));
        if (res.dev_verification_token) {
          setVerifyToken(res.dev_verification_token);
          setMode("verify");
        } else {
          setMode("login");
        }
        setPassword("");
      } else if (mode === "verify") {
        const res = await apiRequest<{ message: string }>("/auth/verify-email", {
          method: "POST",
          body: JSON.stringify({ token: verifyToken }),
        });
        setNotice(res.message);
        setMode("login");
        setVerifyToken("");
      } else if (mode === "forgot") {
        const res = await apiRequest<{ message: string; dev_reset_token?: string }>("/auth/forgot-password", {
          method: "POST",
          body: JSON.stringify({ email }),
        });
        setNotice(res.message + (res.dev_reset_token ? ` (Dev token: ${res.dev_reset_token})` : ""));
        if (res.dev_reset_token) {
          setResetToken(res.dev_reset_token);
          setMode("reset");
        }
      } else if (mode === "reset") {
        const res = await apiRequest<{ message: string }>("/auth/reset-password", {
          method: "POST",
          body: JSON.stringify({ token: resetToken, new_password: password }),
        });
        setNotice(res.message);
        setMode("login");
        setPassword("");
      }
    } catch (err) {
      if (err instanceof ApiError && err.code === "mfa_required") {
        setNeedsMfa(true);
        setError("Enter the 6-digit code from your authenticator app.");
      } else if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Unable to reach the server. Please try again.");
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12 dark:bg-slate-950">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-blue-600 text-base font-bold text-white">
            CF
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">CareerForge</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            AI Career &amp; Placement Assistant
          </p>
        </div>

        <div className="mb-5 flex rounded-lg bg-slate-100 p-1 text-xs font-medium dark:bg-slate-800" role="group" aria-label="Authentication mode">
          {(["login", "register", "verify", "forgot"] as const).map((m) => (
            <button
              key={m}
              type="button"
              aria-pressed={mode === m}
              onClick={() => {
                setMode(m);
                setError("");
                setNotice("");
              }}
              className={`flex-1 rounded-md py-1.5 capitalize transition-colors ${
                mode === m
                  ? "bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-white"
                  : "text-slate-600 dark:text-slate-400"
              }`}
            >
              {m === "forgot" ? "Reset" : m}
            </button>
          ))}
        </div>

        {error && <div className="mb-4"><ErrorAlert message={error} /></div>}
        {notice && (
          <div
            role="status"
            className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200"
          >
            {notice}
          </div>
        )}

        <form onSubmit={onSubmit} className="space-y-4">
          {mode === "register" && (
            <div>
              <label htmlFor="auth-name" className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                Full Name
              </label>
              <input
                id="auth-name"
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                autoComplete="name"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
            </div>
          )}

          {mode !== "reset" && mode !== "verify" && (
            <div>
              <label htmlFor="auth-email" className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                Email Address
              </label>
              <input
                id="auth-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
            </div>
          )}

          {mode === "verify" && (
            <div>
              <label htmlFor="verify-token" className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                Email Verification Token
              </label>
              <input
                id="verify-token"
                type="text"
                required
                value={verifyToken}
                onChange={(e) => setVerifyToken(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-mono dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
            </div>
          )}

          {mode === "reset" && (
            <div>
              <label htmlFor="reset-token" className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                Reset Token
              </label>
              <input
                id="reset-token"
                type="text"
                required
                value={resetToken}
                onChange={(e) => setResetToken(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-mono dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
            </div>
          )}

          {mode !== "forgot" && mode !== "verify" && (
            <div>
              <label htmlFor="auth-password" className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                {mode === "reset" ? "New Password" : "Password"}
              </label>
              <input
                id="auth-password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
              {(mode === "register" || mode === "reset") && (
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  Use 12+ characters with at least 3 character types, or a 16+ character passphrase.
                </p>
              )}
            </div>
          )}

          {mode === "login" && needsMfa && (
            <div>
              <label htmlFor="auth-totp" className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                6-digit MFA Code
              </label>
              <input
                id="auth-totp"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                required
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value.replace(/\D/g, ""))}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm tracking-widest dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
            </div>
          )}

          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {busy
              ? "Please wait..."
              : mode === "login"
                ? "Sign in"
                : mode === "register"
                  ? "Create account"
                  : mode === "verify"
                    ? "Verify email"
                    : mode === "forgot"
                      ? "Send reset instructions"
                      : "Update password"}
          </button>
        </form>

        <div className="mt-6 flex items-center justify-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
          Protected with Argon2id, HttpOnly sessions &amp; CSRF checks
        </div>
      </div>
    </div>
  );
}

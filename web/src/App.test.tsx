import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthPage } from "./pages/AuthPage";
import { AuthProvider } from "./context/AuthContext";
import { ProgressBar } from "./components/ui";

vi.stubGlobal(
  "fetch",
  vi.fn(() => Promise.resolve(new Response(JSON.stringify({ error: { message: "unauth" } }), { status: 401, headers: { "content-type": "application/json" } })))
);

describe("CareerForge Web UI", () => {
  it("renders accessible login form without minLength block", () => {
    const qc = new QueryClient();
    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <MemoryRouter>
            <AuthPage initialMode="login" />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>
    );
    expect(screen.getByRole("heading", { name: /careerforge/i })).toBeInTheDocument();
    const pw = screen.getByLabelText(/password/i);
    expect(pw).not.toHaveAttribute("minlength");
  });

  it("renders accessible progressbar with ARIA attributes", () => {
    render(<ProgressBar value={72} label="Skill readiness" />);
    const bar = screen.getByRole("progressbar", { name: /skill readiness/i });
    expect(bar).toHaveAttribute("aria-valuenow", "72");
    expect(bar).toHaveAttribute("aria-valuemin", "0");
    expect(bar).toHaveAttribute("aria-valuemax", "100");
  });
});

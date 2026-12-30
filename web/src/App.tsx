import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import { Layout } from "./components/Layout";
import { LoadingState } from "./components/ui";
import { AuthPage } from "./pages/AuthPage";

const DashboardPage = lazy(() => import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage })));
const ResumePage = lazy(() => import("./pages/ResumePage").then((m) => ({ default: m.ResumePage })));
const SkillAnalyzerPage = lazy(() => import("./pages/SkillAnalyzerPage").then((m) => ({ default: m.SkillAnalyzerPage })));
const RoadmapPage = lazy(() => import("./pages/RoadmapPage").then((m) => ({ default: m.RoadmapPage })));
const InterviewPage = lazy(() => import("./pages/InterviewPage").then((m) => ({ default: m.InterviewPage })));
const CodingPage = lazy(() => import("./pages/CodingPage").then((m) => ({ default: m.CodingPage })));
const JobsPage = lazy(() => import("./pages/JobsPage").then((m) => ({ default: m.JobsPage })));
const RagAssistantPage = lazy(() => import("./pages/RagAssistantPage").then((m) => ({ default: m.RagAssistantPage })));
const SettingsPage = lazy(() => import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage })));
const AdminPage = lazy(() => import("./pages/AdminPage").then((m) => ({ default: m.AdminPage })));

export function App() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <LoadingState label="Initializing CareerForge..." />
      </div>
    );
  }

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<AuthPage initialMode="login" />} />
        <Route path="/register" element={<AuthPage initialMode="register" />} />
        <Route path="/verify-email" element={<AuthPage initialMode="verify" />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  return (
    <Layout>
      <Suspense fallback={<LoadingState label="Loading page..." />}>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/resume" element={<ResumePage />} />
          <Route path="/skill-analyzer" element={<SkillAnalyzerPage />} />
          <Route path="/roadmap" element={<RoadmapPage />} />
          <Route path="/interview" element={<InterviewPage />} />
          <Route path="/coding" element={<CodingPage />} />
          <Route path="/jobs" element={<JobsPage />} />
          <Route path="/assistant" element={<RagAssistantPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          {user.role === "admin" && <Route path="/admin" element={<AdminPage />} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </Layout>
  );
}
export default App;

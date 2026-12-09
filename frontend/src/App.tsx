import { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { MobileBottomNav } from "./components/MobileBottomNav";
import { Navbar } from "./components/Navbar";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";

const LandingPage = lazy(() => import("./pages/LandingPage").then((m) => ({ default: m.LandingPage })));
const LoginPage = lazy(() => import("./pages/AuthPages").then((m) => ({ default: m.LoginPage })));
const RegisterPage = lazy(() => import("./pages/AuthPages").then((m) => ({ default: m.RegisterPage })));
const ForgotPasswordPage = lazy(() => import("./pages/AuthPages").then((m) => ({ default: m.ForgotPasswordPage })));
const ProfilePage = lazy(() => import("./pages/AuthPages").then((m) => ({ default: m.ProfilePage })));
const BrowseItemsPage = lazy(() => import("./pages/BrowseItemsPage").then((m) => ({ default: m.BrowseItemsPage })));
const ReportLostPage = lazy(() => import("./pages/ReportLostPage").then((m) => ({ default: m.ReportLostPage })));
const ReportFoundPage = lazy(() => import("./pages/ReportFoundPage").then((m) => ({ default: m.ReportFoundPage })));
const UserDashboard = lazy(() => import("./pages/UserDashboard").then((m) => ({ default: m.UserDashboard })));
const AdminDashboard = lazy(() => import("./pages/AdminDashboard").then((m) => ({ default: m.AdminDashboard })));
const OrganizationDashboard = lazy(() => import("./pages/OrganizationDashboard").then((m) => ({ default: m.OrganizationDashboard })));
const RecoveryAgentDashboard = lazy(() => import("./pages/RecoveryAgentDashboard").then((m) => ({ default: m.RecoveryAgentDashboard })));

function PageLoader() {
  return (
    <div className="flex min-h-[50vh] items-center justify-center" role="status" aria-label="Loading page">
      <div className="h-9 w-9 animate-spin rounded-full border-4 border-slate-200 border-t-navy-900" />
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <div className="min-h-screen flex flex-col bg-slate-50">
          <a
            href="#main-content"
            className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-navy-900 focus:px-4 focus:py-2 focus:text-xs focus:font-semibold focus:text-white"
          >
            Skip to main content
          </a>
          <Navbar />
          <main id="main-content" className="flex-1 pb-20 md:pb-0">
            <Suspense fallback={<PageLoader />}>
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
                <Route path="/forgot-password" element={<ForgotPasswordPage />} />
                <Route path="/browse" element={<BrowseItemsPage />} />

                <Route
                  path="/report-lost"
                  element={
                    <ProtectedRoute>
                      <ReportLostPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/report-found"
                  element={
                    <ProtectedRoute>
                      <ReportFoundPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/profile"
                  element={
                    <ProtectedRoute>
                      <ProfilePage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute>
                      <UserDashboard />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin"
                  element={
                    <ProtectedRoute roles={["admin"]}>
                      <AdminDashboard />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/organization"
                  element={
                    <ProtectedRoute roles={["org_manager", "admin"]}>
                      <OrganizationDashboard />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/recovery-agent"
                  element={
                    <ProtectedRoute roles={["recovery_agent", "admin"]}>
                      <RecoveryAgentDashboard />
                    </ProtectedRoute>
                  }
                />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Suspense>
          </main>
          <MobileBottomNav />
        </div>
      </BrowserRouter>
    </AuthProvider>
  );
}

import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "@/auth/AuthContext";
import { AdminPage } from "@/pages/AdminPage";
import { AuthorizationsPage } from "@/pages/AuthorizationsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { ForgotPasswordPage } from "@/pages/ForgotPasswordPage";
import { LandingPage } from "@/pages/LandingPage";
import { LiveScanMonitorPage } from "@/pages/LiveScanMonitorPage";
import { LoginPage } from "@/pages/LoginPage";
import { ModeratorPage } from "@/pages/ModeratorPage";
import { NewScanPage } from "@/pages/NewScanPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { ReportPage } from "@/pages/ReportPage";
import { ScanHistoryPage } from "@/pages/ScanHistoryPage";
import { SystemErrorPage } from "@/pages/SystemErrorPage";
import { ThemeProvider } from "@/theme/ThemeProvider";

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/dashboard/authorizations" element={<AuthorizationsPage />} />
            <Route path="/dashboard/scans" element={<ScanHistoryPage />} />
            <Route path="/dashboard/scans/new" element={<NewScanPage />} />
            <Route path="/dashboard/scans/:scanId" element={<LiveScanMonitorPage />} />
            <Route path="/dashboard/reports/:scanId" element={<ReportPage />} />
            <Route path="/dashboard/moderator" element={<ModeratorPage />} />
            <Route path="/dashboard/admin" element={<AdminPage />} />
            <Route path="/dashboard/*" element={<DashboardPage />} />
            <Route
              path="/403"
              element={
                <SystemErrorPage
                  code="403"
                  title="Access Denied"
                  message="Your role does not permit access to this workspace."
                />
              }
            />
            <Route
              path="/500"
              element={
                <SystemErrorPage
                  code="500"
                  title="Unexpected Server Error"
                  message="The Web Plane encountered an unexpected error. Please retry."
                />
              }
            />
            <Route
              path="*"
              element={
                <SystemErrorPage
                  code="404"
                  title="Route Not Found"
                  message="The requested ReconX view does not exist."
                />
              }
            />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

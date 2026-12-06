

import StudentGuard from "./StudentGuard";
import AdminGuard from "./AdminGuard";
import JuryGuard from "./components/JuryGuard";

// src/router.tsx
import { lazy, Suspense } from 'react';
import { Route, Routes, Navigate, BrowserRouter } from 'react-router-dom';
import Box from '@mui/material/Box';
import LinearProgress, { linearProgressClasses } from '@mui/material/LinearProgress';
import { varAlpha } from 'minimal-shared/utils';


import ChooseRole from "./pages/ChooseRole";
import Login from "./pages/Login";
import StudentRegister from "./pages/student/StudentRegister";

import StudentLayout from "./pages/student/StudentLayout";

import JuryLayout from "./pages/jury/JuryLayout";

// Pages étudiantes / jury / plagiat : chargées à la demande (code-splitting)
const StudentDashboard = lazy(() => import("./pages/student/dashboard"));
const StudentSoutenance = lazy(() => import("./pages/student/soutenance"));
const StudentProfile = lazy(() => import("./pages/student/StudentProfile"));
const UnifiedAiAssistant = lazy(() => import("./pages/UnifiedAiAssistant"));
const EditStudentProfile = lazy(() => import("./pages/student/EditStudentProfile"));
const StudentDefenseFile = lazy(() => import("./pages/student/DefenseFile"));
const StudentAnnouncements = lazy(() => import("./pages/student/AnnouncementsPage"));
const HistoriqueFichiers = lazy(() => import("./pages/student/HistoriqueFichiers"));

const JuryDashboard = lazy(() => import("./pages/jury/JuryDashboard"));
const MyReports = lazy(() => import("./pages/jury/MyReports"));
const EvaluationPage = lazy(() => import("./pages/jury/Evaluation"));
const JuryCopilot = lazy(() => import("./pages/jury/JuryCopilot"));
const JuryDefenseDocuments = lazy(() => import("./pages/jury/DefenseDocuments"));
const JuryNotifications = lazy(() => import("./pages/jury/JuryNotifications"));
const JuryProfile = lazy(() => import("./pages/jury/JuryProfile"));
const DashboardPlagiat = lazy(() => import("./pages/Plagiat/DashboardPlagiat").then(m => ({ default: m.DashboardPlagiat })));
const PlagiatAnalysis = lazy(() => import("./pages/Plagiat/PlagiatAnalysis").then(m => ({ default: m.PlagiatAnalysis })));

import { DashboardLayout } from 'src/layouts/dashboard';

// =======================
// Lazy loaded pages (admin)
// =======================
const DashboardPage = lazy(() => import('src/pages/dashboard'));
const Page404 = lazy(() => import('src/pages/page-not-found'));
const SallesPage = lazy(() => import('src/pages/SallesPage'));
const SoutenancesPage = lazy(() => import('src/pages/SoutenancesPage'));
const UtilisateursPage = lazy(() => import('src/pages/UtilisateursPage'));
const AnnouncementsPage = lazy(() => import('src/pages/AnnouncementsPage'));
const DefenseFilesPage = lazy(() => import('src/pages/DefenseFilesPage'));
const AdminStudentsPage = lazy(() => import('src/pages/AdminStudentsPage'));
const DeliberationPage = lazy(() => import('src/pages/DeliberationPage'));
const UnavailabilitiesPage = lazy(() => import('src/pages/UnavailabilitiesPage'));

// =======================
// Fallback loader (admin)
// =======================
const renderFallback = () => (
  <Box
    sx={{
      display: 'flex',
      flex: '1 1 auto',
      alignItems: 'center',
      justifyContent: 'center',
    }}
  >
    <LinearProgress
      sx={{
        width: 1,
        maxWidth: 320,
        bgcolor: (theme) => varAlpha(theme.vars.palette.text.primaryChannel, 0.16),
        [`& .${linearProgressClasses.bar}`]: { bgcolor: 'text.primary' },
      }}
    />
  </Box>
);

// =======================
// Router Component
// =======================
export default function AppRouter() {
  return (
    <BrowserRouter>




      <Suspense fallback={renderFallback()}>
        <Routes>

          {/* ---------------- Admin routes sous /app ---------------- */}
          <Route element={<AdminGuard />}>
            <Route path="/app" element={<DashboardLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="salles" element={<SallesPage />} />
            <Route path="soutenances" element={<SoutenancesPage />} />
            <Route path="utilisateurs" element={<UtilisateursPage />} />
            <Route path="annonces" element={<AnnouncementsPage />} />
            <Route path="defense-files" element={<DefenseFilesPage />} />
            <Route path="etudiants" element={<AdminStudentsPage />} />
            <Route path="deliberation" element={<DeliberationPage />} />
            <Route path="indisponibilites" element={<UnavailabilitiesPage />} />

            </Route>
          </Route>

          {/* ---------------- Student routes ---------------- */}
          <Route path="/" element={<ChooseRole />} />
          <Route path="/choose-role" element={<ChooseRole />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register/student" element={<StudentRegister />} />

          <Route element={<StudentGuard />}>
            <Route path="/student" element={<StudentLayout />}>
              <Route path="dashboard" element={<StudentDashboard />} />
              <Route path="upload" element={<Navigate to="/student/defense-file" replace />} />
              <Route path="historique-fichiers" element={<HistoriqueFichiers />} />
              <Route path="mes-rapports" element={<Navigate to="/student/historique-fichiers" replace />} />
              <Route path="soutenance" element={<StudentSoutenance />} />
              <Route path="profile" element={<StudentProfile />} />
              <Route path="profile/edit" element={<EditStudentProfile />} />
              <Route path="assistant" element={<UnifiedAiAssistant />} />
              <Route path="defense-file" element={<StudentDefenseFile />} />
              <Route path="annonces" element={<StudentAnnouncements />} />
            </Route>
          </Route>

          {/* ---------------- Jury routes ---------------- */}
          <Route element={<JuryGuard />}>
            <Route path="/jury" element={<JuryLayout />}>
            <Route path="dashboard" element={<JuryDashboard />} />
            <Route path="assigned-reports" element={<MyReports />} />
            <Route path="evaluation/:rapportId" element={<EvaluationPage />} />
            <Route path="copilot" element={<JuryCopilot />} />
            <Route path="defense-documents" element={<JuryDefenseDocuments />} />
            <Route path="indisponibilites" element={<UnavailabilitiesPage />} />
            <Route path="notifications" element={<JuryNotifications />} />
            <Route path="profile" element={<JuryProfile />} />
            <Route path="plagiat" element={<DashboardPlagiat />} />
            <Route path="plagiat/analysis/:id" element={<PlagiatAnalysis />} />
            <Route index element={<Navigate to="/jury/dashboard" replace />} />
            </Route>
          </Route>

          {/* 404 */}
          <Route path="/404" element={<Page404 />} />
          <Route path="*" element={<Navigate to="/404" replace />} />

        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}

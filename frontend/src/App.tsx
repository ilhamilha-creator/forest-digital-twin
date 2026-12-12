import { Navigate, Route, Routes } from "react-router-dom";

import AppLayout from "./components/AppLayout";
import { useAuthStore } from "./lib/authStore";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";
import AlertsPage from "./pages/AlertsPage";
import MapPage from "./pages/MapPage";
import PlaceholderPage from "./pages/PlaceholderPage";
import TwinPage from "./pages/TwinPage";
import BiodiversityPage from "./pages/BiodiversityPage";
import LabPage from "./pages/LabPage";
import AssistantPage from "./pages/AssistantPage";
import ReportsPage from "./pages/ReportsPage";
import DemoPage from "./pages/DemoPage";

function RequireAuth({ children }: { children: JSX.Element }) {
  const user = useAuthStore((s) => s.user);
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <AppLayout />
          </RequireAuth>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="map" element={<MapPage />} />
        <Route path="alerts" element={<AlertsPage />} />
        <Route path="simulator" element={<TwinPage />} />
        <Route path="biodiversity" element={<BiodiversityPage />} />
        <Route path="lab" element={<LabPage />} />
        <Route path="assistant" element={<AssistantPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="admin" element={<PlaceholderPage titleKey="nav.admin" />} />
        <Route path="demo" element={<DemoPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

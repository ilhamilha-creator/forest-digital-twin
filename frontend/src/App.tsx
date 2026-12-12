import { Navigate, Route, Routes } from "react-router-dom";

import AppLayout from "./components/AppLayout";
import { useAuthStore } from "./lib/authStore";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";
import AlertsPage from "./pages/AlertsPage";
import MapPage from "./pages/MapPage";
import PlaceholderPage from "./pages/PlaceholderPage";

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
        <Route path="simulator" element={<PlaceholderPage titleKey="nav.simulator" />} />
        <Route path="biodiversity" element={<PlaceholderPage titleKey="nav.biodiversity" />} />
        <Route path="lab" element={<PlaceholderPage titleKey="nav.lab" />} />
        <Route path="assistant" element={<PlaceholderPage titleKey="nav.assistant" />} />
        <Route path="reports" element={<PlaceholderPage titleKey="nav.reports" />} />
        <Route path="admin" element={<PlaceholderPage titleKey="nav.admin" />} />
        <Route path="demo" element={<PlaceholderPage titleKey="nav.demo" />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

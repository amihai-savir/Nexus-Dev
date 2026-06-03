import { useEffect, useState } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { useAuthStore } from './store/authStore';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import DashboardPage from './pages/DashboardPage';
import EnhancedDocumentsPage from './pages/EnhancedDocumentsPage';
import WorkItemsPage from './pages/WorkItemsPage';
import BoardPage from './pages/BoardPage';
import SearchPage from './pages/SearchPage';
import GovernancePage from './pages/GovernancePage';
import GitHubPage from './pages/GitHubPage';
import ImportPage from './pages/ImportPage';
import SettingsPage from './pages/SettingsPage';
import IntegrationsPage from './pages/IntegrationsPage';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export default function App() {
  const loadFromStorage = useAuthStore((s) => s.loadFromStorage);
  const login = useAuthStore((s) => s.login);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const [booting, setBooting] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function boot() {
      // 1. Try restoring session from localStorage
      loadFromStorage();

      // If already authenticated from storage, done
      const token = localStorage.getItem('nexusops_token');
      const userStr = localStorage.getItem('nexusops_user');
      if (token && userStr) {
        setBooting(false);
        return;
      }

      // 2. Not authenticated — try automatic SSO
      try {
        const { authApi } = await import('./services/api');
        const response = await authApi.ssoLogin();
        if (!cancelled) {
          const { access_token, user } = response.data;
          login(user, access_token);
        }
      } catch {
        // SSO not available — user will see login page
      } finally {
        if (!cancelled) setBooting(false);
      }
    }

    boot();
    return () => { cancelled = true; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Show loading spinner while SSO is being attempted
  if (booting) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center space-y-3">
          <div className="w-8 h-8 border-4 border-indigo-500 border-t-transparent rounded-full animate-spin mx-auto" />
          <p className="text-sm text-gray-500">Connecting...</p>
        </div>
      </div>
    );
  }

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route
        path="/*"
        element={
          <ProtectedRoute>
            <Layout>
              <Routes>
                <Route path="/" element={<DashboardPage />} />
                <Route path="/documents/*" element={<EnhancedDocumentsPage />} />
                <Route path="/work/*" element={<WorkItemsPage />} />
                <Route path="/board/:boardId" element={<BoardPage />} />
                <Route path="/search" element={<SearchPage />} />
                <Route path="/governance" element={<GovernancePage />} />
                <Route path="/github" element={<GitHubPage />} />
                <Route path="/import" element={<ImportPage />} />
                <Route path="/settings" element={<SettingsPage />} />
                <Route path="/integrations" element={<IntegrationsPage />} />
              </Routes>
            </Layout>
          </ProtectedRoute>
        }
      />
    </Routes>
  );
}

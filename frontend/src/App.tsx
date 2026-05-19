import { useEffect, useRef } from 'react';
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

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export default function App() {
  const loadFromStorage = useAuthStore((s) => s.loadFromStorage);
  const login = useAuthStore((s) => s.login);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);

  useEffect(() => {
    // First try to restore session from localStorage
    loadFromStorage();
  }, [loadFromStorage]);

  const ssoAttempted = useRef(false);
  useEffect(() => {
    // If not authenticated after loading from storage, try SSO once
    if (!isAuthenticated && !ssoAttempted.current) {
      ssoAttempted.current = true;
      import('./services/api').then(({ authApi }) => {
        authApi.ssoLogin()
          .then((response) => {
            const { access_token, user } = response.data;
            login(user, access_token);
          })
          .catch(() => {
            // SSO not available, user will need to login manually
          });
      });
    }
  }, [isAuthenticated, login]);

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
              </Routes>
            </Layout>
          </ProtectedRoute>
        }
      />
    </Routes>
  );
}

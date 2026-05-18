import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Brain, Shield } from 'lucide-react';
import toast from 'react-hot-toast';
import { authApi } from '../services/api';
import { useAuthStore } from '../store/authStore';

export default function LoginPage() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [ssoLoading, setSsoLoading] = useState(false);
  const navigate = useNavigate();
  const login = useAuthStore((s) => s.login);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data: tokenData } = await authApi.login(username, password);
      // Decode user info from token (simplified — in production, call /me endpoint)
      login(
        { id: 0, email: '', username, full_name: username, role: 'contributor', is_active: true, created_at: '' },
        tokenData.access_token,
      );
      toast.success('Welcome to NexusOps!');
      navigate('/');
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  const handleSsoLogin = async () => {
    setSsoLoading(true);
    try {
      const { data } = await authApi.ssoLogin();
      const { access_token, user } = data;
      login(user, access_token);
      toast.success(`Welcome ${user.full_name || user.username}!`);
      navigate('/');
    } catch (err: any) {
      const message = err.response?.data?.detail || 'SSO not configured';
      toast.error(message);
      console.error('SSO Error:', err);
    } finally {
      setSsoLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-nexus-950 via-nexus-900 to-nexus-800">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="flex items-center justify-center gap-3 mb-4">
            <Brain className="w-10 h-10 text-nexus-400" />
            <h1 className="text-3xl font-bold text-white tracking-tight">NexusOps</h1>
          </div>
          <p className="text-nexus-300 text-sm">Unified Development Intelligence Platform</p>
        </div>

        <div className="bg-white rounded-2xl shadow-2xl p-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-6">Sign in</h2>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Username</label>
              <input
                type="text"
                className="input-field"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                autoFocus
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
              <input
                type="password"
                className="input-field"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="btn-primary w-full"
            >
              {loading ? 'Signing in...' : 'Sign in'}
            </button>
          </form>

          <div className="relative my-6">
            <div className="absolute inset-0 flex items-center">
              <div className="w-full border-t border-gray-300"></div>
            </div>
            <div className="relative flex justify-center text-sm">
              <span className="px-2 bg-white text-gray-500">Or</span>
            </div>
          </div>

          <button
            type="button"
            onClick={handleSsoLogin}
            disabled={ssoLoading}
            className="w-full flex items-center justify-center gap-2 px-4 py-2 border border-gray-300 rounded-lg text-gray-700 bg-white hover:bg-gray-50 font-medium transition-colors"
          >
            <Shield className="w-5 h-5 text-nexus-600" />
            {ssoLoading ? 'Connecting...' : 'Sign in with Windows / Active Directory'}
          </button>

          <p className="mt-4 text-center text-sm text-gray-500">
            Don't have an account?{' '}
            <Link to="/register" className="text-nexus-600 font-medium hover:text-nexus-700">
              Register
            </Link>
          </p>

          <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg">
            <p className="text-xs text-blue-800">
              <strong>SSO Note:</strong> Windows/AD authentication requires web server configuration (IIS, Apache).
              See <code className="bg-blue-100 px-1 rounded">SSO_SETUP.md</code> for details.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

import { useEffect, useState } from 'react';
import { settingsApi } from '../services/api';
import { Settings, Cpu, CheckCircle, XCircle, Loader2, Eye, EyeOff, Zap, AlertTriangle } from 'lucide-react';

interface ConfigField {
  key: string;
  label: string;
  type: 'text' | 'password' | 'select';
  required?: boolean;
  placeholder?: string;
  options?: string[];
}

interface ProviderInfo {
  key: string;
  display_name: string;
  config_fields: ConfigField[];
}

export default function SettingsPage() {
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [selectedProvider, setSelectedProvider] = useState('mock');
  const [config, setConfig] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{ success: boolean; response?: string; error?: string } | null>(null);
  const [saveMessage, setSaveMessage] = useState('');
  const [showSecrets, setShowSecrets] = useState<Record<string, boolean>>({});

  useEffect(() => {
    loadSettings();
  }, []);

  async function loadSettings() {
    try {
      const resp = await settingsApi.getLLMSettings();
      const data = resp.data;
      setProviders(data.available_providers || []);
      setSelectedProvider(data.provider || 'mock');
      setConfig(data.config || {});
    } catch {
      // Settings endpoint may not exist yet — load just providers
      try {
        const resp = await settingsApi.getLLMProviders();
        setProviders(resp.data.providers || []);
      } catch {
        // Fallback
      }
    } finally {
      setLoading(false);
    }
  }

  const currentProviderInfo = providers.find(p => p.key === selectedProvider);

  function handleProviderChange(key: string) {
    setSelectedProvider(key);
    setTestResult(null);
    setSaveMessage('');
    // Keep existing config but clear fields that don't belong to new provider
    const newProvider = providers.find(p => p.key === key);
    if (newProvider) {
      const validKeys = new Set(newProvider.config_fields.map(f => f.key));
      const newConfig: Record<string, string> = {};
      for (const [k, v] of Object.entries(config)) {
        if (validKeys.has(k)) newConfig[k] = v;
      }
      setConfig(newConfig);
    }
  }

  function handleConfigChange(key: string, value: string) {
    setConfig(prev => ({ ...prev, [key]: value }));
    setTestResult(null);
    setSaveMessage('');
  }

  async function handleSave() {
    setSaving(true);
    setSaveMessage('');
    try {
      const resp = await settingsApi.updateLLMSettings({
        provider: selectedProvider,
        config,
      });
      const data = resp.data;
      setSaveMessage(
        data.available
          ? `✓ Saved — ${data.display_name} (${data.model}) is active`
          : `⚠ Saved — ${data.display_name} is not available. Check your configuration.`
      );
      // Reload to get masked fields
      await loadSettings();
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Save failed';
      setSaveMessage(`✗ ${msg}`);
    } finally {
      setSaving(false);
    }
  }

  async function handleTest() {
    setTesting(true);
    setTestResult(null);
    try {
      const resp = await settingsApi.testLLMConnection({
        provider: selectedProvider,
        config,
      });
      setTestResult(resp.data);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Test failed';
      setTestResult({ success: false, error: msg });
    } finally {
      setTesting(false);
    }
  }

  function toggleSecret(key: string) {
    setShowSecrets(prev => ({ ...prev, [key]: !prev[key] }));
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-indigo-500" />
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto p-6 space-y-8">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="p-2 bg-indigo-100 rounded-lg">
          <Settings className="w-6 h-6 text-indigo-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
          <p className="text-sm text-gray-500">Configure AI provider and application preferences</p>
        </div>
      </div>

      {/* LLM Provider Section */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm">
        <div className="px-6 py-4 border-b border-gray-100">
          <div className="flex items-center gap-2">
            <Cpu className="w-5 h-5 text-indigo-500" />
            <h2 className="text-lg font-semibold text-gray-900">AI / LLM Provider</h2>
          </div>
          <p className="text-sm text-gray-500 mt-1">
            Select and configure the LLM backend used for AI features (content generation, work item AI, etc.)
          </p>
        </div>

        <div className="p-6 space-y-6">
          {/* Provider selector */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Provider</label>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {providers.map(p => (
                <button
                  key={p.key}
                  onClick={() => handleProviderChange(p.key)}
                  className={`relative p-3 rounded-lg border-2 text-left transition-all ${
                    selectedProvider === p.key
                      ? 'border-indigo-500 bg-indigo-50 ring-1 ring-indigo-200'
                      : 'border-gray-200 hover:border-gray-300 hover:bg-gray-50'
                  }`}
                >
                  <div className="font-medium text-sm text-gray-900">{p.display_name}</div>
                  <div className="text-xs text-gray-500 mt-0.5">{p.key}</div>
                  {selectedProvider === p.key && (
                    <div className="absolute top-2 right-2 w-2 h-2 rounded-full bg-indigo-500" />
                  )}
                </button>
              ))}
            </div>
          </div>

          {/* Config fields for selected provider */}
          {currentProviderInfo && currentProviderInfo.config_fields.length > 0 && (
            <div className="space-y-4">
              <div className="text-sm font-medium text-gray-700 border-b border-gray-100 pb-2">
                {currentProviderInfo.display_name} Configuration
              </div>
              {currentProviderInfo.config_fields.map(field => (
                <div key={field.key}>
                  <label className="block text-sm font-medium text-gray-600 mb-1">
                    {field.label}
                    {field.required && <span className="text-red-400 ml-1">*</span>}
                  </label>
                  {field.type === 'select' && field.options ? (
                    <select
                      value={config[field.key] || ''}
                      onChange={e => handleConfigChange(field.key, e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-200 focus:border-indigo-400 outline-none"
                    >
                      <option value="">Select...</option>
                      {field.options.map(opt => (
                        <option key={opt} value={opt}>{opt}</option>
                      ))}
                    </select>
                  ) : (
                    <div className="relative">
                      <input
                        type={field.type === 'password' && !showSecrets[field.key] ? 'password' : 'text'}
                        value={config[field.key] || ''}
                        onChange={e => handleConfigChange(field.key, e.target.value)}
                        placeholder={field.placeholder || ''}
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-200 focus:border-indigo-400 outline-none pr-10"
                      />
                      {field.type === 'password' && (
                        <button
                          type="button"
                          onClick={() => toggleSecret(field.key)}
                          className="absolute right-2 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                        >
                          {showSecrets[field.key] ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                        </button>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {selectedProvider === 'mock' && (
            <div className="flex items-start gap-3 p-4 bg-amber-50 rounded-lg border border-amber-200">
              <AlertTriangle className="w-5 h-5 text-amber-500 mt-0.5 flex-shrink-0" />
              <div className="text-sm text-amber-800">
                <p className="font-medium">Mock mode active</p>
                <p className="mt-1">AI features will return placeholder responses. Select a real provider (OpenAI, Anthropic, Ollama, or Dell AIA) and configure your API key for real AI.</p>
              </div>
            </div>
          )}

          {/* Action buttons */}
          <div className="flex items-center gap-3 pt-2">
            <button
              onClick={handleTest}
              disabled={testing || selectedProvider === 'mock'}
              className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              {testing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
              Test Connection
            </button>
            <button
              onClick={handleSave}
              disabled={saving}
              className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50 transition-colors"
            >
              {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
              Save Settings
            </button>
          </div>

          {/* Test result */}
          {testResult && (
            <div className={`flex items-start gap-3 p-4 rounded-lg border ${
              testResult.success
                ? 'bg-green-50 border-green-200'
                : 'bg-red-50 border-red-200'
            }`}>
              {testResult.success
                ? <CheckCircle className="w-5 h-5 text-green-500 mt-0.5 flex-shrink-0" />
                : <XCircle className="w-5 h-5 text-red-500 mt-0.5 flex-shrink-0" />
              }
              <div className="text-sm">
                {testResult.success ? (
                  <>
                    <p className="font-medium text-green-800">Connection successful!</p>
                    <p className="text-green-700 mt-1">Response: {testResult.response}</p>
                  </>
                ) : (
                  <>
                    <p className="font-medium text-red-800">Connection failed</p>
                    <p className="text-red-700 mt-1">{testResult.error}</p>
                  </>
                )}
              </div>
            </div>
          )}

          {/* Save message */}
          {saveMessage && !testResult && (
            <div className={`text-sm font-medium ${
              saveMessage.startsWith('✓') ? 'text-green-600' :
              saveMessage.startsWith('⚠') ? 'text-amber-600' : 'text-red-600'
            }`}>
              {saveMessage}
            </div>
          )}
        </div>
      </div>

      {/* Info card */}
      <div className="bg-gray-50 rounded-xl border border-gray-200 p-6">
        <h3 className="text-sm font-semibold text-gray-700 mb-3">Supported Providers</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <div>
            <p className="font-medium text-gray-800">OpenAI</p>
            <p className="text-gray-500">GPT-4o, GPT-4o-mini, o1, etc. Requires API key from platform.openai.com</p>
          </div>
          <div>
            <p className="font-medium text-gray-800">Anthropic Claude</p>
            <p className="text-gray-500">Claude Sonnet, Opus, Haiku. Requires API key from console.anthropic.com</p>
          </div>
          <div>
            <p className="font-medium text-gray-800">Ollama (Local)</p>
            <p className="text-gray-500">Run models locally — Llama 3, Mistral, CodeLlama. Free, no API key needed.</p>
          </div>
          <div>
            <p className="font-medium text-gray-800">Dell AIA (Internal)</p>
            <p className="text-gray-500">Dell internal GenAI gateway. Requires Dell network + aia_auth SSO client.</p>
          </div>
        </div>
      </div>
    </div>
  );
}

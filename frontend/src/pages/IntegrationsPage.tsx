import { useEffect, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import toast from 'react-hot-toast';
import { integrationsApi } from '../services/api';
import {
  Plug, CheckCircle, XCircle, Loader2, Eye, EyeOff, Zap, Trash2,
  FileText, GitPullRequest, Github, RefreshCw, Download, ArrowUpDown,
  ChevronDown, ChevronRight, ExternalLink, BookOpen,
} from 'lucide-react';

// ── Types ────────────────────────────────────────────────────────

interface IntegrationStatus {
  confluence?: TokenInfo | null;
  jira?: TokenInfo | null;
  github?: TokenInfo | null;
}

interface TokenInfo {
  id: number;
  integration_type: string;
  base_url?: string;
  username?: string;
  is_connected: boolean;
  last_sync_at?: string;
  sync_status: string;
}

interface ConfluenceSpace { id: string; key: string; name: string; type: string; }
interface ConfluencePage { id: string; title: string; version: number; last_updated: string; last_updated_by: string; }
interface JiraProject { id: string; key: string; name: string; lead: string; }
interface JiraIssue { key: string; summary: string; status: string; issue_type: string; priority: string; assignee: string; updated: string; }
interface GitHubRepo { id: number; full_name: string; description: string; language: string; stars: number; updated_at: string; }
interface MdRec { id: number; repo: string; path: string; name: string; size: number; }

// ── Main Component ───────────────────────────────────────────────

export default function IntegrationsPage() {
  const qc = useQueryClient();

  const { data: status, isLoading } = useQuery<IntegrationStatus>({
    queryKey: ['integration-status'],
    queryFn: () => integrationsApi.getStatus().then(r => r.data),
  });

  const [activeTab, setActiveTab] = useState<'confluence' | 'jira' | 'github'>('confluence');

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-indigo-500" />
      </div>
    );
  }

  const tabs = [
    { key: 'confluence' as const, label: 'Confluence', icon: FileText, color: 'text-blue-600 bg-blue-100', connected: status?.confluence?.is_connected },
    { key: 'jira' as const, label: 'Jira', icon: GitPullRequest, color: 'text-indigo-600 bg-indigo-100', connected: status?.jira?.is_connected },
    { key: 'github' as const, label: 'GitHub', icon: Github, color: 'text-gray-800 bg-gray-100', connected: status?.github?.is_connected },
  ];

  return (
    <div className="max-w-5xl mx-auto p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="p-2 bg-indigo-100 rounded-lg">
          <Plug className="w-6 h-6 text-indigo-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Integrations</h1>
          <p className="text-sm text-gray-500">Connect Confluence, Jira, and GitHub to sync data into NexusOps</p>
        </div>
      </div>

      {/* Status cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {tabs.map(tab => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`flex items-center gap-3 p-4 rounded-xl border-2 text-left transition-all ${
              activeTab === tab.key
                ? 'border-indigo-500 bg-indigo-50 ring-1 ring-indigo-200'
                : 'border-gray-200 hover:border-gray-300 bg-white'
            }`}
          >
            <div className={`p-2 rounded-lg ${tab.color}`}>
              <tab.icon className="w-5 h-5" />
            </div>
            <div className="flex-1">
              <div className="font-semibold text-gray-900">{tab.label}</div>
              <div className="flex items-center gap-1 text-xs mt-0.5">
                {tab.connected ? (
                  <><CheckCircle className="w-3 h-3 text-green-500" /><span className="text-green-600">Connected</span></>
                ) : (
                  <><XCircle className="w-3 h-3 text-gray-400" /><span className="text-gray-400">Not connected</span></>
                )}
              </div>
            </div>
          </button>
        ))}
      </div>

      {/* Tab content */}
      {activeTab === 'confluence' && <ConfluenceTab token={status?.confluence} />}
      {activeTab === 'jira' && <JiraTab token={status?.jira} />}
      {activeTab === 'github' && <GitHubTab token={status?.github} />}
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════
//  TOKEN FORM (shared)
// ══════════════════════════════════════════════════════════════════

function TokenForm({ integrationType, token, fields }: {
  integrationType: string;
  token?: TokenInfo | null;
  fields: { key: string; label: string; type: 'text' | 'password'; placeholder: string; }[];
}) {
  const qc = useQueryClient();
  const [values, setValues] = useState<Record<string, string>>({});
  const [showSecrets, setShowSecrets] = useState<Record<string, boolean>>({});
  const [testResult, setTestResult] = useState<{ success: boolean; user?: string; error?: string } | null>(null);

  const saveMut = useMutation({
    mutationFn: (data: { integration_type: string; token: string; base_url?: string; username?: string }) =>
      integrationsApi.saveToken(data),
    onSuccess: () => {
      toast.success('Token saved');
      qc.invalidateQueries({ queryKey: ['integration-status'] });
    },
    onError: () => toast.error('Failed to save token'),
  });

  const deleteMut = useMutation({
    mutationFn: () => integrationsApi.deleteToken(integrationType),
    onSuccess: () => {
      toast.success('Integration removed');
      setValues({});
      setTestResult(null);
      qc.invalidateQueries({ queryKey: ['integration-status'] });
    },
  });

  const testMut = useMutation({
    mutationFn: () => integrationsApi.testConnection(integrationType),
    onSuccess: (resp) => setTestResult(resp.data),
    onError: () => setTestResult({ success: false, error: 'Request failed' }),
  });

  function handleSave() {
    const tokenVal = values['token'] || '';
    if (!tokenVal) { toast.error('Token is required'); return; }
    saveMut.mutate({
      integration_type: integrationType,
      token: tokenVal,
      base_url: values['base_url'] || undefined,
      username: values['username'] || undefined,
    });
  }

  return (
    <div className="space-y-4">
      {fields.map(f => (
        <div key={f.key}>
          <label className="block text-sm font-medium text-gray-600 mb-1">{f.label}</label>
          <div className="relative">
            <input
              type={f.type === 'password' && !showSecrets[f.key] ? 'password' : 'text'}
              value={values[f.key] || ''}
              onChange={e => setValues(prev => ({ ...prev, [f.key]: e.target.value }))}
              placeholder={f.placeholder}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-200 focus:border-indigo-400 outline-none pr-10"
            />
            {f.type === 'password' && (
              <button
                type="button"
                onClick={() => setShowSecrets(prev => ({ ...prev, [f.key]: !prev[f.key] }))}
                className="absolute right-2 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
              >
                {showSecrets[f.key] ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            )}
          </div>
        </div>
      ))}

      {/* Current status */}
      {token && (
        <div className="text-xs text-gray-500 bg-gray-50 p-3 rounded-lg">
          <span className="font-medium">Current:</span>{' '}
          {token.base_url && <span>{token.base_url} · </span>}
          {token.username && <span>{token.username} · </span>}
          {token.is_connected ? (
            <span className="text-green-600 font-medium">Connected</span>
          ) : (
            <span className="text-amber-600 font-medium">Not tested</span>
          )}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-3 pt-2">
        <button onClick={() => testMut.mutate()} disabled={testMut.isPending || !token}
          className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50 transition-colors">
          {testMut.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
          Test Connection
        </button>
        <button onClick={handleSave} disabled={saveMut.isPending}
          className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50 transition-colors">
          {saveMut.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
          Save
        </button>
        {token && (
          <button onClick={() => deleteMut.mutate()} disabled={deleteMut.isPending}
            className="flex items-center gap-2 px-4 py-2 bg-white border border-red-300 rounded-lg text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-50 transition-colors">
            <Trash2 className="w-4 h-4" /> Remove
          </button>
        )}
      </div>

      {/* Test result */}
      {testResult && (
        <div className={`flex items-start gap-3 p-4 rounded-lg border ${
          testResult.success ? 'bg-green-50 border-green-200' : 'bg-red-50 border-red-200'
        }`}>
          {testResult.success
            ? <CheckCircle className="w-5 h-5 text-green-500 mt-0.5" />
            : <XCircle className="w-5 h-5 text-red-500 mt-0.5" />
          }
          <div className="text-sm">
            {testResult.success ? (
              <><p className="font-medium text-green-800">Connected!</p><p className="text-green-700 mt-1">Authenticated as: {testResult.user}</p></>
            ) : (
              <><p className="font-medium text-red-800">Connection failed</p><p className="text-red-700 mt-1">{testResult.error}</p></>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════
//  CONFLUENCE TAB
// ══════════════════════════════════════════════════════════════════

function ConfluenceTab({ token }: { token?: TokenInfo | null }) {
  const [selectedSpace, setSelectedSpace] = useState<string>('');
  const qc = useQueryClient();

  const { data: spaces } = useQuery<ConfluenceSpace[]>({
    queryKey: ['confluence-spaces'],
    queryFn: () => integrationsApi.confluenceSpaces().then(r => r.data),
    enabled: !!token?.is_connected,
  });

  const { data: pages, isLoading: pagesLoading } = useQuery<ConfluencePage[]>({
    queryKey: ['confluence-pages', selectedSpace],
    queryFn: () => integrationsApi.confluencePages(selectedSpace).then(r => r.data),
    enabled: !!selectedSpace,
  });

  const syncMut = useMutation({
    mutationFn: (pageId: string) => integrationsApi.confluenceSyncPage(pageId),
    onSuccess: (resp) => {
      toast.success(`Page synced: ${resp.data.title} (${resp.data.action})`);
    },
    onError: () => toast.error('Sync failed'),
  });

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm">
      <div className="px-6 py-4 border-b border-gray-100">
        <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
          <FileText className="w-5 h-5 text-blue-500" /> Confluence
        </h2>
        <p className="text-sm text-gray-500 mt-1">Connect to Confluence Cloud. Pages can be synced into NexusOps wiki and edited here.</p>
      </div>
      <div className="p-6 space-y-6">
        <TokenForm
          integrationType="confluence"
          token={token}
          fields={[
            { key: 'base_url', label: 'Confluence URL', type: 'text', placeholder: 'https://yourcompany.atlassian.net' },
            { key: 'username', label: 'Email', type: 'text', placeholder: 'you@company.com' },
            { key: 'token', label: 'API Token', type: 'password', placeholder: 'Atlassian API token from id.atlassian.com' },
          ]}
        />

        {/* Browse & Sync */}
        {token?.is_connected && spaces && spaces.length > 0 && (
          <div className="border-t border-gray-100 pt-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-3 flex items-center gap-2">
              <ArrowUpDown className="w-4 h-4" /> Browse & Sync Pages
            </h3>
            <select
              value={selectedSpace}
              onChange={e => setSelectedSpace(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm mb-4"
            >
              <option value="">Select a Confluence space...</option>
              {spaces.map(s => (
                <option key={s.key} value={s.key}>{s.name} ({s.key})</option>
              ))}
            </select>

            {pagesLoading && <Loader2 className="w-5 h-5 animate-spin text-indigo-500" />}
            {pages && pages.length > 0 && (
              <div className="space-y-2 max-h-80 overflow-y-auto">
                {pages.map(p => (
                  <div key={p.id} className="flex items-center justify-between py-2 px-3 border border-gray-100 rounded-lg hover:bg-gray-50">
                    <div>
                      <span className="text-sm font-medium text-gray-900">{p.title}</span>
                      <span className="text-xs text-gray-400 ml-2">v{p.version}</span>
                      {p.last_updated_by && <span className="text-xs text-gray-400 ml-2">by {p.last_updated_by}</span>}
                    </div>
                    <button
                      onClick={() => syncMut.mutate(p.id)}
                      disabled={syncMut.isPending}
                      className="flex items-center gap-1 px-3 py-1 bg-blue-50 text-blue-600 rounded-md text-xs font-medium hover:bg-blue-100 transition-colors"
                    >
                      <Download className="w-3 h-3" /> Sync to Wiki
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════
//  JIRA TAB
// ══════════════════════════════════════════════════════════════════

function JiraTab({ token }: { token?: TokenInfo | null }) {
  const [selectedProject, setSelectedProject] = useState<string>('');

  const { data: projects } = useQuery<JiraProject[]>({
    queryKey: ['jira-projects'],
    queryFn: () => integrationsApi.jiraProjects().then(r => r.data),
    enabled: !!token?.is_connected,
  });

  const { data: issues, isLoading: issuesLoading } = useQuery<JiraIssue[]>({
    queryKey: ['jira-issues', selectedProject],
    queryFn: () => integrationsApi.jiraIssues(selectedProject).then(r => r.data),
    enabled: !!selectedProject,
  });

  const syncMut = useMutation({
    mutationFn: (issueKey: string) => integrationsApi.jiraSyncIssue(issueKey, selectedProject),
    onSuccess: (resp) => {
      toast.success(`Issue synced: ${resp.data.key} (${resp.data.action})`);
    },
    onError: () => toast.error('Sync failed'),
  });

  const priorityColor = (p: string) => {
    const l = p.toLowerCase();
    if (l === 'highest' || l === 'critical') return 'text-red-600 bg-red-50';
    if (l === 'high') return 'text-orange-600 bg-orange-50';
    if (l === 'medium') return 'text-yellow-600 bg-yellow-50';
    return 'text-green-600 bg-green-50';
  };

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm">
      <div className="px-6 py-4 border-b border-gray-100">
        <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
          <GitPullRequest className="w-5 h-5 text-indigo-500" /> Jira
        </h2>
        <p className="text-sm text-gray-500 mt-1">Connect to Jira Cloud. Issues can be synced into NexusOps work items and managed here.</p>
      </div>
      <div className="p-6 space-y-6">
        <TokenForm
          integrationType="jira"
          token={token}
          fields={[
            { key: 'base_url', label: 'Jira URL', type: 'text', placeholder: 'https://yourcompany.atlassian.net' },
            { key: 'username', label: 'Email', type: 'text', placeholder: 'you@company.com' },
            { key: 'token', label: 'API Token', type: 'password', placeholder: 'Atlassian API token from id.atlassian.com' },
          ]}
        />

        {token?.is_connected && projects && projects.length > 0 && (
          <div className="border-t border-gray-100 pt-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-3 flex items-center gap-2">
              <ArrowUpDown className="w-4 h-4" /> Browse & Sync Issues
            </h3>
            <select
              value={selectedProject}
              onChange={e => setSelectedProject(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm mb-4"
            >
              <option value="">Select a Jira project...</option>
              {projects.map(p => (
                <option key={p.key} value={p.key}>{p.name} ({p.key})</option>
              ))}
            </select>

            {issuesLoading && <Loader2 className="w-5 h-5 animate-spin text-indigo-500" />}
            {issues && issues.length > 0 && (
              <div className="space-y-2 max-h-80 overflow-y-auto">
                {issues.map(issue => (
                  <div key={issue.key} className="flex items-center justify-between py-2 px-3 border border-gray-100 rounded-lg hover:bg-gray-50">
                    <div className="flex items-center gap-2 flex-1 min-w-0">
                      <span className="text-xs font-mono font-semibold text-indigo-600 bg-indigo-50 px-2 py-0.5 rounded">{issue.key}</span>
                      <span className="text-sm text-gray-900 truncate">{issue.summary}</span>
                      <span className={`text-xs px-1.5 py-0.5 rounded ${priorityColor(issue.priority)}`}>{issue.priority}</span>
                      <span className="text-xs text-gray-400">{issue.status}</span>
                    </div>
                    <button
                      onClick={() => syncMut.mutate(issue.key)}
                      disabled={syncMut.isPending}
                      className="flex items-center gap-1 px-3 py-1 bg-indigo-50 text-indigo-600 rounded-md text-xs font-medium hover:bg-indigo-100 transition-colors flex-shrink-0 ml-2"
                    >
                      <Download className="w-3 h-3" /> Sync
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════
//  GITHUB TAB
// ══════════════════════════════════════════════════════════════════

function GitHubTab({ token }: { token?: TokenInfo | null }) {
  const qc = useQueryClient();

  const { data: repos } = useQuery<GitHubRepo[]>({
    queryKey: ['github-integration-repos'],
    queryFn: () => integrationsApi.githubRepos().then(r => r.data),
    enabled: !!token?.is_connected,
  });

  const { data: mdRecs, refetch: refetchRecs } = useQuery<MdRec[]>({
    queryKey: ['md-recommendations'],
    queryFn: () => integrationsApi.githubMarkdownRecommendations().then(r => r.data),
    enabled: !!token?.is_connected,
  });

  const scanMut = useMutation({
    mutationFn: (repoFullName: string) => integrationsApi.githubScanMarkdown(repoFullName),
    onSuccess: (resp) => {
      const count = resp.data?.length ?? 0;
      toast.success(`Found ${count} markdown file(s)`);
      refetchRecs();
    },
    onError: () => toast.error('Scan failed'),
  });

  const importMut = useMutation({
    mutationFn: (recId: number) => integrationsApi.githubImportMarkdown(recId),
    onSuccess: (resp) => {
      toast.success(`Imported: ${resp.data.title}`);
      refetchRecs();
    },
    onError: () => toast.error('Import failed'),
  });

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm">
      <div className="px-6 py-4 border-b border-gray-100">
        <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
          <Github className="w-5 h-5 text-gray-800" /> GitHub
        </h2>
        <p className="text-sm text-gray-500 mt-1">Connect via Personal Access Token. Scan repos for .md files and import them as wiki docs.</p>
      </div>
      <div className="p-6 space-y-6">
        <TokenForm
          integrationType="github"
          token={token}
          fields={[
            { key: 'base_url', label: 'API Base URL', type: 'text', placeholder: 'https://api.github.com (or GitHub Enterprise URL)' },
            { key: 'token', label: 'Personal Access Token', type: 'password', placeholder: 'ghp_...' },
          ]}
        />

        {/* Repos & scan */}
        {token?.is_connected && repos && repos.length > 0 && (
          <div className="border-t border-gray-100 pt-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-3 flex items-center gap-2">
              <RefreshCw className="w-4 h-4" /> Your Repositories
            </h3>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {repos.map(repo => (
                <div key={repo.id} className="flex items-center justify-between py-2 px-3 border border-gray-100 rounded-lg hover:bg-gray-50">
                  <div className="flex-1 min-w-0">
                    <span className="text-sm font-medium text-gray-900">{repo.full_name}</span>
                    {repo.language && <span className="text-xs text-gray-400 ml-2">{repo.language}</span>}
                    {repo.description && <p className="text-xs text-gray-500 truncate">{repo.description}</p>}
                  </div>
                  <button
                    onClick={() => scanMut.mutate(repo.full_name)}
                    disabled={scanMut.isPending}
                    className="flex items-center gap-1 px-3 py-1 bg-gray-100 text-gray-700 rounded-md text-xs font-medium hover:bg-gray-200 transition-colors flex-shrink-0 ml-2"
                  >
                    <BookOpen className="w-3 h-3" /> Scan .md files
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Markdown recommendations */}
        {mdRecs && mdRecs.length > 0 && (
          <div className="border-t border-gray-100 pt-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-3 flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-green-600" />
              Markdown Files — Recommended for Wiki Import
            </h3>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {mdRecs.map(rec => (
                <div key={rec.id} className="flex items-center justify-between py-2 px-3 border border-gray-100 rounded-lg hover:bg-gray-50">
                  <div className="flex-1 min-w-0">
                    <span className="text-sm font-medium text-gray-900">{rec.name}</span>
                    <span className="text-xs text-gray-400 ml-2">{rec.repo}</span>
                    <p className="text-xs text-gray-500">{rec.path} · {(rec.size / 1024).toFixed(1)} KB</p>
                  </div>
                  <button
                    onClick={() => importMut.mutate(rec.id)}
                    disabled={importMut.isPending}
                    className="flex items-center gap-1 px-3 py-1 bg-green-50 text-green-700 rounded-md text-xs font-medium hover:bg-green-100 transition-colors flex-shrink-0 ml-2"
                  >
                    <Download className="w-3 h-3" /> Import to Wiki
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

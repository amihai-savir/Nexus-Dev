import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Github, GitPullRequest, AlertTriangle, ExternalLink, Plus } from 'lucide-react';
import toast from 'react-hot-toast';
import { githubApi } from '../services/api';
import type { GitHubRepo, GitHubPR } from '../types';

export default function GitHubPage() {
  const queryClient = useQueryClient();
  const [selectedRepo, setSelectedRepo] = useState<GitHubRepo | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [repoForm, setRepoForm] = useState({
    github_id: '',
    full_name: '',
    name: '',
    owner: '',
    html_url: '',
  });

  const { data: repos = [] } = useQuery({
    queryKey: ['github-repos'],
    queryFn: () => githubApi.getRepos().then((r) => r.data),
  });

  const { data: prs = [] } = useQuery({
    queryKey: ['repo-prs', selectedRepo?.id],
    queryFn: () => githubApi.getRepoPRs(selectedRepo!.id).then((r) => r.data),
    enabled: !!selectedRepo,
  });

  const { data: unlinkedPRs = [] } = useQuery({
    queryKey: ['unlinked-prs'],
    queryFn: () => githubApi.getUnlinkedPRs().then((r) => r.data),
  });

  const registerMutation = useMutation({
    mutationFn: (data: Record<string, unknown>) => githubApi.registerRepo(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['github-repos'] });
      setShowAdd(false);
      toast.success('Repository registered');
    },
    onError: () => toast.error('Failed to register repo'),
  });

  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">GitHub Integration</h1>
          <p className="text-sm text-gray-500 mt-1">Connected repositories, PRs, and traceability</p>
        </div>
        <button onClick={() => setShowAdd(true)} className="btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" /> Register Repo
        </button>
      </div>

      {/* Unlinked PRs Warning */}
      {unlinkedPRs.length > 0 && (
        <div className="bg-yellow-50 border border-yellow-200 rounded-xl p-4 mb-6">
          <div className="flex items-center gap-2 mb-2">
            <AlertTriangle className="w-5 h-5 text-yellow-600" />
            <h3 className="font-semibold text-yellow-800">
              {unlinkedPRs.length} Unlinked PR{unlinkedPRs.length > 1 ? 's' : ''}
            </h3>
          </div>
          <p className="text-sm text-yellow-700">
            These PRs have no linked Story or Bug. Link required before merge.
          </p>
        </div>
      )}

      {/* Register Form */}
      {showAdd && (
        <div className="card mb-6">
          <h3 className="font-semibold mb-3">Register GitHub Repository</h3>
          <form onSubmit={(e) => {
            e.preventDefault();
            registerMutation.mutate({
              ...repoForm,
              github_id: parseInt(repoForm.github_id),
            });
          }}>
            <div className="grid grid-cols-2 gap-3 mb-3">
              <input className="input-field" placeholder="GitHub ID" value={repoForm.github_id} onChange={(e) => setRepoForm({ ...repoForm, github_id: e.target.value })} required />
              <input className="input-field" placeholder="Full name (org/repo)" value={repoForm.full_name} onChange={(e) => setRepoForm({ ...repoForm, full_name: e.target.value })} required />
              <input className="input-field" placeholder="Name" value={repoForm.name} onChange={(e) => setRepoForm({ ...repoForm, name: e.target.value })} required />
              <input className="input-field" placeholder="Owner" value={repoForm.owner} onChange={(e) => setRepoForm({ ...repoForm, owner: e.target.value })} required />
            </div>
            <input className="input-field mb-3" placeholder="HTML URL" value={repoForm.html_url} onChange={(e) => setRepoForm({ ...repoForm, html_url: e.target.value })} required />
            <div className="flex gap-2">
              <button type="submit" className="btn-primary">Register</button>
              <button type="button" onClick={() => setShowAdd(false)} className="btn-secondary">Cancel</button>
            </div>
          </form>
        </div>
      )}

      {/* Repos */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
        {repos.map((repo: GitHubRepo) => (
          <div
            key={repo.id}
            onClick={() => setSelectedRepo(repo)}
            className={`card cursor-pointer transition-all ${selectedRepo?.id === repo.id ? 'border-nexus-500 shadow-md' : 'hover:border-nexus-300'}`}
          >
            <div className="flex items-center gap-3 mb-2">
              <Github className="w-5 h-5 text-gray-700" />
              <h3 className="font-semibold text-gray-900 truncate">{repo.full_name}</h3>
            </div>
            <p className="text-sm text-gray-500 truncate">{repo.description || 'No description'}</p>
            <div className="flex items-center gap-2 mt-3">
              <span className={repo.is_private ? 'badge-yellow' : 'badge-green'}>
                {repo.is_private ? 'Private' : 'Public'}
              </span>
              <a href={repo.html_url} target="_blank" rel="noopener noreferrer" className="text-xs text-nexus-600 hover:underline flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                <ExternalLink className="w-3 h-3" /> View on GitHub
              </a>
            </div>
          </div>
        ))}
        {repos.length === 0 && !showAdd && (
          <p className="text-gray-400 col-span-3 text-center py-12">
            No repositories connected. Register your first repo!
          </p>
        )}
      </div>

      {/* PRs for selected repo */}
      {selectedRepo && (
        <div className="card">
          <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <GitPullRequest className="w-5 h-5 text-nexus-600" />
            Pull Requests — {selectedRepo.full_name}
          </h2>
          {prs.length > 0 ? (
            <div className="space-y-2">
              {prs.map((pr: GitHubPR) => (
                <div key={pr.id} className="flex items-center justify-between py-2 px-3 rounded-lg bg-gray-50">
                  <div className="flex items-center gap-3">
                    <span className="text-sm font-mono text-gray-500">#{pr.number}</span>
                    <span className="text-sm text-gray-900">{pr.title}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    {pr.is_linked ? (
                      <span className="badge-green">Linked</span>
                    ) : (
                      <span className="badge-yellow">Unlinked</span>
                    )}
                    <span className={`badge ${
                      pr.status === 'merged' ? 'badge-purple' :
                      pr.status === 'open' ? 'badge-green' : 'badge-red'
                    }`}>
                      {pr.status}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-gray-400 text-sm">No pull requests for this repository</p>
          )}
        </div>
      )}
    </div>
  );
}

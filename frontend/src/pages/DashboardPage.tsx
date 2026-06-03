import { useQuery } from '@tanstack/react-query';
import {
  FileText, Kanban, GitPullRequest, Link2, Shield,
  AlertTriangle, TrendingUp, Activity, Plug, Github,
  RefreshCw,
} from 'lucide-react';
import { governanceApi, workApi, githubApi, integrationsApi } from '../services/api';

export default function DashboardPage() {
  const { data: health } = useQuery({
    queryKey: ['governance-health', 'NX'],
    queryFn: () => governanceApi.getProjectHealth('NX').then((r) => r.data),
    retry: false,
  });

  const { data: workItems } = useQuery({
    queryKey: ['recent-items'],
    queryFn: () => workApi.getItems({ limit: 5 }).then((r) => r.data),
    retry: false,
  });

  const { data: unlinkedPRs } = useQuery({
    queryKey: ['unlinked-prs'],
    queryFn: () => githubApi.getUnlinkedPRs().then((r) => r.data),
    retry: false,
  });

  const { data: feed } = useQuery({
    queryKey: ['integration-feed'],
    queryFn: () => integrationsApi.dashboardFeed().then((r) => r.data),
    retry: false,
    staleTime: 60_000,
  });

  const stats = [
    {
      label: 'Total Artifacts',
      value: health?.total_artifacts ?? '--',
      icon: FileText,
      color: 'text-blue-600 bg-blue-100',
    },
    {
      label: 'Connected',
      value: health?.connected_artifacts ?? '--',
      icon: Link2,
      color: 'text-green-600 bg-green-100',
    },
    {
      label: 'Orphaned',
      value: health?.orphaned_artifacts ?? '--',
      icon: AlertTriangle,
      color: 'text-yellow-600 bg-yellow-100',
    },
    {
      label: 'Open Alerts',
      value: health?.open_alerts ?? '--',
      icon: Shield,
      color: 'text-red-600 bg-red-100',
    },
  ];

  const connectivityScore = health?.connectivity_score ?? 0;
  const scoreColor =
    connectivityScore >= 0.85 ? 'text-green-600' :
    connectivityScore >= 0.5 ? 'text-yellow-600' : 'text-red-600';

  return (
    <div className="p-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-gray-500 text-sm mt-1">Development intelligence at a glance</p>
      </div>

      {/* Connectivity Health Score */}
      <div className="card mb-8">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-medium text-gray-500 uppercase tracking-wide">
              Connectivity Health Score
            </h2>
            <div className={`text-5xl font-bold mt-2 ${scoreColor}`}>
              {Math.round(connectivityScore * 100)}%
            </div>
            <p className="text-sm text-gray-500 mt-1">
              {connectivityScore >= 0.85 ? 'Excellent — most artifacts are linked' :
               connectivityScore >= 0.5 ? 'Good — some artifacts need linking' :
               'Needs attention — many orphaned artifacts'}
            </p>
          </div>
          <div className="w-32 h-32 relative">
            <svg viewBox="0 0 100 100" className="transform -rotate-90">
              <circle cx="50" cy="50" r="40" fill="none" stroke="#e5e7eb" strokeWidth="8" />
              <circle
                cx="50" cy="50" r="40" fill="none"
                stroke={connectivityScore >= 0.85 ? '#16a34a' : connectivityScore >= 0.5 ? '#ca8a04' : '#dc2626'}
                strokeWidth="8"
                strokeDasharray={`${connectivityScore * 251.2} 251.2`}
                strokeLinecap="round"
              />
            </svg>
            <div className="absolute inset-0 flex items-center justify-center">
              <Activity className={`w-8 h-8 ${scoreColor}`} />
            </div>
          </div>
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {stats.map((stat) => (
          <div key={stat.label} className="card flex items-center gap-4">
            <div className={`p-3 rounded-xl ${stat.color}`}>
              <stat.icon className="w-6 h-6" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{stat.value}</p>
              <p className="text-sm text-gray-500">{stat.label}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent Work Items */}
        <div className="card">
          <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <Kanban className="w-5 h-5 text-nexus-600" />
            Recent Work Items
          </h3>
          {workItems && workItems.length > 0 ? (
            <div className="space-y-3">
              {workItems.map((item: any) => (
                <div key={item.id} className="flex items-center justify-between py-2 border-b border-gray-100 last:border-0">
                  <div className="flex items-center gap-3">
                    <span className="badge-blue">{item.key}</span>
                    <span className="text-sm text-gray-700 truncate max-w-xs">{item.title}</span>
                  </div>
                  <span className={`badge ${
                    item.status === 'done' ? 'badge-green' :
                    item.status === 'in_progress' ? 'badge-blue' :
                    item.status === 'blocked' ? 'badge-red' : 'badge-gray'
                  }`}>
                    {item.status}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-gray-400 text-sm">No work items yet. Create your first item!</p>
          )}
        </div>

        {/* Unlinked PRs */}
        <div className="card">
          <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <GitPullRequest className="w-5 h-5 text-orange-600" />
            Unlinked PRs
          </h3>
          {unlinkedPRs && unlinkedPRs.length > 0 ? (
            <div className="space-y-3">
              {unlinkedPRs.map((pr: any) => (
                <div key={pr.pr_id} className="flex items-center justify-between py-2 border-b border-gray-100 last:border-0">
                  <div>
                    <span className="text-sm font-medium text-gray-900">#{pr.pr_number}</span>
                    <span className="text-sm text-gray-600 ml-2 truncate">{pr.title}</span>
                  </div>
                  <span className="badge-yellow">needs-traceability</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-gray-400 text-sm">All PRs are linked. Great work!</p>
          )}
        </div>
      </div>

      {/* Integration Activity Feed */}
      {feed && feed.items && feed.items.length > 0 && (
        <div className="card mt-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <Plug className="w-5 h-5 text-indigo-600" />
            Integration Activity Feed
            <div className="flex gap-1 ml-auto">
              {feed.confluence_connected && <span className="text-xs bg-blue-100 text-blue-700 px-2 py-0.5 rounded-full">Confluence</span>}
              {feed.jira_connected && <span className="text-xs bg-indigo-100 text-indigo-700 px-2 py-0.5 rounded-full">Jira</span>}
              {feed.github_connected && <span className="text-xs bg-gray-100 text-gray-700 px-2 py-0.5 rounded-full">GitHub</span>}
            </div>
          </h3>
          <div className="space-y-3">
            {feed.items.slice(0, 10).map((item: any, i: number) => (
              <div key={i} className="flex items-center gap-3 py-2 border-b border-gray-100 last:border-0">
                <div className={`w-2 h-2 rounded-full flex-shrink-0 ${
                  item.source === 'confluence' ? 'bg-blue-500' :
                  item.source === 'jira' ? 'bg-indigo-500' : 'bg-gray-700'
                }`} />
                <div className="flex-1 min-w-0">
                  <span className="text-sm font-medium text-gray-900 truncate block">{item.title}</span>
                  {item.subtitle && <span className="text-xs text-gray-500">{item.subtitle}</span>}
                </div>
                <span className="text-xs text-gray-400 flex-shrink-0">
                  {item.updated ? new Date(item.updated).toLocaleDateString() : ''}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

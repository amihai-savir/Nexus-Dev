import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Shield, AlertTriangle, CheckCircle, XCircle, RefreshCw } from 'lucide-react';
import toast from 'react-hot-toast';
import { governanceApi } from '../services/api';
import type { GovernanceAlert } from '../types';

export default function GovernancePage() {
  const queryClient = useQueryClient();

  const { data: alerts = [] } = useQuery({
    queryKey: ['governance-alerts'],
    queryFn: () => governanceApi.getAlerts().then((r) => r.data),
  });

  const { data: rules = [] } = useQuery({
    queryKey: ['governance-rules'],
    queryFn: () => governanceApi.getRules().then((r) => r.data),
  });

  const resolveMutation = useMutation({
    mutationFn: (id: number) => governanceApi.resolveAlert(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['governance-alerts'] });
      toast.success('Alert resolved');
    },
  });

  const stalenessCheckMutation = useMutation({
    mutationFn: () => governanceApi.runStalenessCheck(),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['governance-alerts'] });
      toast.success(res.data.message);
    },
  });

  const severityIcons: Record<string, typeof AlertTriangle> = {
    info: CheckCircle,
    warning: AlertTriangle,
    error: XCircle,
    critical: XCircle,
  };

  const severityColors: Record<string, string> = {
    info: 'text-blue-600',
    warning: 'text-yellow-600',
    error: 'text-red-600',
    critical: 'text-red-800',
  };

  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Governance & Compliance</h1>
          <p className="text-sm text-gray-500 mt-1">Monitor connectivity, staleness, and policy compliance</p>
        </div>
        <button
          onClick={() => stalenessCheckMutation.mutate()}
          disabled={stalenessCheckMutation.isPending}
          className="btn-secondary flex items-center gap-2"
        >
          <RefreshCw className={`w-4 h-4 ${stalenessCheckMutation.isPending ? 'animate-spin' : ''}`} />
          Run Staleness Check
        </button>
      </div>

      {/* Rules */}
      <div className="card mb-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <Shield className="w-5 h-5 text-nexus-600" />
          Active Rules ({rules.length})
        </h2>
        {rules.length > 0 ? (
          <div className="space-y-2">
            {rules.map((rule: any) => (
              <div key={rule.id} className="flex items-center justify-between py-2 px-3 rounded-lg bg-gray-50">
                <div>
                  <span className="font-medium text-gray-900">{rule.name}</span>
                  {rule.description && (
                    <p className="text-sm text-gray-500">{rule.description}</p>
                  )}
                </div>
                <span className={`badge ${rule.enforcement_mode === 'hard' ? 'badge-red' : 'badge-yellow'}`}>
                  {rule.enforcement_mode}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-gray-400 text-sm">No governance rules configured</p>
        )}
      </div>

      {/* Alerts */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <AlertTriangle className="w-5 h-5 text-yellow-600" />
          Alerts ({alerts.length})
        </h2>
        {alerts.length > 0 ? (
          <div className="space-y-3">
            {alerts.map((alert: GovernanceAlert) => {
              const Icon = severityIcons[alert.severity] || AlertTriangle;
              return (
                <div key={alert.id} className="flex items-start gap-3 py-3 px-4 rounded-lg border border-gray-200">
                  <Icon className={`w-5 h-5 mt-0.5 flex-shrink-0 ${severityColors[alert.severity]}`} />
                  <div className="flex-1">
                    <p className="text-sm text-gray-900">{alert.message}</p>
                    <div className="flex items-center gap-3 mt-1 text-xs text-gray-400">
                      <span>{alert.entity_type} #{alert.entity_id}</span>
                      <span>{new Date(alert.created_at).toLocaleDateString()}</span>
                      <span className={`badge ${alert.status === 'open' ? 'badge-yellow' : 'badge-green'}`}>
                        {alert.status}
                      </span>
                    </div>
                  </div>
                  {alert.status === 'open' && (
                    <button
                      onClick={() => resolveMutation.mutate(alert.id)}
                      className="btn-secondary text-xs !py-1 !px-2"
                    >
                      Resolve
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        ) : (
          <p className="text-gray-400 text-sm">No alerts. Everything looks good!</p>
        )}
      </div>
    </div>
  );
}

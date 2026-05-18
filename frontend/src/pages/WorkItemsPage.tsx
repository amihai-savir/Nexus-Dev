import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Filter } from 'lucide-react';
import toast from 'react-hot-toast';
import { workApi } from '../services/api';
import type { WorkItem, WorkItemType, WorkItemPriority } from '../types';

const typeColors: Record<string, string> = {
  initiative: 'badge-purple',
  epic: 'badge-blue',
  feature: 'badge-green',
  story: 'badge-blue',
  subtask: 'badge-gray',
  bug: 'badge-red',
};

const priorityColors: Record<string, string> = {
  critical: 'text-red-700 bg-red-50',
  high: 'text-orange-700 bg-orange-50',
  medium: 'text-yellow-700 bg-yellow-50',
  low: 'text-gray-600 bg-gray-50',
};

const statusColumns = ['backlog', 'todo', 'in_progress', 'in_review', 'done'];

export default function WorkItemsPage() {
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [projectKey, setProjectKey] = useState('NX');
  const [form, setForm] = useState({
    title: '',
    description: '',
    item_type: 'story' as WorkItemType,
    priority: 'medium' as WorkItemPriority,
    project_key: 'NX',
    story_points: '',
  });

  const { data: items = [] } = useQuery({
    queryKey: ['work-items', projectKey],
    queryFn: () => workApi.getItems({ project_key: projectKey, limit: 100 }).then((r) => r.data),
  });

  const createMutation = useMutation({
    mutationFn: (data: Record<string, unknown>) => workApi.createItem(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['work-items'] });
      setShowCreate(false);
      setForm({ ...form, title: '', description: '', story_points: '' });
      toast.success('Work item created');
    },
    onError: () => toast.error('Failed to create item'),
  });

  const transitionMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) => workApi.transitionItem(id, { new_status: status }),
    onSuccess: (res) => {
      if (res.data.blocked) {
        toast.error(`Blocked: ${res.data.violations?.join('; ')}`);
      } else {
        toast.success('Status updated');
      }
      queryClient.invalidateQueries({ queryKey: ['work-items'] });
    },
  });

  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Work Tracker</h1>
          <p className="text-sm text-gray-500 mt-1">Project: {projectKey}</p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" /> New Item
        </button>
      </div>

      {/* Create Form */}
      {showCreate && (
        <div className="card mb-6">
          <h3 className="font-semibold mb-3">Create Work Item</h3>
          <form onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate({
              ...form,
              story_points: form.story_points ? parseInt(form.story_points) : undefined,
            });
          }}>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-3">
              <select className="input-field" value={form.item_type} onChange={(e) => setForm({ ...form, item_type: e.target.value as WorkItemType })}>
                <option value="initiative">Initiative</option>
                <option value="epic">Epic</option>
                <option value="feature">Feature</option>
                <option value="story">Story</option>
                <option value="subtask">Sub-task</option>
                <option value="bug">Bug</option>
              </select>
              <select className="input-field" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value as WorkItemPriority })}>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <input className="input-field" type="number" placeholder="Story Points" value={form.story_points} onChange={(e) => setForm({ ...form, story_points: e.target.value })} />
            </div>
            <input className="input-field mb-2" placeholder="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />
            <textarea className="input-field mb-3 h-20" placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            <div className="flex gap-2">
              <button type="submit" className="btn-primary">Create</button>
              <button type="button" onClick={() => setShowCreate(false)} className="btn-secondary">Cancel</button>
            </div>
          </form>
        </div>
      )}

      {/* Board View */}
      <div className="flex gap-4 overflow-x-auto pb-4">
        {statusColumns.map((status) => {
          const columnItems = items.filter((i: WorkItem) => i.status === status);
          return (
            <div key={status} className="flex-shrink-0 w-72">
              <div className="flex items-center justify-between mb-3 px-1">
                <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wide">
                  {status.replace('_', ' ')}
                </h3>
                <span className="badge-gray">{columnItems.length}</span>
              </div>
              <div className="space-y-2">
                {columnItems.map((item: WorkItem) => (
                  <div key={item.id} className="card !p-4 hover:shadow-md transition-shadow">
                    <div className="flex items-center justify-between mb-2">
                      <span className={typeColors[item.item_type] || 'badge-gray'}>{item.item_type}</span>
                      <span className="text-xs text-gray-400">{item.key}</span>
                    </div>
                    <h4 className="text-sm font-medium text-gray-900 mb-2">{item.title}</h4>
                    <div className="flex items-center justify-between">
                      <span className={`badge ${priorityColors[item.priority] || ''}`}>{item.priority}</span>
                      {item.story_points && (
                        <span className="text-xs font-medium text-nexus-600 bg-nexus-50 px-2 py-0.5 rounded-full">
                          {item.story_points} SP
                        </span>
                      )}
                    </div>
                    <div className="flex items-center justify-between mt-2 pt-2 border-t border-gray-100">
                      <span className="text-xs text-gray-400">
                        Score: {Math.round(item.connection_score * 100)}%
                      </span>
                      {status !== 'done' && (
                        <select
                          className="text-xs border rounded px-1 py-0.5"
                          value=""
                          onChange={(e) => {
                            if (e.target.value) {
                              transitionMutation.mutate({ id: item.id, status: e.target.value });
                            }
                          }}
                        >
                          <option value="">Move to...</option>
                          {statusColumns.filter(s => s !== status).map(s => (
                            <option key={s} value={s}>{s.replace('_', ' ')}</option>
                          ))}
                        </select>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

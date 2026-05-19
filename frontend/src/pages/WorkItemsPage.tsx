import { useState, useCallback, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Plus, ChevronRight, ChevronDown, GitBranch, LayoutList, Columns3, MessageSquare,
  Paperclip, Eye, Link2, Activity, X, Bug, Lightbulb, Target, Layers, Bookmark,
  CheckSquare, ListTodo, AlertTriangle, Sparkles, Wand2, Split, FileCheck,
  Calendar, Clock, User, Save, Tag, Hash, BarChart3, Flag,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { workApi, aiApi } from '../services/api';
import type {
  WorkItem, WorkItemType, WorkItemPriority, HierarchyNode, WorkItemDetail,
  WorkItemComment, ActivityEntry,
} from '../types';

// ── Constants ───────────────────────────────────────────────────

const TYPE_META: Record<string, { label: string; color: string; icon: React.ElementType; allowedParent: string[] }> = {
  theme:      { label: 'Theme',      color: 'bg-purple-100 text-purple-700', icon: Layers,       allowedParent: [] },
  initiative: { label: 'Initiative', color: 'bg-indigo-100 text-indigo-700', icon: Target,       allowedParent: ['theme'] },
  epic:       { label: 'Epic',       color: 'bg-blue-100 text-blue-700',     icon: Bookmark,     allowedParent: ['initiative'] },
  feature:    { label: 'Feature',    color: 'bg-green-100 text-green-700',   icon: Lightbulb,    allowedParent: ['epic'] },
  story:      { label: 'Story',      color: 'bg-sky-100 text-sky-700',       icon: ListTodo,     allowedParent: ['feature'] },
  bug:        { label: 'Bug',        color: 'bg-red-100 text-red-700',       icon: Bug,          allowedParent: ['feature'] },
  task:       { label: 'Task',       color: 'bg-gray-100 text-gray-700',     icon: CheckSquare,  allowedParent: ['story', 'bug'] },
  subtask:    { label: 'Sub-task',   color: 'bg-gray-50 text-gray-500',      icon: CheckSquare,  allowedParent: ['task'] },
};

const PRIORITY_COLORS: Record<string, string> = {
  critical: 'text-red-700 bg-red-50 border-red-200',
  high: 'text-orange-700 bg-orange-50 border-orange-200',
  medium: 'text-yellow-700 bg-yellow-50 border-yellow-200',
  low: 'text-gray-600 bg-gray-50 border-gray-200',
};

const STATUS_COLORS: Record<string, string> = {
  backlog: 'bg-gray-100 text-gray-600',
  todo: 'bg-blue-50 text-blue-600',
  in_progress: 'bg-amber-50 text-amber-700',
  in_review: 'bg-purple-50 text-purple-600',
  testing: 'bg-cyan-50 text-cyan-700',
  done: 'bg-green-50 text-green-700',
  blocked: 'bg-red-50 text-red-700',
  cancelled: 'bg-gray-200 text-gray-500 line-through',
  active: 'bg-green-100 text-green-700',
  paused: 'bg-yellow-100 text-yellow-700',
};

const STATUS_COLUMNS = ['backlog', 'todo', 'in_progress', 'in_review', 'done'];

type ViewMode = 'hierarchy' | 'board' | 'list';

// ── Helper Components ───────────────────────────────────────────

function TypeBadge({ type }: { type: string }) {
  const meta = TYPE_META[type] || { label: type, color: 'bg-gray-100 text-gray-600', icon: ListTodo };
  const Icon = meta.icon;
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${meta.color}`}>
      <Icon className="w-3 h-3" /> {meta.label}
    </span>
  );
}

function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${STATUS_COLORS[status] || 'bg-gray-100'}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
}

function PriorityBadge({ priority }: { priority: string }) {
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-medium border ${PRIORITY_COLORS[priority] || ''}`}>
      {priority}
    </span>
  );
}

function ProgressBar({ pct }: { pct: number }) {
  return (
    <div className="w-full bg-gray-200 rounded-full h-1.5">
      <div
        className={`h-1.5 rounded-full ${pct >= 100 ? 'bg-green-500' : pct > 50 ? 'bg-blue-500' : 'bg-amber-400'}`}
        style={{ width: `${Math.min(pct, 100)}%` }}
      />
    </div>
  );
}

// ── Hierarchy Tree Node ─────────────────────────────────────────

function TreeNode({ node, onSelect, depth = 0 }: {
  node: HierarchyNode;
  onSelect: (id: number) => void;
  depth?: number;
}) {
  const [expanded, setExpanded] = useState(depth < 2);
  const hasChildren = node.children && node.children.length > 0;

  return (
    <div>
      <div
        className="flex items-center gap-2 py-1.5 px-2 hover:bg-gray-50 rounded cursor-pointer group"
        style={{ paddingLeft: `${depth * 20 + 8}px` }}
        onClick={() => onSelect(node.id)}
      >
        {hasChildren ? (
          <button
            onClick={(e) => { e.stopPropagation(); setExpanded(!expanded); }}
            className="p-0.5 hover:bg-gray-200 rounded"
          >
            {expanded ? <ChevronDown className="w-3.5 h-3.5 text-gray-500" /> : <ChevronRight className="w-3.5 h-3.5 text-gray-500" />}
          </button>
        ) : (
          <span className="w-4" />
        )}
        <TypeBadge type={node.item_type} />
        <span className="text-xs text-gray-400 font-mono">{node.key}</span>
        <span className="text-sm text-gray-900 flex-1 truncate">{node.title}</span>
        <StatusBadge status={node.status} />
        {node.story_points != null && (
          <span className="text-xs font-medium text-indigo-600 bg-indigo-50 px-1.5 py-0.5 rounded">{node.story_points} SP</span>
        )}
        {node.progress_pct > 0 && (
          <div className="w-16"><ProgressBar pct={node.progress_pct} /></div>
        )}
      </div>
      {expanded && hasChildren && node.children.map((child) => (
        <TreeNode key={child.id} node={child} onSelect={onSelect} depth={depth + 1} />
      ))}
    </div>
  );
}

// ── AI Assistant Panel ──────────────────────────────────────────

function AIPanel({ detail, onUpdate }: { detail: WorkItemDetail; onUpdate: () => void }) {
  const [expanded, setExpanded] = useState(false);
  const [aiResult, setAiResult] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(false);

  const childTypeMap: Record<string, string> = {
    theme: 'initiative', initiative: 'epic', epic: 'feature',
    feature: 'story', story: 'task', bug: 'task',
  };
  const targetChildType = childTypeMap[detail.item_type] || 'task';

  const run = async (fn: () => Promise<any>, label: string) => {
    setLoading(true);
    setAiResult(null);
    try {
      const res = await fn();
      setAiResult(res.data);
      toast.success(`${label} complete`);
    } catch {
      toast.error(`${label} failed`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="border border-indigo-200 rounded-lg bg-indigo-50/50">
      <button
        className="w-full flex items-center justify-between p-3 text-sm font-semibold text-indigo-700"
        onClick={() => setExpanded(!expanded)}
      >
        <span className="flex items-center gap-1.5"><Sparkles className="w-4 h-4" /> AI Assistant</span>
        {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
      </button>

      {expanded && (
        <div className="px-3 pb-3 space-y-2">
          <div className="flex flex-wrap gap-2">
            <button
              className="flex items-center gap-1 px-2.5 py-1 rounded-md bg-white border border-indigo-200 text-xs font-medium text-indigo-700 hover:bg-indigo-100 transition-colors disabled:opacity-50"
              disabled={loading}
              onClick={() => run(
                () => aiApi.writeStory(detail.title, detail.description || '', detail.item_type),
                'Write Story',
              )}
            >
              <Wand2 className="w-3 h-3" /> Write Story
            </button>
            <button
              className="flex items-center gap-1 px-2.5 py-1 rounded-md bg-white border border-indigo-200 text-xs font-medium text-indigo-700 hover:bg-indigo-100 transition-colors disabled:opacity-50"
              disabled={loading}
              onClick={() => run(
                () => aiApi.generateAC(detail.title, detail.description || ''),
                'Generate AC',
              )}
            >
              <FileCheck className="w-3 h-3" /> Generate AC
            </button>
            <button
              className="flex items-center gap-1 px-2.5 py-1 rounded-md bg-white border border-indigo-200 text-xs font-medium text-indigo-700 hover:bg-indigo-100 transition-colors disabled:opacity-50"
              disabled={loading}
              onClick={() => run(
                () => aiApi.decompose(detail.title, detail.description || '', detail.item_type, targetChildType),
                'Decompose',
              )}
            >
              <Split className="w-3 h-3" /> Decompose
            </button>
            <button
              className="flex items-center gap-1 px-2.5 py-1 rounded-md bg-white border border-indigo-200 text-xs font-medium text-indigo-700 hover:bg-indigo-100 transition-colors disabled:opacity-50"
              disabled={loading}
              onClick={() => run(
                () => aiApi.suggestImprovements(detail.title, detail.description || '', detail.item_type),
                'Suggest Improvements',
              )}
            >
              <Lightbulb className="w-3 h-3" /> Improve
            </button>
          </div>

          {loading && (
            <div className="text-xs text-indigo-500 animate-pulse py-2">AI is thinking...</div>
          )}

          {aiResult && (
            <div className="bg-white border border-indigo-200 rounded-md p-3 text-sm space-y-2 max-h-64 overflow-y-auto">
              {/* Write Story result */}
              {aiResult.description && (
                <div><span className="font-medium text-gray-700">Description:</span> <span className="text-gray-600">{String(aiResult.description)}</span></div>
              )}
              {aiResult.acceptance_criteria && typeof aiResult.acceptance_criteria === 'string' && (
                <div>
                  <span className="font-medium text-gray-700">Acceptance Criteria:</span>
                  <pre className="text-xs text-gray-600 whitespace-pre-wrap bg-gray-50 p-2 rounded mt-1">{String(aiResult.acceptance_criteria)}</pre>
                </div>
              )}
              {aiResult.definition_of_done && Array.isArray(aiResult.definition_of_done) && (
                <div>
                  <span className="font-medium text-gray-700">Definition of Done:</span>
                  <ul className="list-disc list-inside text-xs text-gray-600 mt-1">
                    {(aiResult.definition_of_done as string[]).map((d, i) => <li key={i}>{d}</li>)}
                  </ul>
                </div>
              )}
              {aiResult.story_points_suggestion != null && (
                <div className="text-xs"><span className="font-medium text-gray-700">SP suggestion:</span> {String(aiResult.story_points_suggestion)}</div>
              )}
              {/* Decompose result */}
              {aiResult.children && Array.isArray(aiResult.children) && (
                <div>
                  <span className="font-medium text-gray-700">Suggested Children:</span>
                  <div className="space-y-1 mt-1">
                    {(aiResult.children as Array<{title: string; description: string; story_points_suggestion: number}>).map((c, i) => (
                      <div key={i} className="bg-gray-50 rounded p-2 text-xs">
                        <div className="font-medium text-gray-800">{c.title}</div>
                        <div className="text-gray-500">{c.description} &middot; ~{c.story_points_suggestion} SP</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {/* Improve result */}
              {aiResult.improved_title && (
                <div><span className="font-medium text-gray-700">Improved Title:</span> <span className="text-gray-600">{String(aiResult.improved_title)}</span></div>
              )}
              {aiResult.improved_description && (
                <div><span className="font-medium text-gray-700">Improved Description:</span> <span className="text-gray-600">{String(aiResult.improved_description)}</span></div>
              )}
              {aiResult.suggestions && Array.isArray(aiResult.suggestions) && (
                <div>
                  <span className="font-medium text-gray-700">Suggestions:</span>
                  <ul className="list-disc list-inside text-xs text-gray-600 mt-1">
                    {(aiResult.suggestions as string[]).map((s, i) => <li key={i}>{s}</li>)}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── Editable Field Helpers ───────────────────────────────────────

function FieldRow({ icon: Icon, label, children }: { icon: React.ElementType; label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start gap-2 py-1.5">
      <Icon className="w-3.5 h-3.5 text-gray-400 mt-0.5 flex-shrink-0" />
      <span className="text-xs font-medium text-gray-500 w-28 flex-shrink-0">{label}</span>
      <div className="flex-1 text-sm text-gray-800 min-w-0">{children}</div>
    </div>
  );
}

// ── Item Detail Panel ───────────────────────────────────────────

function DetailPanel({ itemId, onClose }: { itemId: number; onClose: () => void }) {
  const queryClient = useQueryClient();
  const { data: detail } = useQuery({
    queryKey: ['work-item-detail', itemId],
    queryFn: () => workApi.getItemDetail(itemId).then(r => r.data as WorkItemDetail),
  });
  const [commentBody, setCommentBody] = useState('');
  const [activeTab, setActiveTab] = useState<'details' | 'comments' | 'activity' | 'ai'>('details');
  const [editing, setEditing] = useState<Record<string, boolean>>({});
  const [editValues, setEditValues] = useState<Record<string, any>>({});
  const [dirty, setDirty] = useState(false);

  // Sync edit values from detail
  useEffect(() => {
    if (detail && !dirty) {
      setEditValues({
        title: detail.title,
        description: detail.description || '',
        status: detail.status,
        priority: detail.priority,
        assignee_id: detail.assignee_id || '',
        story_points: detail.story_points ?? '',
        start_date: detail.start_date?.split('T')[0] || '',
        due_date: detail.due_date?.split('T')[0] || '',
        time_estimate_minutes: detail.time_estimate_minutes ?? '',
        time_logged_minutes: detail.time_logged_minutes ?? 0,
        acceptance_criteria: detail.acceptance_criteria || '',
        strategic_objective: detail.strategic_objective || '',
        problem_statement: detail.problem_statement || '',
        business_value_statement: detail.business_value_statement || '',
        user_value_statement: detail.user_value_statement || '',
        severity: detail.severity || '',
        environment: detail.environment || '',
        browser_os: detail.browser_os || '',
        root_cause: detail.root_cause || '',
        product_area: detail.product_area || '',
        risk_level: detail.risk_level || '',
        labels: (detail.labels || []).join(', '),
        target_quarter: detail.target_quarter || '',
        release_version: detail.release_version || '',
        fix_version: detail.fix_version || '',
      });
    }
  }, [detail, dirty]);

  const updateMutation = useMutation({
    mutationFn: (data: Record<string, unknown>) => workApi.updateItem(itemId, data),
    onSuccess: () => {
      toast.success('Saved');
      setDirty(false);
      setEditing({});
      queryClient.invalidateQueries({ queryKey: ['work-item-detail', itemId] });
      queryClient.invalidateQueries({ queryKey: ['work-items'] });
      queryClient.invalidateQueries({ queryKey: ['work-hierarchy'] });
    },
    onError: () => toast.error('Save failed'),
  });

  const addCommentMutation = useMutation({
    mutationFn: (body: string) => workApi.addComment(itemId, { body }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['work-item-detail', itemId] });
      setCommentBody('');
      toast.success('Comment added');
    },
  });

  const handleSave = () => {
    const payload: Record<string, unknown> = {};
    if (editValues.title !== detail?.title) payload.title = editValues.title;
    if (editValues.description !== (detail?.description || '')) payload.description = editValues.description;
    if (editValues.priority !== detail?.priority) payload.priority = editValues.priority;
    if (editValues.assignee_id && editValues.assignee_id !== detail?.assignee_id) payload.assignee_id = Number(editValues.assignee_id);
    if (editValues.story_points !== '' && editValues.story_points !== detail?.story_points) payload.story_points = Number(editValues.story_points);
    if (editValues.start_date && editValues.start_date !== detail?.start_date?.split('T')[0]) payload.start_date = editValues.start_date;
    if (editValues.due_date && editValues.due_date !== detail?.due_date?.split('T')[0]) payload.due_date = editValues.due_date;
    if (editValues.time_estimate_minutes !== '' && editValues.time_estimate_minutes !== detail?.time_estimate_minutes) payload.time_estimate_minutes = Number(editValues.time_estimate_minutes);
    if (editValues.acceptance_criteria !== (detail?.acceptance_criteria || '')) payload.acceptance_criteria = editValues.acceptance_criteria;
    if (editValues.strategic_objective !== (detail?.strategic_objective || '')) payload.strategic_objective = editValues.strategic_objective;
    if (editValues.problem_statement !== (detail?.problem_statement || '')) payload.problem_statement = editValues.problem_statement;
    if (editValues.business_value_statement !== (detail?.business_value_statement || '')) payload.business_value_statement = editValues.business_value_statement;
    if (editValues.severity !== (detail?.severity || '')) payload.severity = editValues.severity || null;
    if (editValues.environment !== (detail?.environment || '')) payload.environment = editValues.environment;
    if (editValues.product_area !== (detail?.product_area || '')) payload.product_area = editValues.product_area;
    if (editValues.risk_level !== (detail?.risk_level || '')) payload.risk_level = editValues.risk_level || null;
    if (editValues.labels !== (detail?.labels || []).join(', ')) {
      payload.labels = editValues.labels.split(',').map((l: string) => l.trim()).filter(Boolean);
    }
    if (editValues.target_quarter !== (detail?.target_quarter || '')) payload.target_quarter = editValues.target_quarter;
    if (editValues.release_version !== (detail?.release_version || '')) payload.release_version = editValues.release_version;

    if (Object.keys(payload).length === 0) {
      toast('No changes');
      return;
    }
    updateMutation.mutate(payload);
  };

  const handleStatusTransition = (newStatus: string) => {
    workApi.transitionItem(itemId, { new_status: newStatus }).then((r) => {
      if (r.data.blocked) {
        toast.error(`Blocked: ${r.data.violations?.join('; ')}`);
      } else {
        toast.success('Status updated');
        queryClient.invalidateQueries({ queryKey: ['work-item-detail', itemId] });
        queryClient.invalidateQueries({ queryKey: ['work-items'] });
        queryClient.invalidateQueries({ queryKey: ['work-hierarchy'] });
      }
    });
  };

  const ev = (field: string, value: any) => {
    setEditValues(prev => ({ ...prev, [field]: value }));
    setDirty(true);
  };

  if (!detail) return <div className="fixed inset-y-0 right-0 w-[640px] bg-white shadow-2xl border-l border-gray-200 z-50 flex items-center justify-center text-gray-400">Loading...</div>;

  const statuses = ['backlog', 'todo', 'in_progress', 'in_review', 'testing', 'done', 'blocked', 'cancelled'];

  return (
    <div className="fixed inset-y-0 right-0 w-[640px] bg-white shadow-2xl border-l border-gray-200 z-50 flex flex-col">
      {/* Header */}
      <div className="sticky top-0 bg-white border-b border-gray-200 px-5 py-3 flex items-center justify-between z-10">
        <div className="flex items-center gap-2">
          <TypeBadge type={detail.item_type} />
          <span className="font-mono text-sm text-gray-500">{detail.key}</span>
          {dirty && <span className="text-xs text-amber-600 bg-amber-50 px-2 py-0.5 rounded-full">unsaved</span>}
        </div>
        <div className="flex items-center gap-2">
          {dirty && (
            <button onClick={handleSave} className="btn-primary text-xs flex items-center gap-1 px-3 py-1.5" disabled={updateMutation.isPending}>
              <Save className="w-3.5 h-3.5" /> {updateMutation.isPending ? 'Saving...' : 'Save'}
            </button>
          )}
          <button onClick={onClose} className="p-1.5 hover:bg-gray-100 rounded-lg"><X className="w-5 h-5" /></button>
        </div>
      </div>

      {/* Title (always editable) */}
      <div className="px-5 pt-4 pb-2">
        <input
          className="w-full text-xl font-bold text-gray-900 border-none outline-none bg-transparent placeholder-gray-300"
          value={editValues.title || ''}
          onChange={(e) => ev('title', e.target.value)}
          placeholder="Title"
        />
      </div>

      {/* Tabs */}
      <div className="px-5 border-b border-gray-200 flex gap-4">
        {([
          ['details', 'Details'],
          ['comments', `Comments (${detail.comments?.length || 0})`],
          ['activity', 'Activity'],
          ['ai', 'AI'],
        ] as [string, string][]).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setActiveTab(key as typeof activeTab)}
            className={`pb-2.5 text-sm font-medium border-b-2 transition-colors ${
              activeTab === key ? 'border-indigo-600 text-indigo-700' : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      <div className="flex-1 overflow-y-auto">
        {activeTab === 'details' && (
          <div className="p-5 space-y-4">
            {/* Status + Priority row */}
            <div className="flex gap-3">
              <div className="flex-1">
                <label className="text-xs font-medium text-gray-500 mb-1 block">Status</label>
                <select
                  className="input-field w-full text-sm"
                  value={detail.status}
                  onChange={(e) => handleStatusTransition(e.target.value)}
                >
                  {statuses.map(s => <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>)}
                </select>
              </div>
              <div className="flex-1">
                <label className="text-xs font-medium text-gray-500 mb-1 block">Priority</label>
                <select className="input-field w-full text-sm" value={editValues.priority} onChange={(e) => ev('priority', e.target.value)}>
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
              </div>
            </div>

            {/* Progress */}
            {detail.progress_pct > 0 && (
              <div>
                <label className="text-xs font-medium text-gray-500 mb-1 block">Progress: {detail.progress_pct}%</label>
                <ProgressBar pct={detail.progress_pct} />
              </div>
            )}

            {/* Key fields */}
            <div className="bg-gray-50 rounded-lg p-3 space-y-0.5">
              <FieldRow icon={User} label="Assignee">
                <input className="border-none bg-transparent outline-none text-sm w-full" type="number" placeholder="User ID" value={editValues.assignee_id} onChange={(e) => ev('assignee_id', e.target.value)} />
              </FieldRow>
              <FieldRow icon={User} label="Reporter">
                <span className="text-gray-600">User #{detail.reporter_id}</span>
              </FieldRow>
              <FieldRow icon={Hash} label="Story Points">
                <input className="border-none bg-transparent outline-none text-sm w-16" type="number" placeholder="SP" value={editValues.story_points} onChange={(e) => ev('story_points', e.target.value)} />
              </FieldRow>
              <FieldRow icon={Calendar} label="Start Date">
                <input className="border-none bg-transparent outline-none text-sm" type="date" value={editValues.start_date} onChange={(e) => ev('start_date', e.target.value)} />
              </FieldRow>
              <FieldRow icon={Calendar} label="Due Date">
                <input className="border-none bg-transparent outline-none text-sm" type="date" value={editValues.due_date} onChange={(e) => ev('due_date', e.target.value)} />
              </FieldRow>
              <FieldRow icon={Clock} label="Estimate (min)">
                <input className="border-none bg-transparent outline-none text-sm w-20" type="number" placeholder="Minutes" value={editValues.time_estimate_minutes} onChange={(e) => ev('time_estimate_minutes', e.target.value)} />
              </FieldRow>
              <FieldRow icon={Clock} label="Time Logged">
                <span className="text-gray-600">{detail.time_logged_minutes || 0} min</span>
              </FieldRow>
              <FieldRow icon={Tag} label="Labels">
                <input className="border-none bg-transparent outline-none text-sm w-full" placeholder="label1, label2" value={editValues.labels} onChange={(e) => ev('labels', e.target.value)} />
              </FieldRow>
              <FieldRow icon={Flag} label="Risk Level">
                <select className="border-none bg-transparent outline-none text-sm" value={editValues.risk_level} onChange={(e) => ev('risk_level', e.target.value)}>
                  <option value="">None</option>
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </select>
              </FieldRow>
              <FieldRow icon={BarChart3} label="Target Quarter">
                <input className="border-none bg-transparent outline-none text-sm" placeholder="e.g. Q3 2026" value={editValues.target_quarter} onChange={(e) => ev('target_quarter', e.target.value)} />
              </FieldRow>
              <FieldRow icon={Tag} label="Release">
                <input className="border-none bg-transparent outline-none text-sm" placeholder="v1.0.0" value={editValues.release_version} onChange={(e) => ev('release_version', e.target.value)} />
              </FieldRow>
              {detail.item_type === 'bug' && (
                <>
                  <FieldRow icon={AlertTriangle} label="Severity">
                    <select className="border-none bg-transparent outline-none text-sm" value={editValues.severity} onChange={(e) => ev('severity', e.target.value)}>
                      <option value="">None</option>
                      <option value="critical">Critical</option>
                      <option value="major">Major</option>
                      <option value="minor">Minor</option>
                      <option value="trivial">Trivial</option>
                    </select>
                  </FieldRow>
                  <FieldRow icon={ListTodo} label="Environment">
                    <input className="border-none bg-transparent outline-none text-sm w-full" placeholder="Production, Staging..." value={editValues.environment} onChange={(e) => ev('environment', e.target.value)} />
                  </FieldRow>
                </>
              )}
              <FieldRow icon={Layers} label="Product Area">
                <input className="border-none bg-transparent outline-none text-sm w-full" placeholder="Area" value={editValues.product_area} onChange={(e) => ev('product_area', e.target.value)} />
              </FieldRow>
            </div>

            {/* Description */}
            <div>
              <label className="text-xs font-medium text-gray-500 mb-1 block">Description</label>
              <textarea
                className="input-field w-full h-24 text-sm"
                placeholder="Describe the work item..."
                value={editValues.description}
                onChange={(e) => ev('description', e.target.value)}
              />
            </div>

            {/* Acceptance Criteria */}
            {['story', 'bug', 'feature'].includes(detail.item_type) && (
              <div>
                <label className="text-xs font-medium text-gray-500 mb-1 block">Acceptance Criteria</label>
                <textarea
                  className="input-field w-full h-20 text-sm"
                  placeholder="Given... When... Then..."
                  value={editValues.acceptance_criteria}
                  onChange={(e) => ev('acceptance_criteria', e.target.value)}
                />
              </div>
            )}

            {/* Strategic fields for high-level items */}
            {['theme', 'initiative', 'epic'].includes(detail.item_type) && (
              <>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">Strategic Objective</label>
                  <textarea className="input-field w-full h-16 text-sm" value={editValues.strategic_objective} onChange={(e) => ev('strategic_objective', e.target.value)} placeholder="What strategic goal does this serve?" />
                </div>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">Business Value</label>
                  <textarea className="input-field w-full h-16 text-sm" value={editValues.business_value_statement} onChange={(e) => ev('business_value_statement', e.target.value)} placeholder="What value does this deliver?" />
                </div>
                <div>
                  <label className="text-xs font-medium text-gray-500 mb-1 block">Problem Statement</label>
                  <textarea className="input-field w-full h-16 text-sm" value={editValues.problem_statement} onChange={(e) => ev('problem_statement', e.target.value)} placeholder="What problem are we solving?" />
                </div>
              </>
            )}

            {/* Children */}
            {detail.children && detail.children.length > 0 && (
              <div>
                <h3 className="text-xs font-semibold text-gray-500 mb-2 flex items-center gap-1 uppercase tracking-wide">
                  <GitBranch className="w-3.5 h-3.5" /> Children ({detail.children.length})
                </h3>
                <div className="space-y-1">
                  {detail.children.map((child: WorkItem) => (
                    <div key={child.id} className="flex items-center gap-2 py-1.5 px-2 bg-gray-50 rounded text-sm">
                      <TypeBadge type={child.item_type} />
                      <span className="text-gray-400 font-mono text-xs">{child.key}</span>
                      <span className="flex-1 truncate">{child.title}</span>
                      <StatusBadge status={child.status} />
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Meta */}
            <div className="text-xs text-gray-400 space-y-1 pt-3 border-t">
              <div>Created: {new Date(detail.created_at).toLocaleString()}</div>
              <div>Updated: {new Date(detail.updated_at).toLocaleString()}</div>
              {detail.resolved_at && <div>Resolved: {new Date(detail.resolved_at).toLocaleString()}</div>}
              {detail.watchers && detail.watchers.length > 0 && (
                <div className="flex items-center gap-1"><Eye className="w-3 h-3" /> {detail.watchers.length} watcher(s)</div>
              )}
            </div>
          </div>
        )}

        {activeTab === 'comments' && (
          <div className="p-5 space-y-3">
            <div className="space-y-2">
              {(detail.comments || []).map((c: WorkItemComment) => (
                <div key={c.id} className="bg-gray-50 rounded-lg p-3 text-sm">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-medium text-gray-700">User #{c.author_id}</span>
                    <span className="text-xs text-gray-400">{new Date(c.created_at).toLocaleString()}</span>
                  </div>
                  <div className="text-gray-600 whitespace-pre-wrap">{c.body}</div>
                </div>
              ))}
              {(!detail.comments || detail.comments.length === 0) && (
                <div className="text-sm text-gray-400 py-4 text-center">No comments yet</div>
              )}
            </div>
            <form
              className="flex gap-2"
              onSubmit={(e) => { e.preventDefault(); if (commentBody.trim()) addCommentMutation.mutate(commentBody); }}
            >
              <input className="flex-1 border rounded-lg px-3 py-2 text-sm" placeholder="Add a comment..." value={commentBody} onChange={(e) => setCommentBody(e.target.value)} />
              <button type="submit" className="btn-primary text-sm px-4 py-2">Post</button>
            </form>
          </div>
        )}

        {activeTab === 'activity' && (
          <div className="p-5">
            {detail.activity_list && detail.activity_list.length > 0 ? (
              <div className="space-y-2">
                {detail.activity_list.map((a: ActivityEntry) => (
                  <div key={a.id} className="flex gap-3 text-xs py-2 border-b border-gray-50">
                    <span className="text-gray-400 flex-shrink-0 w-36">{new Date(a.created_at).toLocaleString()}</span>
                    <div className="flex-1">
                      <span className="font-medium text-gray-700">{a.field_changed}</span>
                      {a.old_value && <span className="ml-2 line-through text-red-400">{a.old_value}</span>}
                      {a.new_value && <span className="ml-2 text-green-600">&rarr; {a.new_value}</span>}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-sm text-gray-400 py-8 text-center">No activity recorded</div>
            )}
          </div>
        )}

        {activeTab === 'ai' && (
          <div className="p-5">
            <AIPanel detail={detail} onUpdate={() => queryClient.invalidateQueries({ queryKey: ['work-item-detail', itemId] })} />
          </div>
        )}
      </div>
    </div>
  );
}

// ── Create Item Modal ───────────────────────────────────────────

function CreateItemModal({ projectKey, parentItem, onClose, onCreated }: {
  projectKey: string;
  parentItem?: WorkItem | null;
  onClose: () => void;
  onCreated: () => void;
}) {
  const inferredType = parentItem
    ? (() => {
        const childMap: Record<string, string> = {
          theme: 'initiative', initiative: 'epic', epic: 'feature',
          feature: 'story', story: 'task', bug: 'task', task: 'subtask',
        };
        return childMap[parentItem.item_type] || 'story';
      })()
    : 'theme';

  const [form, setForm] = useState({
    title: '',
    description: '',
    item_type: inferredType as WorkItemType,
    priority: 'medium' as WorkItemPriority,
    story_points: '',
    acceptance_criteria: '',
    assignee_id: '',
    start_date: '',
    due_date: '',
    labels: '',
    severity: '',
    product_area: '',
    risk_level: '',
    target_quarter: '',
    strategic_objective: '',
    time_estimate_minutes: '',
  });

  const createMutation = useMutation({
    mutationFn: (data: Record<string, unknown>) => workApi.createItem(data),
    onSuccess: () => {
      toast.success('Work item created');
      onCreated();
      onClose();
    },
    onError: (err: any) => {
      const msg = err?.response?.data?.detail || 'Failed to create item';
      toast.error(msg);
    },
  });

  const allowedTypes = parentItem
    ? Object.entries(TYPE_META).filter(([, v]) => v.allowedParent.includes(parentItem.item_type)).map(([k]) => k)
    : ['theme'];

  const isHighLevel = ['theme', 'initiative', 'epic'].includes(form.item_type);
  const isBug = form.item_type === 'bug';

  return (
    <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-xl shadow-xl w-full max-w-2xl max-h-[90vh] flex flex-col">
        <div className="flex items-center justify-between p-4 border-b flex-shrink-0">
          <h3 className="font-semibold text-lg">
            Create {parentItem ? `under ${parentItem.key}` : 'Root Item'}
          </h3>
          <button onClick={onClose} className="p-1 hover:bg-gray-100 rounded"><X className="w-5 h-5" /></button>
        </div>
        <form
          className="p-4 space-y-3 overflow-y-auto"
          onSubmit={(e) => {
            e.preventDefault();
            const payload: Record<string, unknown> = {
              title: form.title,
              description: form.description || undefined,
              item_type: form.item_type,
              priority: form.priority,
              project_key: projectKey,
              parent_id: parentItem?.id || undefined,
            };
            if (form.story_points) payload.story_points = parseInt(form.story_points);
            if (form.acceptance_criteria) payload.acceptance_criteria = form.acceptance_criteria;
            if (form.assignee_id) payload.assignee_id = Number(form.assignee_id);
            if (form.start_date) payload.start_date = form.start_date;
            if (form.due_date) payload.due_date = form.due_date;
            if (form.labels) payload.labels = form.labels.split(',').map(l => l.trim()).filter(Boolean);
            if (form.severity) payload.severity = form.severity;
            if (form.product_area) payload.product_area = form.product_area;
            if (form.risk_level) payload.risk_level = form.risk_level;
            if (form.target_quarter) payload.target_quarter = form.target_quarter;
            if (form.strategic_objective) payload.strategic_objective = form.strategic_objective;
            if (form.time_estimate_minutes) payload.time_estimate_minutes = Number(form.time_estimate_minutes);
            createMutation.mutate(payload);
          }}
        >
          {/* Row 1: Type + Priority */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Type</label>
              <select className="input-field w-full" value={form.item_type} onChange={(e) => setForm({ ...form, item_type: e.target.value as WorkItemType })}>
                {allowedTypes.map(t => (
                  <option key={t} value={t}>{TYPE_META[t]?.label || t}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Priority</label>
              <select className="input-field w-full" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value as WorkItemPriority })}>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
            </div>
          </div>

          {/* Title */}
          <div>
            <label className="text-xs font-medium text-gray-600 mb-1 block">Title</label>
            <input className="input-field w-full" placeholder="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />
          </div>

          {/* Description */}
          <div>
            <label className="text-xs font-medium text-gray-600 mb-1 block">Description</label>
            <textarea className="input-field w-full h-20" placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>

          {/* Row 2: Assignee + SP + Estimate */}
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Assignee ID</label>
              <input className="input-field w-full" type="number" placeholder="User ID" value={form.assignee_id} onChange={(e) => setForm({ ...form, assignee_id: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Story Points</label>
              <input className="input-field w-full" type="number" placeholder="SP" value={form.story_points} onChange={(e) => setForm({ ...form, story_points: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Estimate (min)</label>
              <input className="input-field w-full" type="number" placeholder="Minutes" value={form.time_estimate_minutes} onChange={(e) => setForm({ ...form, time_estimate_minutes: e.target.value })} />
            </div>
          </div>

          {/* Row 3: Dates */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Start Date</label>
              <input className="input-field w-full" type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Due Date</label>
              <input className="input-field w-full" type="date" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} />
            </div>
          </div>

          {/* Row 4: Labels + Product Area */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Labels</label>
              <input className="input-field w-full" placeholder="label1, label2" value={form.labels} onChange={(e) => setForm({ ...form, labels: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Product Area</label>
              <input className="input-field w-full" placeholder="e.g. Platform" value={form.product_area} onChange={(e) => setForm({ ...form, product_area: e.target.value })} />
            </div>
          </div>

          {/* Row 5: Risk + Quarter */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Risk Level</label>
              <select className="input-field w-full" value={form.risk_level} onChange={(e) => setForm({ ...form, risk_level: e.target.value })}>
                <option value="">None</option>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Target Quarter</label>
              <input className="input-field w-full" placeholder="e.g. Q3 2026" value={form.target_quarter} onChange={(e) => setForm({ ...form, target_quarter: e.target.value })} />
            </div>
          </div>

          {/* Bug-specific: Severity */}
          {isBug && (
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Severity</label>
              <select className="input-field w-full" value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })}>
                <option value="">None</option>
                <option value="critical">Critical</option>
                <option value="major">Major</option>
                <option value="minor">Minor</option>
                <option value="trivial">Trivial</option>
              </select>
            </div>
          )}

          {/* Acceptance Criteria */}
          {['story', 'bug', 'feature'].includes(form.item_type) && (
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Acceptance Criteria</label>
              <textarea className="input-field w-full h-16" placeholder="Given... When... Then..." value={form.acceptance_criteria} onChange={(e) => setForm({ ...form, acceptance_criteria: e.target.value })} />
            </div>
          )}

          {/* Strategic fields for high-level items */}
          {isHighLevel && (
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Strategic Objective</label>
              <textarea className="input-field w-full h-16" placeholder="What strategic goal does this serve?" value={form.strategic_objective} onChange={(e) => setForm({ ...form, strategic_objective: e.target.value })} />
            </div>
          )}

          <div className="flex gap-2 pt-2">
            <button type="submit" className="btn-primary" disabled={createMutation.isPending}>
              {createMutation.isPending ? 'Creating...' : 'Create'}
            </button>
            <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ── Main Page ───────────────────────────────────────────────────

export default function WorkItemsPage() {
  const queryClient = useQueryClient();
  const [projectKey] = useState('NX');
  const [viewMode, setViewMode] = useState<ViewMode>('hierarchy');
  const [selectedItemId, setSelectedItemId] = useState<number | null>(null);
  const [createParent, setCreateParent] = useState<WorkItem | null | undefined>(undefined); // undefined = closed, null = root

  const { data: hierarchy = [] } = useQuery({
    queryKey: ['work-hierarchy', projectKey],
    queryFn: () => workApi.getHierarchy(projectKey).then(r => r.data as HierarchyNode[]),
  });

  const { data: items = [] } = useQuery({
    queryKey: ['work-items', projectKey],
    queryFn: () => workApi.getItems({ project_key: projectKey, limit: 200 }).then(r => r.data as WorkItem[]),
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
      queryClient.invalidateQueries({ queryKey: ['work-hierarchy'] });
    },
  });

  const onItemSelect = useCallback((id: number) => setSelectedItemId(id), []);

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['work-items'] });
    queryClient.invalidateQueries({ queryKey: ['work-hierarchy'] });
  };

  return (
    <div className="p-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-5">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Work Items</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            Project: {projectKey} &middot; {items.length} items
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex bg-gray-100 rounded-lg p-0.5">
            {([['hierarchy', GitBranch], ['board', Columns3], ['list', LayoutList]] as [ViewMode, React.ElementType][]).map(([mode, Icon]) => (
              <button
                key={mode}
                onClick={() => setViewMode(mode)}
                className={`px-3 py-1.5 rounded-md text-sm flex items-center gap-1.5 transition-colors ${
                  viewMode === mode ? 'bg-white shadow text-gray-900 font-medium' : 'text-gray-500 hover:text-gray-700'
                }`}
              >
                <Icon className="w-4 h-4" /> {mode.charAt(0).toUpperCase() + mode.slice(1)}
              </button>
            ))}
          </div>
          <button onClick={() => setCreateParent(null)} className="btn-primary flex items-center gap-2 text-sm">
            <Plus className="w-4 h-4" /> New Theme
          </button>
        </div>
      </div>

      {/* Hierarchy View */}
      {viewMode === 'hierarchy' && (
        <div className="bg-white rounded-xl border border-gray-200 divide-y divide-gray-100">
          {hierarchy.length === 0 ? (
            <div className="p-8 text-center text-gray-400">
              No work items yet. Create a Theme to get started.
            </div>
          ) : (
            hierarchy.map((node) => (
              <TreeNode key={node.id} node={node} onSelect={onItemSelect} />
            ))
          )}
        </div>
      )}

      {/* Board View */}
      {viewMode === 'board' && (
        <div className="flex gap-4 overflow-x-auto pb-4">
          {STATUS_COLUMNS.map((status) => {
            const columnItems = items.filter((i) => i.status === status);
            return (
              <div key={status} className="flex-shrink-0 w-72">
                <div className="flex items-center justify-between mb-3 px-1">
                  <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wide">
                    {status.replace(/_/g, ' ')}
                  </h3>
                  <span className="text-xs font-medium text-gray-400 bg-gray-100 px-2 py-0.5 rounded-full">{columnItems.length}</span>
                </div>
                <div className="space-y-2">
                  {columnItems.map((item) => (
                    <div
                      key={item.id}
                      className="bg-white rounded-lg border border-gray-200 p-3 hover:shadow-md transition-shadow cursor-pointer"
                      onClick={() => setSelectedItemId(item.id)}
                    >
                      <div className="flex items-center justify-between mb-2">
                        <TypeBadge type={item.item_type} />
                        <span className="text-xs text-gray-400 font-mono">{item.key}</span>
                      </div>
                      <h4 className="text-sm font-medium text-gray-900 mb-2">{item.title}</h4>
                      <div className="flex items-center justify-between">
                        <PriorityBadge priority={item.priority} />
                        {item.story_points != null && (
                          <span className="text-xs font-medium text-indigo-600 bg-indigo-50 px-1.5 py-0.5 rounded">{item.story_points} SP</span>
                        )}
                      </div>
                      {item.progress_pct > 0 && (
                        <div className="mt-2"><ProgressBar pct={item.progress_pct} /></div>
                      )}
                      {status !== 'done' && (
                        <div className="mt-2 pt-2 border-t border-gray-100">
                          <select
                            className="text-xs border rounded px-1 py-0.5 w-full"
                            value=""
                            onClick={(e) => e.stopPropagation()}
                            onChange={(e) => {
                              if (e.target.value) {
                                transitionMutation.mutate({ id: item.id, status: e.target.value });
                              }
                            }}
                          >
                            <option value="">Move to...</option>
                            {STATUS_COLUMNS.filter(s => s !== status).map(s => (
                              <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>
                            ))}
                          </select>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* List View */}
      {viewMode === 'list' && (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200 bg-gray-50 text-left text-gray-500">
                <th className="py-2 px-3 font-medium">Key</th>
                <th className="py-2 px-3 font-medium">Type</th>
                <th className="py-2 px-3 font-medium">Title</th>
                <th className="py-2 px-3 font-medium">Status</th>
                <th className="py-2 px-3 font-medium">Priority</th>
                <th className="py-2 px-3 font-medium text-center">SP</th>
                <th className="py-2 px-3 font-medium text-center">Progress</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr
                  key={item.id}
                  className="border-b border-gray-100 hover:bg-gray-50 cursor-pointer"
                  onClick={() => setSelectedItemId(item.id)}
                >
                  <td className="py-2 px-3 font-mono text-xs text-indigo-600">{item.key}</td>
                  <td className="py-2 px-3"><TypeBadge type={item.item_type} /></td>
                  <td className="py-2 px-3 max-w-xs truncate">{item.title}</td>
                  <td className="py-2 px-3"><StatusBadge status={item.status} /></td>
                  <td className="py-2 px-3"><PriorityBadge priority={item.priority} /></td>
                  <td className="py-2 px-3 text-center">{item.story_points ?? '-'}</td>
                  <td className="py-2 px-3 w-24"><ProgressBar pct={item.progress_pct} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Detail Panel */}
      {selectedItemId && (
        <DetailPanel itemId={selectedItemId} onClose={() => setSelectedItemId(null)} />
      )}

      {/* Create Modal */}
      {createParent !== undefined && (
        <CreateItemModal
          projectKey={projectKey}
          parentItem={createParent}
          onClose={() => setCreateParent(undefined)}
          onCreated={invalidate}
        />
      )}
    </div>
  );
}

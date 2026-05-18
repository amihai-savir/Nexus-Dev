import { useState, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Plus, ChevronRight, ChevronDown, GitBranch, LayoutList, Columns3, MessageSquare,
  Paperclip, Eye, Link2, Activity, X, Bug, Lightbulb, Target, Layers, Bookmark,
  CheckSquare, ListTodo, AlertTriangle, Sparkles, Wand2, Split, FileCheck,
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

// ── Item Detail Panel ───────────────────────────────────────────

function DetailPanel({ itemId, onClose }: { itemId: number; onClose: () => void }) {
  const queryClient = useQueryClient();
  const { data: detail } = useQuery({
    queryKey: ['work-item-detail', itemId],
    queryFn: () => workApi.getItemDetail(itemId).then(r => r.data as WorkItemDetail),
  });
  const [commentBody, setCommentBody] = useState('');
  const addCommentMutation = useMutation({
    mutationFn: (body: string) => workApi.addComment(itemId, { body }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['work-item-detail', itemId] });
      setCommentBody('');
      toast.success('Comment added');
    },
  });

  if (!detail) return <div className="p-6 text-gray-400">Loading...</div>;

  return (
    <div className="fixed inset-y-0 right-0 w-[560px] bg-white shadow-2xl border-l border-gray-200 z-50 overflow-y-auto">
      <div className="sticky top-0 bg-white border-b border-gray-200 p-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <TypeBadge type={detail.item_type} />
          <span className="font-mono text-sm text-gray-500">{detail.key}</span>
        </div>
        <button onClick={onClose} className="p-1 hover:bg-gray-100 rounded"><X className="w-5 h-5" /></button>
      </div>

      <div className="p-5 space-y-5">
        <h2 className="text-xl font-bold text-gray-900">{detail.title}</h2>

        <div className="flex flex-wrap gap-2">
          <StatusBadge status={detail.status} />
          <PriorityBadge priority={detail.priority} />
          {detail.story_points != null && (
            <span className="text-xs font-medium text-indigo-600 bg-indigo-50 px-2 py-0.5 rounded">{detail.story_points} SP</span>
          )}
          {detail.severity && (
            <span className="text-xs font-medium text-red-600 bg-red-50 px-2 py-0.5 rounded">{detail.severity}</span>
          )}
        </div>

        {detail.progress_pct > 0 && (
          <div>
            <div className="text-xs text-gray-500 mb-1">Progress: {detail.progress_pct}%</div>
            <ProgressBar pct={detail.progress_pct} />
          </div>
        )}

        {detail.description && (
          <div>
            <h3 className="text-sm font-semibold text-gray-700 mb-1">Description</h3>
            <div className="text-sm text-gray-600 whitespace-pre-wrap">{detail.description}</div>
          </div>
        )}

        {detail.acceptance_criteria && (
          <div>
            <h3 className="text-sm font-semibold text-gray-700 mb-1">Acceptance Criteria</h3>
            <div className="text-sm text-gray-600 whitespace-pre-wrap bg-gray-50 p-3 rounded">{detail.acceptance_criteria}</div>
          </div>
        )}

        {detail.strategic_objective && (
          <div>
            <h3 className="text-sm font-semibold text-gray-700 mb-1">Strategic Objective</h3>
            <div className="text-sm text-gray-600">{detail.strategic_objective}</div>
          </div>
        )}

        {detail.problem_statement && (
          <div>
            <h3 className="text-sm font-semibold text-gray-700 mb-1">Problem Statement</h3>
            <div className="text-sm text-gray-600">{detail.problem_statement}</div>
          </div>
        )}

        {/* Children */}
        {detail.children && detail.children.length > 0 && (
          <div>
            <h3 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-1">
              <GitBranch className="w-4 h-4" /> Children ({detail.children.length})
            </h3>
            <div className="space-y-1">
              {detail.children.map((child: WorkItem) => (
                <div key={child.id} className="flex items-center gap-2 py-1 px-2 bg-gray-50 rounded text-sm">
                  <TypeBadge type={child.item_type} />
                  <span className="text-gray-400 font-mono text-xs">{child.key}</span>
                  <span className="flex-1 truncate">{child.title}</span>
                  <StatusBadge status={child.status} />
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Comments */}
        <div>
          <h3 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-1">
            <MessageSquare className="w-4 h-4" /> Comments ({detail.comments?.length || 0})
          </h3>
          <div className="space-y-2 mb-3">
            {(detail.comments || []).map((c: WorkItemComment) => (
              <div key={c.id} className="bg-gray-50 rounded p-3 text-sm">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-medium text-gray-700">User #{c.author_id}</span>
                  <span className="text-xs text-gray-400">{new Date(c.created_at).toLocaleString()}</span>
                </div>
                <div className="text-gray-600">{c.body}</div>
              </div>
            ))}
          </div>
          <form
            className="flex gap-2"
            onSubmit={(e) => { e.preventDefault(); if (commentBody.trim()) addCommentMutation.mutate(commentBody); }}
          >
            <input
              className="flex-1 border rounded px-3 py-1.5 text-sm"
              placeholder="Add a comment..."
              value={commentBody}
              onChange={(e) => setCommentBody(e.target.value)}
            />
            <button type="submit" className="btn-primary text-sm px-3 py-1.5">Post</button>
          </form>
        </div>

        {/* Activity */}
        {detail.activity_list && detail.activity_list.length > 0 && (
          <div>
            <h3 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-1">
              <Activity className="w-4 h-4" /> Activity
            </h3>
            <div className="space-y-1 max-h-40 overflow-y-auto">
              {detail.activity_list.map((a: ActivityEntry) => (
                <div key={a.id} className="text-xs text-gray-500 flex gap-2">
                  <span className="text-gray-400">{new Date(a.created_at).toLocaleString()}</span>
                  <span className="font-medium text-gray-600">{a.field_changed}</span>
                  {a.old_value && <span className="line-through text-red-400">{a.old_value}</span>}
                  {a.new_value && <span className="text-green-600">{a.new_value}</span>}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* AI Assistant */}
        <AIPanel detail={detail} onUpdate={() => queryClient.invalidateQueries({ queryKey: ['work-item-detail', itemId] })} />

        {/* Meta */}
        <div className="text-xs text-gray-400 space-y-1 pt-3 border-t">
          <div>Created: {new Date(detail.created_at).toLocaleString()}</div>
          <div>Updated: {new Date(detail.updated_at).toLocaleString()}</div>
          {detail.watchers && detail.watchers.length > 0 && (
            <div className="flex items-center gap-1"><Eye className="w-3 h-3" /> {detail.watchers.length} watcher(s)</div>
          )}
        </div>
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

  return (
    <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-xl shadow-xl w-full max-w-lg">
        <div className="flex items-center justify-between p-4 border-b">
          <h3 className="font-semibold text-lg">
            Create {parentItem ? `under ${parentItem.key}` : 'Root Item'}
          </h3>
          <button onClick={onClose} className="p-1 hover:bg-gray-100 rounded"><X className="w-5 h-5" /></button>
        </div>
        <form
          className="p-4 space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate({
              title: form.title,
              description: form.description || undefined,
              item_type: form.item_type,
              priority: form.priority,
              project_key: projectKey,
              parent_id: parentItem?.id || undefined,
              story_points: form.story_points ? parseInt(form.story_points) : undefined,
              acceptance_criteria: form.acceptance_criteria || undefined,
            });
          }}
        >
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
          <div>
            <label className="text-xs font-medium text-gray-600 mb-1 block">Title</label>
            <input className="input-field w-full" placeholder="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />
          </div>
          <div>
            <label className="text-xs font-medium text-gray-600 mb-1 block">Description</label>
            <textarea className="input-field w-full h-20" placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Story Points</label>
              <input className="input-field w-full" type="number" placeholder="SP" value={form.story_points} onChange={(e) => setForm({ ...form, story_points: e.target.value })} />
            </div>
          </div>
          {['story', 'bug'].includes(form.item_type) && (
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Acceptance Criteria</label>
              <textarea className="input-field w-full h-16" placeholder="Given... When... Then..." value={form.acceptance_criteria} onChange={(e) => setForm({ ...form, acceptance_criteria: e.target.value })} />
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

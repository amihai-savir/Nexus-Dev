import { useState, useRef } from 'react';
import { importApi, documentsApi, workApi } from '../services/api';
import { useQuery } from '@tanstack/react-query';
import {
  Upload, FileSpreadsheet, FileText, CheckCircle2, AlertTriangle,
  Loader2, Database, ArrowRight, ChevronDown, ChevronRight,
} from 'lucide-react';
import toast from 'react-hot-toast';

interface ImportResult {
  message: string;
  filename: string;
  source: string;
  stats: Record<string, number>;
  project_key?: string;
}

export default function ImportPage() {
  const [confluenceFile, setConfluenceFile] = useState<File | null>(null);
  const [jiraFile, setJiraFile] = useState<File | null>(null);
  const [jiraProjectKey, setJiraProjectKey] = useState('IMP');
  const [importing, setImporting] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<ImportResult | null>(null);
  const [showData, setShowData] = useState<string | null>(null);
  const confluenceRef = useRef<HTMLInputElement>(null);
  const jiraRef = useRef<HTMLInputElement>(null);

  // Queries to show imported data
  const { data: spaces } = useQuery({
    queryKey: ['spaces'],
    queryFn: () => documentsApi.getSpaces().then(r => r.data),
    enabled: showData === 'confluence',
  });

  const { data: workItems } = useQuery({
    queryKey: ['work-items-import'],
    queryFn: () => workApi.getItems({ limit: 200 }).then(r => r.data),
    enabled: showData === 'jira',
  });

  const { data: boards } = useQuery({
    queryKey: ['boards-import'],
    queryFn: () => workApi.getBoards().then(r => r.data),
    enabled: showData === 'jira',
  });

  const handleConfluenceImport = async () => {
    if (!confluenceFile) return;
    setImporting('confluence');
    setLastResult(null);
    try {
      const res = await importApi.importConfluence(confluenceFile);
      setLastResult(res.data);
      toast.success(`Imported ${res.data.stats?.pages || 0} pages from Confluence`);
      setShowData('confluence');
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Confluence import failed');
    } finally {
      setImporting(null);
    }
  };

  const handleJiraImport = async () => {
    if (!jiraFile) return;
    setImporting('jira');
    setLastResult(null);
    try {
      const res = await importApi.importJira(jiraFile, jiraProjectKey);
      setLastResult(res.data);
      toast.success(`Imported ${res.data.stats?.work_items || 0} work items from Jira`);
      setShowData('jira');
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Jira import failed');
    } finally {
      setImporting(null);
    }
  };

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Data Import</h1>
        <p className="text-gray-500 mt-1">
          Import your existing Confluence pages and Jira issues into NexusOps.
          All original data points are preserved.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Confluence Import Card */}
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
          <div className="p-5 border-b border-gray-100 bg-blue-50">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 bg-blue-600 rounded-lg flex items-center justify-center">
                <FileText className="w-5 h-5 text-white" />
              </div>
              <div>
                <h2 className="text-lg font-semibold text-gray-900">Confluence Import</h2>
                <p className="text-sm text-gray-500">Spaces, sections, and pages</p>
              </div>
            </div>
          </div>
          <div className="p-5 space-y-4">
            <div className="text-sm text-gray-600 space-y-1">
              <p className="font-medium">Supported formats:</p>
              <ul className="list-disc list-inside text-gray-500 space-y-0.5">
                <li><strong>.xml</strong> — Confluence XML export (entities.xml)</li>
                <li><strong>.zip</strong> — HTML export or ZIP with entities.xml</li>
              </ul>
            </div>
            <div className="text-sm text-gray-600 space-y-1">
              <p className="font-medium">How to export from Confluence:</p>
              <ol className="list-decimal list-inside text-gray-500 space-y-0.5 text-xs">
                <li>Go to Space Settings → Content Tools → Export</li>
                <li>Choose XML or HTML export</li>
                <li>Download the export file</li>
                <li>Upload it here</li>
              </ol>
            </div>
            <div
              className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center cursor-pointer hover:border-blue-400 hover:bg-blue-50 transition-colors"
              onClick={() => confluenceRef.current?.click()}
            >
              <input
                ref={confluenceRef}
                type="file"
                accept=".xml,.zip"
                className="hidden"
                onChange={(e) => setConfluenceFile(e.target.files?.[0] || null)}
              />
              <Upload className="w-8 h-8 text-gray-400 mx-auto mb-2" />
              {confluenceFile ? (
                <p className="text-sm font-medium text-blue-600">{confluenceFile.name} ({(confluenceFile.size / 1024).toFixed(0)} KB)</p>
              ) : (
                <p className="text-sm text-gray-500">Click to select .xml or .zip file</p>
              )}
            </div>
            <button
              onClick={handleConfluenceImport}
              disabled={!confluenceFile || importing !== null}
              className="w-full btn-primary flex items-center justify-center gap-2 disabled:opacity-50"
            >
              {importing === 'confluence' ? (
                <><Loader2 className="w-4 h-4 animate-spin" /> Importing...</>
              ) : (
                <><Database className="w-4 h-4" /> Import Confluence Data</>
              )}
            </button>
          </div>
        </div>

        {/* Jira Import Card */}
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
          <div className="p-5 border-b border-gray-100 bg-green-50">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 bg-green-600 rounded-lg flex items-center justify-center">
                <FileSpreadsheet className="w-5 h-5 text-white" />
              </div>
              <div>
                <h2 className="text-lg font-semibold text-gray-900">Jira Import</h2>
                <p className="text-sm text-gray-500">Issues, epics, sprints, and boards</p>
              </div>
            </div>
          </div>
          <div className="p-5 space-y-4">
            <div className="text-sm text-gray-600 space-y-1">
              <p className="font-medium">Supported formats:</p>
              <ul className="list-disc list-inside text-gray-500 space-y-0.5">
                <li><strong>.csv</strong> — Jira CSV export (Issue Navigator → Export)</li>
                <li><strong>.json</strong> — Jira REST API search results</li>
              </ul>
            </div>
            <div className="text-sm text-gray-600 space-y-1">
              <p className="font-medium">How to export from Jira:</p>
              <ol className="list-decimal list-inside text-gray-500 space-y-0.5 text-xs">
                <li>Go to Jira → Issues → Search (or a filter)</li>
                <li>Click Export → CSV (All fields)</li>
                <li>Or use REST: <code className="bg-gray-100 px-1 rounded">/rest/api/2/search</code></li>
                <li>Upload the file here</li>
              </ol>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Project Key</label>
              <input
                type="text"
                value={jiraProjectKey}
                onChange={(e) => setJiraProjectKey(e.target.value.toUpperCase())}
                className="input w-full"
                placeholder="e.g. NX, PROJ"
              />
              <p className="text-xs text-gray-400 mt-0.5">Work items will be keyed as {jiraProjectKey}-1, {jiraProjectKey}-2, ...</p>
            </div>
            <div
              className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center cursor-pointer hover:border-green-400 hover:bg-green-50 transition-colors"
              onClick={() => jiraRef.current?.click()}
            >
              <input
                ref={jiraRef}
                type="file"
                accept=".csv,.json"
                className="hidden"
                onChange={(e) => setJiraFile(e.target.files?.[0] || null)}
              />
              <Upload className="w-8 h-8 text-gray-400 mx-auto mb-2" />
              {jiraFile ? (
                <p className="text-sm font-medium text-green-600">{jiraFile.name} ({(jiraFile.size / 1024).toFixed(0)} KB)</p>
              ) : (
                <p className="text-sm text-gray-500">Click to select .csv or .json file</p>
              )}
            </div>
            <button
              onClick={handleJiraImport}
              disabled={!jiraFile || importing !== null}
              className="w-full btn-primary flex items-center justify-center gap-2 disabled:opacity-50"
            >
              {importing === 'jira' ? (
                <><Loader2 className="w-4 h-4 animate-spin" /> Importing...</>
              ) : (
                <><Database className="w-4 h-4" /> Import Jira Data</>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Import Result */}
      {lastResult && (
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-6">
          <div className="flex items-center gap-3 mb-4">
            <CheckCircle2 className="w-6 h-6 text-green-500" />
            <h3 className="text-lg font-semibold text-gray-900">{lastResult.message}</h3>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
            {Object.entries(lastResult.stats).map(([key, value]) => (
              <div key={key} className="bg-gray-50 rounded-lg p-3 text-center">
                <p className="text-2xl font-bold text-nexus-600">{value}</p>
                <p className="text-xs text-gray-500 capitalize">{key.replace(/_/g, ' ')}</p>
              </div>
            ))}
          </div>
          <div className="text-sm text-gray-500">
            <span className="font-medium">Source:</span> {lastResult.source} &middot;{' '}
            <span className="font-medium">File:</span> {lastResult.filename}
            {lastResult.project_key && (
              <> &middot; <span className="font-medium">Project:</span> {lastResult.project_key}</>
            )}
          </div>
        </div>
      )}

      {/* Imported Data Preview */}
      {showData === 'confluence' && spaces && spaces.length > 0 && (
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Imported Confluence Data</h3>
          <div className="space-y-2">
            {spaces.map((space: any) => (
              <SpacePreview key={space.id} space={space} />
            ))}
          </div>
        </div>
      )}

      {showData === 'jira' && (
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Imported Jira Data</h3>

          {boards && boards.length > 0 && (
            <div className="mb-4">
              <h4 className="text-sm font-medium text-gray-700 mb-2">Boards</h4>
              <div className="flex gap-2 flex-wrap">
                {boards.map((b: any) => (
                  <span key={b.id} className="px-3 py-1 bg-green-50 text-green-700 rounded-full text-sm">
                    {b.name} ({b.project_key})
                  </span>
                ))}
              </div>
            </div>
          )}

          {workItems && workItems.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-700 mb-2">
                Work Items ({workItems.length})
              </h4>
              <div className="overflow-x-auto">
                <table className="min-w-full text-sm">
                  <thead>
                    <tr className="border-b border-gray-200 text-left text-gray-500">
                      <th className="py-2 pr-4 font-medium">Key</th>
                      <th className="py-2 pr-4 font-medium">Type</th>
                      <th className="py-2 pr-4 font-medium">Title</th>
                      <th className="py-2 pr-4 font-medium">Status</th>
                      <th className="py-2 pr-4 font-medium">Priority</th>
                      <th className="py-2 pr-4 font-medium">SP</th>
                      <th className="py-2 pr-4 font-medium">Labels</th>
                      <th className="py-2 font-medium">Jira Key</th>
                    </tr>
                  </thead>
                  <tbody>
                    {workItems.map((item: any) => (
                      <tr key={item.id} className="border-b border-gray-100 hover:bg-gray-50">
                        <td className="py-2 pr-4 font-mono text-xs text-nexus-600">{item.key}</td>
                        <td className="py-2 pr-4">
                          <TypeBadge type={item.item_type} />
                        </td>
                        <td className="py-2 pr-4 max-w-xs truncate">{item.title}</td>
                        <td className="py-2 pr-4">
                          <StatusBadge status={item.status} />
                        </td>
                        <td className="py-2 pr-4">
                          <PriorityBadge priority={item.priority} />
                        </td>
                        <td className="py-2 pr-4 text-center">{item.story_points ?? '-'}</td>
                        <td className="py-2 pr-4 text-xs text-gray-500">
                          {(item.labels || []).join(', ') || '-'}
                        </td>
                        <td className="py-2 text-xs text-gray-400 font-mono">
                          {item.custom_fields?.jira_key || '-'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// --- Sub-components ---

function SpacePreview({ space }: { space: any }) {
  const [expanded, setExpanded] = useState(false);
  const { data: sections } = useQuery({
    queryKey: ['sections', space.id],
    queryFn: () => documentsApi.getSections(space.id).then(r => r.data),
    enabled: expanded,
  });

  return (
    <div className="border border-gray-100 rounded-lg">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center gap-2 p-3 text-left hover:bg-gray-50"
      >
        {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
        <FileText className="w-4 h-4 text-blue-500" />
        <span className="font-medium text-sm">{space.name}</span>
      </button>
      {expanded && sections && (
        <div className="pl-8 pb-3 space-y-1">
          {sections.map((sec: any) => (
            <SectionPreview key={sec.id} section={sec} />
          ))}
          {sections.length === 0 && (
            <p className="text-xs text-gray-400">No sections</p>
          )}
        </div>
      )}
    </div>
  );
}

function SectionPreview({ section }: { section: any }) {
  const [expanded, setExpanded] = useState(false);
  const { data: pages } = useQuery({
    queryKey: ['pages', section.id],
    queryFn: () => documentsApi.getPages(section.id).then(r => r.data),
    enabled: expanded,
  });

  return (
    <div>
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex items-center gap-2 text-sm text-gray-700 hover:text-gray-900"
      >
        {expanded ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
        <span>{section.name}</span>
      </button>
      {expanded && pages && (
        <div className="pl-5 space-y-0.5 mt-1">
          {pages.map((page: any) => (
            <div key={page.id} className="flex items-center gap-2 text-xs text-gray-500">
              <ArrowRight className="w-3 h-3" />
              <span>{page.title}</span>
              <span className="text-gray-300">({page.content_plain?.length || 0} chars)</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function TypeBadge({ type }: { type: string }) {
  const colors: Record<string, string> = {
    epic: 'bg-purple-100 text-purple-700',
    story: 'bg-blue-100 text-blue-700',
    bug: 'bg-red-100 text-red-700',
    feature: 'bg-green-100 text-green-700',
    subtask: 'bg-gray-100 text-gray-700',
    initiative: 'bg-yellow-100 text-yellow-700',
  };
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-medium ${colors[type] || 'bg-gray-100 text-gray-600'}`}>
      {type}
    </span>
  );
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    backlog: 'bg-gray-100 text-gray-600',
    todo: 'bg-blue-100 text-blue-600',
    in_progress: 'bg-yellow-100 text-yellow-700',
    in_review: 'bg-purple-100 text-purple-700',
    testing: 'bg-orange-100 text-orange-700',
    done: 'bg-green-100 text-green-700',
    blocked: 'bg-red-100 text-red-700',
    cancelled: 'bg-gray-200 text-gray-500',
  };
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-medium ${colors[status] || 'bg-gray-100 text-gray-600'}`}>
      {status?.replace(/_/g, ' ')}
    </span>
  );
}

function PriorityBadge({ priority }: { priority: string }) {
  const colors: Record<string, string> = {
    critical: 'text-red-600',
    high: 'text-orange-600',
    medium: 'text-yellow-600',
    low: 'text-blue-500',
  };
  return <span className={`text-xs font-medium ${colors[priority] || 'text-gray-500'}`}>{priority}</span>;
}

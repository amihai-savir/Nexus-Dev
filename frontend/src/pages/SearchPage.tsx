import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Search, FileText, Kanban, GitPullRequest, GitCommit, Clock } from 'lucide-react';
import { searchApi } from '../services/api';
import type { SearchResult, SearchResponse } from '../types';

const entityIcons: Record<string, typeof FileText> = {
  page: FileText,
  design_doc: FileText,
  story: Kanban,
  bug: Kanban,
  feature: Kanban,
  epic: Kanban,
  initiative: Kanban,
  pr: GitPullRequest,
  commit: GitCommit,
};

export default function SearchPage() {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResponse | null>(null);

  const searchMutation = useMutation({
    mutationFn: (q: string) => searchApi.search({ query: q, limit: 20 }).then((r) => r.data),
    onSuccess: (data) => setResults(data),
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) {
      searchMutation.mutate(query);
    }
  };

  return (
    <div className="p-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Unified Search</h1>
        <p className="text-sm text-gray-500 mt-1">Search across docs, work items, PRs, commits, and more</p>
      </div>

      <form onSubmit={handleSearch} className="mb-8">
        <div className="relative max-w-2xl">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
          <input
            type="text"
            className="w-full pl-12 pr-4 py-3 border border-gray-300 rounded-xl text-lg focus:outline-none focus:ring-2 focus:ring-nexus-500 focus:border-nexus-500"
            placeholder="Search everything..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            autoFocus
          />
        </div>
      </form>

      {results && (
        <div>
          <div className="flex items-center gap-4 mb-4 text-sm text-gray-500">
            <span>{results.total} results</span>
            <span>·</span>
            <span className="flex items-center gap-1">
              <Clock className="w-3.5 h-3.5" />
              {results.took_ms}ms
            </span>
          </div>

          <div className="space-y-3 max-w-3xl">
            {results.results.map((result: SearchResult, idx: number) => {
              const Icon = entityIcons[result.entity_type] || FileText;
              return (
                <div key={`${result.entity_type}-${result.entity_id}-${idx}`} className="card hover:border-nexus-300 transition-all">
                  <div className="flex items-start gap-3">
                    <Icon className="w-5 h-5 text-nexus-500 mt-0.5 flex-shrink-0" />
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="badge-blue">{result.entity_type}</span>
                        <h3 className="font-medium text-gray-900 truncate">{result.title}</h3>
                      </div>
                      {result.snippet && (
                        <p className="text-sm text-gray-600 line-clamp-2">{result.snippet}</p>
                      )}
                      <div className="flex items-center gap-3 mt-2 text-xs text-gray-400">
                        <span>Score: {Math.round(result.score * 100)}%</span>
                        {result.updated_at && (
                          <span>Updated: {new Date(result.updated_at).toLocaleDateString()}</span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}

            {results.results.length === 0 && (
              <p className="text-gray-400 text-center py-12">No results found for "{results.query}"</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

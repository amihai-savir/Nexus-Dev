import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, FolderOpen, FileText, ChevronRight } from 'lucide-react';
import toast from 'react-hot-toast';
import { documentsApi } from '../services/api';
import type { Space, Section, Page } from '../types';

export default function DocumentsPage() {
  const queryClient = useQueryClient();
  const [selectedSpace, setSelectedSpace] = useState<Space | null>(null);
  const [selectedSection, setSelectedSection] = useState<Section | null>(null);
  const [showCreateSpace, setShowCreateSpace] = useState(false);
  const [showCreateSection, setShowCreateSection] = useState(false);
  const [showCreatePage, setShowCreatePage] = useState(false);
  const [newName, setNewName] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [newPageTitle, setNewPageTitle] = useState('');
  const [newPageContent, setNewPageContent] = useState('');

  const { data: spaces = [] } = useQuery({
    queryKey: ['spaces'],
    queryFn: () => documentsApi.getSpaces().then((r) => r.data),
  });

  const { data: sections = [] } = useQuery({
    queryKey: ['sections', selectedSpace?.id],
    queryFn: () => documentsApi.getSections(selectedSpace!.id).then((r) => r.data),
    enabled: !!selectedSpace,
  });

  const { data: pages = [] } = useQuery({
    queryKey: ['pages', selectedSection?.id],
    queryFn: () => documentsApi.getPages(selectedSection!.id).then((r) => r.data),
    enabled: !!selectedSection,
  });

  const createSpaceMutation = useMutation({
    mutationFn: (data: { name: string; description?: string }) => documentsApi.createSpace(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['spaces'] });
      setShowCreateSpace(false);
      setNewName('');
      setNewDesc('');
      toast.success('Space created');
    },
    onError: () => toast.error('Failed to create space'),
  });

  const createSectionMutation = useMutation({
    mutationFn: (data: { name: string; space_id: number }) => documentsApi.createSection(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sections'] });
      setShowCreateSection(false);
      setNewName('');
      toast.success('Section created');
    },
    onError: () => toast.error('Failed to create section'),
  });

  const createPageMutation = useMutation({
    mutationFn: (data: { title: string; content?: string; section_id: number }) => documentsApi.createPage(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pages'] });
      setShowCreatePage(false);
      setNewPageTitle('');
      setNewPageContent('');
      toast.success('Page created');
    },
    onError: () => toast.error('Failed to create page'),
  });

  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Document & Knowledge Hub</h1>
          <div className="flex items-center gap-1 text-sm text-gray-500 mt-1">
            <span>Spaces</span>
            {selectedSpace && (
              <>
                <ChevronRight className="w-4 h-4" />
                <span className="text-nexus-600">{selectedSpace.name}</span>
              </>
            )}
            {selectedSection && (
              <>
                <ChevronRight className="w-4 h-4" />
                <span className="text-nexus-600">{selectedSection.name}</span>
              </>
            )}
          </div>
        </div>
        <div className="flex gap-2">
          {!selectedSpace && (
            <button onClick={() => setShowCreateSpace(true)} className="btn-primary flex items-center gap-2">
              <Plus className="w-4 h-4" /> New Space
            </button>
          )}
          {selectedSpace && !selectedSection && (
            <button onClick={() => setShowCreateSection(true)} className="btn-primary flex items-center gap-2">
              <Plus className="w-4 h-4" /> New Section
            </button>
          )}
          {selectedSection && (
            <button onClick={() => setShowCreatePage(true)} className="btn-primary flex items-center gap-2">
              <Plus className="w-4 h-4" /> New Page
            </button>
          )}
        </div>
      </div>

      {/* Create Space Modal */}
      {showCreateSpace && (
        <div className="card mb-6">
          <h3 className="font-semibold mb-3">Create Space</h3>
          <form onSubmit={(e) => { e.preventDefault(); createSpaceMutation.mutate({ name: newName, description: newDesc }); }}>
            <input className="input-field mb-2" placeholder="Space name" value={newName} onChange={(e) => setNewName(e.target.value)} required />
            <input className="input-field mb-3" placeholder="Description (optional)" value={newDesc} onChange={(e) => setNewDesc(e.target.value)} />
            <div className="flex gap-2">
              <button type="submit" className="btn-primary">Create</button>
              <button type="button" onClick={() => setShowCreateSpace(false)} className="btn-secondary">Cancel</button>
            </div>
          </form>
        </div>
      )}

      {/* Create Section Modal */}
      {showCreateSection && selectedSpace && (
        <div className="card mb-6">
          <h3 className="font-semibold mb-3">Create Section in {selectedSpace.name}</h3>
          <form onSubmit={(e) => { e.preventDefault(); createSectionMutation.mutate({ name: newName, space_id: selectedSpace.id }); }}>
            <input className="input-field mb-3" placeholder="Section name" value={newName} onChange={(e) => setNewName(e.target.value)} required />
            <div className="flex gap-2">
              <button type="submit" className="btn-primary">Create</button>
              <button type="button" onClick={() => setShowCreateSection(false)} className="btn-secondary">Cancel</button>
            </div>
          </form>
        </div>
      )}

      {/* Create Page Modal */}
      {showCreatePage && selectedSection && (
        <div className="card mb-6">
          <h3 className="font-semibold mb-3">Create Page</h3>
          <form onSubmit={(e) => { e.preventDefault(); createPageMutation.mutate({ title: newPageTitle, content: newPageContent, section_id: selectedSection.id }); }}>
            <input className="input-field mb-2" placeholder="Page title" value={newPageTitle} onChange={(e) => setNewPageTitle(e.target.value)} required />
            <textarea className="input-field mb-3 h-32" placeholder="Content (markdown)" value={newPageContent} onChange={(e) => setNewPageContent(e.target.value)} />
            <div className="flex gap-2">
              <button type="submit" className="btn-primary">Create</button>
              <button type="button" onClick={() => setShowCreatePage(false)} className="btn-secondary">Cancel</button>
            </div>
          </form>
        </div>
      )}

      {/* Content */}
      {!selectedSpace && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {spaces.map((space: Space) => (
            <div
              key={space.id}
              onClick={() => setSelectedSpace(space)}
              className="card cursor-pointer hover:border-nexus-300 hover:shadow-md transition-all"
            >
              <div className="flex items-center gap-3 mb-2">
                <FolderOpen className="w-6 h-6 text-nexus-600" />
                <h3 className="font-semibold text-gray-900">{space.name}</h3>
              </div>
              <p className="text-sm text-gray-500">{space.description || 'No description'}</p>
              <div className="flex items-center gap-2 mt-3">
                <span className="badge-blue">{space.sensitivity}</span>
              </div>
            </div>
          ))}
          {spaces.length === 0 && !showCreateSpace && (
            <p className="text-gray-400 col-span-3 text-center py-12">
              No spaces yet. Create your first documentation space!
            </p>
          )}
        </div>
      )}

      {selectedSpace && !selectedSection && (
        <div>
          <button onClick={() => setSelectedSpace(null)} className="btn-secondary mb-4 text-sm">
            &larr; Back to Spaces
          </button>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {sections.map((section: Section) => (
              <div
                key={section.id}
                onClick={() => setSelectedSection(section)}
                className="card cursor-pointer hover:border-nexus-300 hover:shadow-md transition-all"
              >
                <div className="flex items-center gap-3">
                  <FolderOpen className="w-5 h-5 text-nexus-500" />
                  <h3 className="font-semibold text-gray-900">{section.name}</h3>
                </div>
              </div>
            ))}
            {sections.length === 0 && !showCreateSection && (
              <p className="text-gray-400 col-span-3 text-center py-12">
                No sections in this space. Create one!
              </p>
            )}
          </div>
        </div>
      )}

      {selectedSection && (
        <div>
          <button onClick={() => setSelectedSection(null)} className="btn-secondary mb-4 text-sm">
            &larr; Back to Sections
          </button>
          <div className="space-y-3">
            {pages.map((page: Page) => (
              <div key={page.id} className="card hover:border-nexus-300 transition-all">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <FileText className="w-5 h-5 text-nexus-500" />
                    <div>
                      <h3 className="font-semibold text-gray-900">{page.title}</h3>
                      <p className="text-xs text-gray-500 mt-0.5">
                        Connection Score: <span className={page.connection_score >= 0.8 ? 'text-green-600' : page.connection_score >= 0.5 ? 'text-yellow-600' : 'text-red-600'}>
                          {Math.round(page.connection_score * 100)}%
                        </span>
                        {' · '}
                        <span className={page.staleness_status === 'fresh' ? 'text-green-600' : page.staleness_status === 'aging' ? 'text-yellow-600' : 'text-red-600'}>
                          {page.staleness_status}
                        </span>
                      </p>
                    </div>
                  </div>
                  <span className="badge-gray">{page.sensitivity}</span>
                </div>
                {page.content_plain && (
                  <p className="text-sm text-gray-600 mt-2 line-clamp-2">{page.content_plain}</p>
                )}
              </div>
            ))}
            {pages.length === 0 && !showCreatePage && (
              <p className="text-gray-400 text-center py-12">
                No pages in this section. Create one!
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

import { useState, useEffect, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { documentsApi } from '../services/api';
import DocumentTree from '../components/DocumentTree';
import RichTextEditor from '../components/RichTextEditor';
import {
  Save, X, Plus, Upload, Download, Trash2, Users, Clock, User,
  FileText, Paperclip, Shield, ChevronDown, Eye, Edit, Lock, Folder,
  BookOpen, Sparkles, Loader2,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuthStore } from '../store/authStore';

export default function EnhancedDocumentsPage() {
  const queryClient = useQueryClient();
  const user = useAuthStore(s => s.user);
  const [selectedPageId, setSelectedPageId] = useState<number | null>(null);
  const [isEditing, setIsEditing] = useState(false);
  const [pageTitle, setPageTitle] = useState('');
  const [pageContent, setPageContent] = useState('');
  const [changeSummary, setChangeSummary] = useState('');
  const [showNewSpaceModal, setShowNewSpaceModal] = useState(false);
  const [showNewPageModal, setShowNewPageModal] = useState(false);
  const [showNewSectionModal, setShowNewSectionModal] = useState(false);
  const [showPermissionsModal, setShowPermissionsModal] = useState(false);
  const [showAttachments, setShowAttachments] = useState(false);
  const [newPageData, setNewPageData] = useState<{ sectionId: number; parentPageId?: number } | null>(null);
  const [newSectionSpaceId, setNewSectionSpaceId] = useState<number | null>(null);
  const [selectedSectionId, setSelectedSectionId] = useState<number | null>(null);
  const [selectedSpaceId, setSelectedSpaceId] = useState<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Fetch all data
  const { data: spaces = [] } = useQuery({
    queryKey: ['spaces'],
    queryFn: () => documentsApi.getSpaces().then(r => r.data),
  });

  const { data: allSections = [] } = useQuery({
    queryKey: ['all-sections'],
    queryFn: async () => {
      const sectionPromises = spaces.map((space: any) =>
        documentsApi.getSections(space.id).then(r => r.data)
      );
      const results = await Promise.all(sectionPromises);
      return results.flat();
    },
    enabled: spaces.length > 0,
  });

  const { data: allPages = [] } = useQuery({
    queryKey: ['all-pages'],
    queryFn: async () => {
      const pagePromises = allSections.map((section: any) =>
        documentsApi.getPages(section.id).then(r => r.data)
      );
      const results = await Promise.all(pagePromises);
      return results.flat();
    },
    enabled: allSections.length > 0,
  });

  const { data: pageDetail, refetch: refetchPage } = useQuery({
    queryKey: ['page-detail', selectedPageId],
    queryFn: () => documentsApi.getPageDetail(selectedPageId!).then(r => r.data),
    enabled: !!selectedPageId,
  });

  const { data: sectionSummary, isLoading: sectionSummaryLoading } = useQuery({
    queryKey: ['section-summary', selectedSectionId],
    queryFn: () => documentsApi.getSectionSummary(selectedSectionId!).then(r => r.data),
    enabled: !!selectedSectionId && !selectedPageId,
  });

  const { data: spaceSummary, isLoading: spaceSummaryLoading } = useQuery({
    queryKey: ['space-summary', selectedSpaceId],
    queryFn: () => documentsApi.getSpaceSummary(selectedSpaceId!).then(r => r.data),
    enabled: !!selectedSpaceId && !selectedPageId && !selectedSectionId,
  });

  const { data: attachments = [], refetch: refetchAttachments } = useQuery({
    queryKey: ['attachments', selectedPageId],
    queryFn: () => documentsApi.getAttachments(selectedPageId!).then(r => r.data),
    enabled: !!selectedPageId,
  });

  const { data: permissions = [] } = useQuery({
    queryKey: ['permissions', selectedPageId],
    queryFn: () => documentsApi.getPermissions(selectedPageId!).then(r => r.data),
    enabled: !!selectedPageId && showPermissionsModal,
  });

  // Mutations
  const updatePageMutation = useMutation({
    mutationFn: (data: { title?: string; content?: string; change_summary?: string }) =>
      documentsApi.updatePage(selectedPageId!, data),
    onSuccess: () => {
      toast.success('Page saved');
      setIsEditing(false);
      setChangeSummary('');
      queryClient.invalidateQueries({ queryKey: ['page-detail', selectedPageId] });
      queryClient.invalidateQueries({ queryKey: ['all-pages'] });
    },
    onError: () => toast.error('Failed to save page'),
  });

  const createPageMutation = useMutation({
    mutationFn: (data: { title: string; section_id: number; parent_page_id?: number }) =>
      documentsApi.createPage(data),
    onSuccess: () => {
      toast.success('Page created');
      setShowNewPageModal(false);
      queryClient.invalidateQueries({ queryKey: ['all-pages'] });
    },
    onError: () => toast.error('Failed to create page'),
  });

  const deletePageMutation = useMutation({
    mutationFn: (pageId: number) => documentsApi.deletePage(pageId),
    onSuccess: () => {
      toast.success('Page deleted');
      setSelectedPageId(null);
      queryClient.invalidateQueries({ queryKey: ['all-pages'] });
    },
    onError: () => toast.error('Failed to delete page'),
  });

  const createSpaceMutation = useMutation({
    mutationFn: (data: { name: string; description?: string }) =>
      documentsApi.createSpace(data),
    onSuccess: () => {
      toast.success('Space created');
      setShowNewSpaceModal(false);
      queryClient.invalidateQueries({ queryKey: ['spaces'] });
    },
    onError: () => toast.error('Failed to create space'),
  });

  const createSectionMutation = useMutation({
    mutationFn: (data: { name: string; space_id: number }) =>
      documentsApi.createSection(data),
    onSuccess: () => {
      toast.success('Section created');
      setShowNewSectionModal(false);
      queryClient.invalidateQueries({ queryKey: ['all-sections'] });
    },
    onError: () => toast.error('Failed to create section'),
  });

  const uploadAttachmentMutation = useMutation({
    mutationFn: ({ pageId, file }: { pageId: number; file: File }) =>
      documentsApi.uploadAttachment(pageId, file),
    onSuccess: () => {
      toast.success('File uploaded');
      refetchAttachments();
    },
    onError: () => toast.error('Failed to upload file'),
  });

  const deleteAttachmentMutation = useMutation({
    mutationFn: (attachmentId: number) => documentsApi.deleteAttachment(attachmentId),
    onSuccess: () => {
      toast.success('Attachment deleted');
      refetchAttachments();
    },
    onError: () => toast.error('Failed to delete attachment'),
  });

  // Load page content when selected
  useEffect(() => {
    if (pageDetail) {
      setPageTitle(pageDetail.title);
      setPageContent(pageDetail.content || '');
      setIsEditing(false);
    }
  }, [pageDetail]);

  const handleSave = () => {
    updatePageMutation.mutate({
      title: pageTitle,
      content: pageContent,
      change_summary: changeSummary || 'Updated',
    });
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && selectedPageId) {
      uploadAttachmentMutation.mutate({ pageId: selectedPageId, file });
    }
  };

  const handleDownloadAttachment = async (attachmentId: number, filename: string) => {
    try {
      const response = await documentsApi.downloadAttachment(attachmentId);
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (error) {
      toast.error('Failed to download file');
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleString();
  };

  return (
    <div className="flex h-screen overflow-hidden bg-gray-50">
      {/* Left Sidebar - Document Tree */}
      <div className="w-80 bg-white border-r border-gray-200 flex flex-col">
        <div className="p-4 border-b border-gray-200 flex items-center justify-between">
          <h2 className="text-lg font-bold text-gray-900">Documents</h2>
          <button
            onClick={() => setShowNewSpaceModal(true)}
            className="p-2 hover:bg-gray-100 rounded-lg"
            title="Create Space"
          >
            <Plus className="w-5 h-5 text-nexus-600" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-4">
          {spaces.length === 0 ? (
            <div className="text-center py-8">
              <Folder className="w-12 h-12 text-gray-300 mx-auto mb-3" />
              <p className="text-sm text-gray-500 mb-3">No spaces yet</p>
              <button
                onClick={() => setShowNewSpaceModal(true)}
                className="btn-primary text-sm"
              >
                Create Your First Space
              </button>
            </div>
          ) : (
            <DocumentTree
              spaces={spaces}
              sections={allSections}
              pages={allPages}
              selectedPageId={selectedPageId || undefined}
              selectedSectionId={selectedSectionId || undefined}
              selectedSpaceId={(!selectedSectionId && !selectedPageId && selectedSpaceId) || undefined}
              onPageSelect={(pageId) => {
                setSelectedPageId(pageId);
                setSelectedSectionId(null);
                setSelectedSpaceId(null);
              }}
              onSectionSelect={(sectionId) => {
                setSelectedSectionId(sectionId);
                setSelectedPageId(null);
                setSelectedSpaceId(null);
              }}
              onSpaceSelect={(spaceId) => {
                setSelectedSpaceId(spaceId);
                setSelectedPageId(null);
                setSelectedSectionId(null);
              }}
              onCreatePage={(sectionId, parentPageId) => {
                setNewPageData({ sectionId, parentPageId });
                setShowNewPageModal(true);
              }}
              onCreateSection={(spaceId) => {
                setNewSectionSpaceId(spaceId);
                setShowNewSectionModal(true);
              }}
              onDeletePage={(pageId) => {
                if (confirm('Delete this page?')) {
                  deletePageMutation.mutate(pageId);
                }
              }}
            />
          )}
        </div>
      </div>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col overflow-hidden bg-white">
        {selectedPageId && pageDetail ? (
          <>
            {/* Compact Top Bar */}
            <div className="border-b border-gray-100 px-6 py-3 flex items-center justify-between bg-white">
              <div className="flex items-center gap-3 text-xs text-gray-400">
                <div className="flex items-center gap-1">
                  <User className="w-3 h-3" />
                  <span>User #{pageDetail.author_id}</span>
                </div>
                <span>&middot;</span>
                <div className="flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  <span>{formatDate(pageDetail.updated_at)}</span>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={changeSummary}
                  onChange={(e) => setChangeSummary(e.target.value)}
                  placeholder="Change note..."
                  className="text-xs border border-gray-200 rounded-md px-2 py-1 w-48 focus:outline-none focus:border-nexus-400"
                />
                <button
                  onClick={handleSave}
                  className="btn-primary text-xs flex items-center gap-1 px-3 py-1.5"
                >
                  <Save className="w-3.5 h-3.5" />
                  Save
                </button>
                <button
                  onClick={() => setShowPermissionsModal(true)}
                  className="p-1.5 hover:bg-gray-100 rounded-md text-gray-500"
                  title="Permissions"
                >
                  <Shield className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Editable Title */}
            <div className="px-10 pt-8">
              <input
                type="text"
                value={pageTitle}
                onChange={(e) => setPageTitle(e.target.value)}
                className="w-full text-4xl font-extrabold text-gray-900 border-none outline-none placeholder-gray-300 bg-transparent"
                style={{ fontFamily: "-apple-system, 'Segoe UI', 'Helvetica Neue', sans-serif", letterSpacing: '-0.02em' }}
                placeholder="Untitled"
              />
            </div>

            {/* Editor — always editable */}
            <div className="flex-1 overflow-y-auto">
              <RichTextEditor
                content={pageContent}
                onChange={setPageContent}
                editable={true}
                placeholder="Tell your story..."
              />
            </div>
          </>
        ) : selectedSectionId ? (
          /* Section Summary Panel */
          <div className="flex-1 overflow-y-auto p-8">
            <div className="max-w-3xl mx-auto">
              <div className="flex items-center gap-3 mb-6">
                <Folder className="w-7 h-7 text-yellow-500" />
                <h1 className="text-2xl font-bold text-gray-900">
                  {sectionSummary?.name || 'Section'}
                </h1>
                {sectionSummary?.cached && (
                  <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded-full">cached</span>
                )}
              </div>
              {sectionSummaryLoading ? (
                <div className="flex items-center gap-3 text-gray-500 py-12">
                  <Loader2 className="w-5 h-5 animate-spin" />
                  <span>Generating summary...</span>
                </div>
              ) : sectionSummary ? (
                <div className="space-y-6">
                  <div className="bg-gradient-to-br from-indigo-50 to-blue-50 rounded-xl p-6 border border-indigo-100">
                    <div className="flex items-center gap-2 mb-3">
                      <Sparkles className="w-4 h-4 text-indigo-500" />
                      <span className="text-sm font-semibold text-indigo-700">AI Summary</span>
                      {sectionSummary.ai_summary_updated_at && (
                        <span className="text-xs text-gray-400 ml-auto">
                          Updated {new Date(sectionSummary.ai_summary_updated_at).toLocaleString()}
                        </span>
                      )}
                    </div>
                    <div
                      className="prose prose-sm max-w-none text-gray-700"
                      dangerouslySetInnerHTML={{ __html: sectionSummary.ai_summary }}
                    />
                  </div>
                  <div className="bg-white rounded-xl p-6 border border-gray-200">
                    <h3 className="text-sm font-semibold text-gray-700 mb-3 flex items-center gap-2">
                      <BookOpen className="w-4 h-4" />
                      Pages ({sectionSummary.pages_count})
                    </h3>
                    <div className="space-y-2">
                      {sectionSummary.toc?.map((page: any) => (
                        <button
                          key={page.id}
                          onClick={() => { setSelectedPageId(page.id); setSelectedSectionId(null); }}
                          className="w-full text-left px-3 py-2 rounded-lg hover:bg-gray-50 flex items-center gap-2 group"
                        >
                          <FileText className="w-4 h-4 text-blue-400" />
                          <span className="text-sm font-medium text-gray-700 group-hover:text-indigo-600">{page.title}</span>
                          {page.updated_at && (
                            <span className="text-xs text-gray-400 ml-auto">
                              {new Date(page.updated_at).toLocaleDateString()}
                            </span>
                          )}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              ) : null}
            </div>
          </div>
        ) : selectedSpaceId ? (
          /* Space Summary Panel */
          <div className="flex-1 overflow-y-auto p-8">
            <div className="max-w-3xl mx-auto">
              <div className="flex items-center gap-3 mb-6">
                <Folder className="w-7 h-7 text-nexus-500" />
                <h1 className="text-2xl font-bold text-gray-900">
                  {spaceSummary?.name || 'Space'}
                </h1>
                {spaceSummary?.cached && (
                  <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded-full">cached</span>
                )}
              </div>
              {spaceSummaryLoading ? (
                <div className="flex items-center gap-3 text-gray-500 py-12">
                  <Loader2 className="w-5 h-5 animate-spin" />
                  <span>Generating summary...</span>
                </div>
              ) : spaceSummary ? (
                <div className="space-y-6">
                  <div className="bg-gradient-to-br from-purple-50 to-indigo-50 rounded-xl p-6 border border-purple-100">
                    <div className="flex items-center gap-2 mb-3">
                      <Sparkles className="w-4 h-4 text-purple-500" />
                      <span className="text-sm font-semibold text-purple-700">AI Summary</span>
                      {spaceSummary.ai_summary_updated_at && (
                        <span className="text-xs text-gray-400 ml-auto">
                          Updated {new Date(spaceSummary.ai_summary_updated_at).toLocaleString()}
                        </span>
                      )}
                    </div>
                    <div
                      className="prose prose-sm max-w-none text-gray-700"
                      dangerouslySetInnerHTML={{ __html: spaceSummary.ai_summary }}
                    />
                  </div>
                  <div className="bg-white rounded-xl p-6 border border-gray-200">
                    <h3 className="text-sm font-semibold text-gray-700 mb-4 flex items-center gap-2">
                      <BookOpen className="w-4 h-4" />
                      {spaceSummary.sections_count} Sections &middot; {spaceSummary.pages_count} Pages
                    </h3>
                    <div className="space-y-4">
                      {spaceSummary.toc?.map((sec: any) => (
                        <div key={sec.section_id}>
                          <button
                            onClick={() => { setSelectedSectionId(sec.section_id); setSelectedSpaceId(null); }}
                            className="text-sm font-semibold text-gray-800 hover:text-indigo-600 flex items-center gap-2 mb-1"
                          >
                            <Folder className="w-4 h-4 text-yellow-500" />
                            {sec.section_name}
                          </button>
                          <div className="ml-6 space-y-1">
                            {sec.pages?.map((page: any) => (
                              <button
                                key={page.id}
                                onClick={() => { setSelectedPageId(page.id); setSelectedSpaceId(null); }}
                                className="w-full text-left px-2 py-1 rounded hover:bg-gray-50 flex items-center gap-2 group text-xs"
                              >
                                <FileText className="w-3 h-3 text-blue-400" />
                                <span className="text-gray-600 group-hover:text-indigo-600">{page.title}</span>
                              </button>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              ) : null}
            </div>
          </div>
        ) : (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              <FileText className="w-16 h-16 mx-auto mb-4 text-gray-200" />
              <p className="text-lg text-gray-400 font-medium">Select a page to start editing</p>
              <p className="text-sm text-gray-300 mt-1">Or click a section/space for a summary</p>
            </div>
          </div>
        )}
      </div>

      {/* New Space Modal */}
      {showNewSpaceModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 w-96">
            <h3 className="text-lg font-bold mb-4">Create New Space</h3>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const formData = new FormData(e.currentTarget);
                createSpaceMutation.mutate({
                  name: formData.get('name') as string,
                  description: formData.get('description') as string || undefined,
                });
              }}
            >
              <input
                name="name"
                type="text"
                placeholder="Space name (e.g., Engineering, Product)"
                className="input w-full mb-3"
                required
                autoFocus
              />
              <textarea
                name="description"
                placeholder="Description (optional)"
                className="input w-full mb-4"
                rows={3}
              />
              <div className="flex gap-2">
                <button type="submit" className="btn-primary flex-1">Create</button>
                <button
                  type="button"
                  onClick={() => setShowNewSpaceModal(false)}
                  className="btn-secondary flex-1"
                >
                  Cancel
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* New Page Modal */}
      {showNewPageModal && newPageData && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 w-96">
            <h3 className="text-lg font-bold mb-4">Create New Page</h3>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const formData = new FormData(e.currentTarget);
                createPageMutation.mutate({
                  title: formData.get('title') as string,
                  section_id: newPageData.sectionId,
                  parent_page_id: newPageData.parentPageId,
                });
              }}
            >
              <input
                name="title"
                type="text"
                placeholder="Page title"
                className="input w-full mb-4"
                required
                autoFocus
              />
              <div className="flex gap-2">
                <button type="submit" className="btn-primary flex-1">Create</button>
                <button
                  type="button"
                  onClick={() => setShowNewPageModal(false)}
                  className="btn-secondary flex-1"
                >
                  Cancel
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* New Section Modal */}
      {showNewSectionModal && newSectionSpaceId && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 w-96">
            <h3 className="text-lg font-bold mb-4">Create New Section</h3>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const formData = new FormData(e.currentTarget);
                createSectionMutation.mutate({
                  name: formData.get('name') as string,
                  space_id: newSectionSpaceId,
                });
              }}
            >
              <input
                name="name"
                type="text"
                placeholder="Section name"
                className="input w-full mb-4"
                required
                autoFocus
              />
              <div className="flex gap-2">
                <button type="submit" className="btn-primary flex-1">Create</button>
                <button
                  type="button"
                  onClick={() => setShowNewSectionModal(false)}
                  className="btn-secondary flex-1"
                >
                  Cancel
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Permissions Modal */}
      {showPermissionsModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 w-[600px] max-h-[80vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold">Page Permissions</h3>
              <button
                onClick={() => setShowPermissionsModal(false)}
                className="p-1 hover:bg-gray-100 rounded"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="space-y-3">
              {permissions.map((perm: any) => (
                <div key={perm.id} className="flex items-center justify-between p-3 bg-gray-50 rounded">
                  <div className="flex items-center gap-3">
                    <Users className="w-5 h-5 text-gray-400" />
                    <div>
                      <p className="font-medium text-sm">
                        {perm.user_id ? `User #${perm.user_id}` : 'All Users'}
                      </p>
                      <p className="text-xs text-gray-500 capitalize">{perm.permission_level}</p>
                    </div>
                  </div>
                  <button
                    onClick={() => {
                      if (confirm('Revoke this permission?')) {
                        documentsApi.revokePermission(perm.id).then(() => {
                          toast.success('Permission revoked');
                          queryClient.invalidateQueries({ queryKey: ['permissions', selectedPageId] });
                        });
                      }
                    }}
                    className="text-red-600 hover:bg-red-50 p-2 rounded"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
              {permissions.length === 0 && (
                <p className="text-sm text-gray-500 text-center py-4">
                  No explicit permissions set. Page inherits default permissions.
                </p>
              )}
            </div>
            <div className="mt-4 pt-4 border-t border-gray-200">
              <p className="text-xs text-gray-500 mb-2">
                Page author always has admin access. Add permissions to grant access to other users.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

import { useState, useEffect, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { documentsApi } from '../services/api';
import DocumentTree from '../components/DocumentTree';
import RichTextEditor from '../components/RichTextEditor';
import {
  Save, X, Plus, Upload, Download, Trash2, Users, Clock, User,
  FileText, Paperclip, Shield, ChevronDown, Eye, Edit, Lock, Folder,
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
              onPageSelect={setSelectedPageId}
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
      <div className="flex-1 flex flex-col overflow-hidden">
        {selectedPageId && pageDetail ? (
          <>
            {/* Page Header */}
            <div className="bg-white border-b border-gray-200 p-4">
              <div className="flex items-center justify-between mb-2">
                {isEditing ? (
                  <input
                    type="text"
                    value={pageTitle}
                    onChange={(e) => setPageTitle(e.target.value)}
                    className="text-2xl font-bold border-b-2 border-nexus-500 outline-none flex-1 mr-4"
                    placeholder="Page title"
                  />
                ) : (
                  <h1 className="text-2xl font-bold text-gray-900">{pageDetail.title}</h1>
                )}
                <div className="flex items-center gap-2">
                  {isEditing ? (
                    <>
                      <input
                        type="text"
                        value={changeSummary}
                        onChange={(e) => setChangeSummary(e.target.value)}
                        placeholder="Change summary (optional)"
                        className="input w-64"
                      />
                      <button onClick={handleSave} className="btn-primary flex items-center gap-2">
                        <Save className="w-4 h-4" />
                        Save
                      </button>
                      <button
                        onClick={() => {
                          setIsEditing(false);
                          setPageTitle(pageDetail.title);
                          setPageContent(pageDetail.content || '');
                        }}
                        className="btn-secondary flex items-center gap-2"
                      >
                        <X className="w-4 h-4" />
                        Cancel
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        onClick={() => setIsEditing(true)}
                        className="btn-primary flex items-center gap-2"
                      >
                        <Edit className="w-4 h-4" />
                        Edit
                      </button>
                      <button
                        onClick={() => setShowAttachments(!showAttachments)}
                        className="btn-secondary flex items-center gap-2"
                      >
                        <Paperclip className="w-4 h-4" />
                        Attachments ({attachments.length})
                      </button>
                      <button
                        onClick={() => setShowPermissionsModal(true)}
                        className="btn-secondary flex items-center gap-2"
                      >
                        <Shield className="w-4 h-4" />
                        Permissions
                      </button>
                    </>
                  )}
                </div>
              </div>

              {/* Page Metadata */}
              <div className="flex items-center gap-4 text-sm text-gray-500">
                <div className="flex items-center gap-1">
                  <User className="w-4 h-4" />
                  <span>Created by User #{pageDetail.author_id}</span>
                </div>
                {pageDetail.last_edited_by_id && (
                  <div className="flex items-center gap-1">
                    <Edit className="w-4 h-4" />
                    <span>Last edited by User #{pageDetail.last_edited_by_id}</span>
                  </div>
                )}
                <div className="flex items-center gap-1">
                  <Clock className="w-4 h-4" />
                  <span>Modified {formatDate(pageDetail.updated_at)}</span>
                </div>
              </div>
            </div>

            {/* Attachments Panel */}
            {showAttachments && (
              <div className="bg-yellow-50 border-b border-yellow-200 p-4">
                <div className="flex items-center justify-between mb-3">
                  <h3 className="font-semibold text-gray-900">Attachments</h3>
                  <button
                    onClick={() => fileInputRef.current?.click()}
                    className="btn-primary text-sm flex items-center gap-2"
                  >
                    <Upload className="w-4 h-4" />
                    Upload File
                  </button>
                  <input
                    ref={fileInputRef}
                    type="file"
                    onChange={handleFileUpload}
                    className="hidden"
                  />
                </div>
                <div className="space-y-2">
                  {attachments.map((att: any) => (
                    <div
                      key={att.id}
                      className="flex items-center justify-between bg-white p-3 rounded border border-gray-200"
                    >
                      <div className="flex items-center gap-3">
                        <FileText className="w-5 h-5 text-blue-500" />
                        <div>
                          <p className="font-medium text-sm">{att.original_filename}</p>
                          <p className="text-xs text-gray-500">
                            {formatFileSize(att.file_size)} • {formatDate(att.created_at)}
                          </p>
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <button
                          onClick={() => handleDownloadAttachment(att.id, att.original_filename)}
                          className="p-2 hover:bg-gray-100 rounded"
                          title="Download"
                        >
                          <Download className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => {
                            if (confirm('Delete this attachment?')) {
                              deleteAttachmentMutation.mutate(att.id);
                            }
                          }}
                          className="p-2 hover:bg-red-100 text-red-600 rounded"
                          title="Delete"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  ))}
                  {attachments.length === 0 && (
                    <p className="text-sm text-gray-500 text-center py-4">No attachments yet</p>
                  )}
                </div>
              </div>
            )}

            {/* Editor / Content */}
            <div className="flex-1 overflow-y-auto p-6">
              <RichTextEditor
                content={pageContent}
                onChange={setPageContent}
                editable={isEditing}
              />
            </div>
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center text-gray-400">
            <div className="text-center">
              <FileText className="w-16 h-16 mx-auto mb-4 opacity-50" />
              <p className="text-lg">Select a page to view or edit</p>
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

import axios from 'axios';

const API_BASE = '/api/v1';

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
});

// Attach JWT token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('nexusops_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Handle 401 globally — skip for SSO and login endpoints
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const url = error.config?.url || '';
    const skipPaths = ['/auth/sso', '/auth/login', '/auth/register'];
    if (error.response?.status === 401 && !skipPaths.some((p) => url.includes(p))) {
      localStorage.removeItem('nexusops_token');
      localStorage.removeItem('nexusops_user');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  },
);

export default api;

// --- Auth ---
export const authApi = {
  register: (data: { email: string; username: string; full_name: string; password: string }) =>
    api.post('/auth/register', data),
  login: (username: string, password: string) => {
    const formData = new URLSearchParams();
    formData.append('username', username);
    formData.append('password', password);
    return api.post('/auth/login', formData, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    });
  },
  ssoLogin: () => api.get('/auth/sso'),
};

// --- Documents ---
export const documentsApi = {
  getSpaces: () => api.get('/documents/spaces'),
  createSpace: (data: { name: string; description?: string }) => api.post('/documents/spaces', data),
  getSpace: (id: number) => api.get(`/documents/spaces/${id}`),
  updateSpace: (id: number, data: { name?: string; description?: string }) => api.put(`/documents/spaces/${id}`, data),
  deleteSpace: (id: number) => api.delete(`/documents/spaces/${id}`),
  getSections: (spaceId: number) => api.get(`/documents/spaces/${spaceId}/sections`),
  createSection: (data: { name: string; space_id: number; description?: string }) => api.post('/documents/sections', data),
  deleteSection: (id: number) => api.delete(`/documents/sections/${id}`),
  getSectionSummary: (sectionId: number) => api.get(`/documents/sections/${sectionId}/summary`),
  getSpaceSummary: (spaceId: number) => api.get(`/documents/spaces/${spaceId}/summary`),
  getPages: (sectionId: number) => api.get(`/documents/sections/${sectionId}/pages`),
  createPage: (data: { title: string; content?: string; section_id: number; parent_page_id?: number }) => api.post('/documents/pages', data),
  getPage: (id: number) => api.get(`/documents/pages/${id}`),
  getPageDetail: (id: number) => api.get(`/documents/pages/${id}/detail`),
  updatePage: (id: number, data: { title?: string; content?: string; change_summary?: string; parent_page_id?: number; order_index?: number }) => api.put(`/documents/pages/${id}`, data),
  deletePage: (id: number) => api.delete(`/documents/pages/${id}`),
  getPageVersions: (id: number) => api.get(`/documents/pages/${id}/versions`),
  // Attachments
  uploadAttachment: (pageId: number, file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post(`/documents/pages/${pageId}/attachments`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  getAttachments: (pageId: number) => api.get(`/documents/pages/${pageId}/attachments`),
  downloadAttachment: (attachmentId: number) => api.get(`/documents/attachments/${attachmentId}/download`, { responseType: 'blob' }),
  deleteAttachment: (attachmentId: number) => api.delete(`/documents/attachments/${attachmentId}`),
  // Permissions
  grantPermission: (pageId: number, data: { user_id?: number; permission_level: string }) => 
    api.post(`/documents/pages/${pageId}/permissions`, { ...data, page_id: pageId }),
  getPermissions: (pageId: number) => api.get(`/documents/pages/${pageId}/permissions`),
  revokePermission: (permissionId: number) => api.delete(`/documents/permissions/${permissionId}`),
  // Export
  exportSpaceConfluence: (spaceId: number) => api.get(`/documents/spaces/${spaceId}/export/confluence`, { responseType: 'blob' }),
};

// --- Work Items ---
export const workApi = {
  // Items CRUD
  getItems: (params?: Record<string, string | number>) => api.get('/work/items', { params }),
  createItem: (data: Record<string, unknown>) => api.post('/work/items', data),
  getItem: (id: number) => api.get(`/work/items/${id}`),
  getItemDetail: (id: number) => api.get(`/work/items/${id}/detail`),
  getItemByKey: (key: string) => api.get(`/work/items/key/${key}`),
  updateItem: (id: number, data: Record<string, unknown>) => api.put(`/work/items/${id}`, data),
  transitionItem: (id: number, data: { new_status: string }) => api.post(`/work/items/${id}/transition`, data),
  deleteItem: (id: number) => api.delete(`/work/items/${id}`),
  // Hierarchy
  getHierarchy: (projectKey: string) => api.get(`/work/hierarchy/${projectKey}`),
  // Comments
  getComments: (itemId: number) => api.get(`/work/items/${itemId}/comments`),
  addComment: (itemId: number, data: { body: string; parent_comment_id?: number }) => api.post(`/work/items/${itemId}/comments`, data),
  updateComment: (commentId: number, data: { body: string }) => api.put(`/work/comments/${commentId}`, data),
  deleteComment: (commentId: number) => api.delete(`/work/comments/${commentId}`),
  // Watchers
  watchItem: (itemId: number) => api.post(`/work/items/${itemId}/watch`),
  unwatchItem: (itemId: number) => api.delete(`/work/items/${itemId}/watch`),
  getWatchers: (itemId: number) => api.get(`/work/items/${itemId}/watchers`),
  // Links
  addLink: (itemId: number, data: { target_id: number; link_type: string }) => api.post(`/work/items/${itemId}/links`, data),
  getLinks: (itemId: number) => api.get(`/work/items/${itemId}/links`),
  deleteLink: (linkId: number) => api.delete(`/work/links/${linkId}`),
  // Activity
  getActivity: (itemId: number) => api.get(`/work/items/${itemId}/activity`),
  // Boards
  getBoards: (params?: Record<string, string>) => api.get('/work/boards', { params }),
  createBoard: (data: Record<string, unknown>) => api.post('/work/boards', data),
  getBoard: (id: number) => api.get(`/work/boards/${id}`),
  // Sprints
  getSprints: (boardId: number) => api.get(`/work/boards/${boardId}/sprints`),
  createSprint: (data: Record<string, unknown>) => api.post('/work/sprints', data),
  startSprint: (id: number) => api.post(`/work/sprints/${id}/start`),
  completeSprint: (id: number) => api.post(`/work/sprints/${id}/complete`),
  // Teams
  getTeams: (params?: Record<string, string>) => api.get('/work/teams', { params }),
  createTeam: (data: Record<string, unknown>) => api.post('/work/teams', data),
  addTeamMember: (teamId: number, data: { user_id: number; role?: string }) => api.post(`/work/teams/${teamId}/members`, data),
  removeTeamMember: (teamId: number, userId: number) => api.delete(`/work/teams/${teamId}/members/${userId}`),
};

// --- Links ---
export const linksApi = {
  createLink: (data: Record<string, unknown>) => api.post('/links/', data),
  getEntityLinks: (entityType: string, entityId: number, direction?: string) =>
    api.get(`/links/entity/${entityType}/${entityId}`, { params: { direction } }),
  deleteLink: (id: number) => api.delete(`/links/${id}`),
  getConnectionScore: (entityType: string, entityId: number) =>
    api.get(`/links/score/${entityType}/${entityId}`),
  forwardTrace: (entityType: string, entityId: number, maxDepth?: number) =>
    api.get(`/links/trace/forward/${entityType}/${entityId}`, { params: { max_depth: maxDepth } }),
  backwardTrace: (entityType: string, entityId: number, maxDepth?: number) =>
    api.get(`/links/trace/backward/${entityType}/${entityId}`, { params: { max_depth: maxDepth } }),
};

// --- GitHub ---
export const githubApi = {
  getRepos: () => api.get('/github/repos'),
  registerRepo: (data: Record<string, unknown>) => api.post('/github/repos', data),
  getRepo: (id: number) => api.get(`/github/repos/${id}`),
  getRepoPRs: (repoId: number) => api.get(`/github/repos/${repoId}/prs`),
  getUnlinkedPRs: () => api.get('/github/unlinked-prs'),
};

// --- Search ---
export const searchApi = {
  search: (data: { query: string; entity_types?: string[]; project_key?: string; limit?: number }) =>
    api.post('/search/', data),
};

// --- Import ---
export const importApi = {
  importConfluence: (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/import/confluence', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  importJira: (file: File, projectKey: string) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('project_key', projectKey);
    return api.post('/import/jira', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
};

// --- AI Assistant ---
export const aiApi = {
  generate: (prompt: string, context?: string) =>
    api.post('/ai/generate', { prompt, context }),
  improve: (content: string, instruction: string) =>
    api.post('/ai/improve', { content, instruction }),
  rewrite: (content: string, style?: string) =>
    api.post('/ai/rewrite', { content, style: style || 'professional' }),
  summarize: (content: string, maxLength?: number) =>
    api.post('/ai/summarize', { content, max_length: maxLength || 200 }),
  suggestTitle: (content: string) =>
    api.post('/ai/suggest-title', { content }),
  inlineEdit: (selectedHtml: string, instruction: string, fullPageHtml?: string) =>
    api.post('/ai/inline-edit', {
      selected_html: selectedHtml,
      instruction,
      full_page_html: fullPageHtml,
    }),
  // Work-item AI
  writeStory: (title: string, context?: string, itemType?: string) =>
    api.post('/ai/work/write-story', { title, context: context || '', item_type: itemType || 'story' }),
  generateAC: (title: string, description?: string) =>
    api.post('/ai/work/generate-ac', { title, description: description || '' }),
  decompose: (title: string, description?: string, itemType?: string, targetChildType?: string) =>
    api.post('/ai/work/decompose', {
      title, description: description || '',
      item_type: itemType || 'epic',
      target_child_type: targetChildType || 'feature',
    }),
  validateHierarchy: (itemsJson: string) =>
    api.post('/ai/work/validate-hierarchy', { items_json: itemsJson }),
  suggestImprovements: (title: string, description?: string, itemType?: string) =>
    api.post('/ai/work/suggest-improvements', { title, description: description || '', item_type: itemType || 'story' }),
};

// --- Settings ---
export const settingsApi = {
  getLLMProviders: () => api.get('/settings/llm/providers'),
  getLLMSettings: () => api.get('/settings/llm'),
  updateLLMSettings: (data: { provider: string; config: Record<string, string> }) => api.put('/settings/llm', data),
  testLLMConnection: (data: { provider: string; config: Record<string, string> }) => api.post('/settings/llm/test', data),
};

// --- Integrations ---
export const integrationsApi = {
  // Status & tokens
  getStatus: () => api.get('/integrations/status'),
  saveToken: (data: { integration_type: string; token: string; base_url?: string; username?: string }) =>
    api.post('/integrations/tokens', data),
  deleteToken: (type: string) => api.delete(`/integrations/tokens/${type}`),
  testConnection: (type: string) => api.post(`/integrations/test/${type}`),
  // Confluence
  confluenceSpaces: () => api.get('/integrations/confluence/spaces'),
  confluencePages: (spaceKey: string) => api.get(`/integrations/confluence/spaces/${spaceKey}/pages`),
  confluencePageContent: (pageId: string) => api.get(`/integrations/confluence/pages/${pageId}`),
  confluenceSyncPage: (pageId: string) => api.post('/integrations/confluence/sync-page', { confluence_page_id: pageId }),
  confluencePushPage: (nexusopsPageId: number) => api.post('/integrations/confluence/push-page', { nexusops_page_id: nexusopsPageId }),
  // Jira
  jiraProjects: () => api.get('/integrations/jira/projects'),
  jiraIssues: (projectKey: string) => api.get(`/integrations/jira/projects/${projectKey}/issues`),
  jiraIssueDetail: (issueKey: string) => api.get(`/integrations/jira/issues/${issueKey}`),
  jiraSyncIssue: (issueKey: string, projectKey?: string) =>
    api.post('/integrations/jira/sync-issue', { issue_key: issueKey, project_key: projectKey || 'NX' }),
  jiraPushItem: (workItemId: number) => api.post('/integrations/jira/push-item', { work_item_id: workItemId }),
  // GitHub
  githubRepos: () => api.get('/integrations/github/repos'),
  githubScanMarkdown: (repoFullName: string) => api.post('/integrations/github/scan-markdown', { repo_full_name: repoFullName }),
  githubMarkdownRecommendations: () => api.get('/integrations/github/markdown-recommendations'),
  githubImportMarkdown: (recommendationId: number) => api.post('/integrations/github/import-markdown', { recommendation_id: recommendationId }),
  // Dashboard feed
  dashboardFeed: () => api.get('/integrations/dashboard-feed'),
};

// --- Governance ---
export const governanceApi = {
  getRules: (projectKey?: string) => api.get('/governance/rules', { params: { project_key: projectKey } }),
  createRule: (data: Record<string, unknown>) => api.post('/governance/rules', data),
  updateRule: (id: number, data: Record<string, unknown>) => api.put(`/governance/rules/${id}`, data),
  getAlerts: (status?: string) => api.get('/governance/alerts', { params: { status } }),
  resolveAlert: (id: number) => api.post(`/governance/alerts/${id}/resolve`),
  getProjectHealth: (projectKey: string) => api.get(`/governance/health/${projectKey}`),
  runStalenessCheck: () => api.post('/governance/staleness-check'),
};

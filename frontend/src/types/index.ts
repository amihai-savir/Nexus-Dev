// --- User ---
export interface User {
  id: number;
  email: string;
  username: string;
  full_name: string;
  role: string;
  is_active: boolean;
  github_username?: string;
  avatar_url?: string;
  created_at: string;
}

export interface Token {
  access_token: string;
  token_type: string;
}

// --- Documents ---
export interface Space {
  id: number;
  name: string;
  slug: string;
  description?: string;
  owner_id: number;
  sensitivity: string;
  created_at: string;
  updated_at: string;
}

export interface Section {
  id: number;
  name: string;
  slug: string;
  description?: string;
  space_id: number;
  parent_section_id?: number;
  order_index: number;
  created_at: string;
  updated_at: string;
}

export interface Page {
  id: number;
  title: string;
  slug: string;
  content?: string;
  content_plain?: string;
  section_id: number;
  author_id: number;
  sensitivity: string;
  staleness_status: string;
  connection_score: number;
  last_reviewed_at?: string;
  created_at: string;
  updated_at: string;
}

export interface PageVersion {
  id: number;
  page_id: number;
  version_number: number;
  title: string;
  content?: string;
  author_id: number;
  change_summary?: string;
  created_at: string;
}

// --- Work Items ---
export type WorkItemType = 'initiative' | 'epic' | 'feature' | 'story' | 'subtask' | 'bug';
export type WorkItemStatus = 'backlog' | 'todo' | 'in_progress' | 'in_review' | 'testing' | 'done' | 'blocked' | 'cancelled';
export type WorkItemPriority = 'critical' | 'high' | 'medium' | 'low';

export interface WorkItem {
  id: number;
  key: string;
  title: string;
  description?: string;
  item_type: WorkItemType;
  status: WorkItemStatus;
  priority: WorkItemPriority;
  story_points?: number;
  assignee_id?: number;
  reporter_id: number;
  parent_id?: number;
  sprint_id?: number;
  board_id?: number;
  project_key: string;
  connection_score: number;
  staleness_status: string;
  labels?: string[];
  custom_fields?: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  resolved_at?: string;
}

export interface Board {
  id: number;
  name: string;
  board_type: 'scrum' | 'kanban';
  project_key: string;
  columns: string[];
  owner_id: number;
  created_at: string;
  updated_at: string;
}

export interface Sprint {
  id: number;
  name: string;
  goal?: string;
  board_id: number;
  start_date?: string;
  end_date?: string;
  is_active: boolean;
  is_completed: boolean;
  created_at: string;
}

// --- Links ---
export type EntityType = 'capability' | 'feature' | 'epic' | 'story' | 'bug' | 'subtask' | 'initiative' | 'design_doc' | 'page' | 'pr' | 'commit' | 'branch' | 'test_case' | 'release' | 'repo';
export type LinkType = 'traces_to' | 'implements' | 'tested_by' | 'documented_by' | 'blocks' | 'depends_on' | 'related_to' | 'parent_of' | 'child_of' | 'caused_by' | 'fixes';

export interface EntityLink {
  id: number;
  source_entity_type: EntityType;
  source_entity_id: number;
  target_entity_type: EntityType;
  target_entity_id: number;
  link_type: LinkType;
  confidence: string;
  confidence_score?: number;
  description?: string;
  created_by_id: number;
  is_stale: number;
  created_at: string;
  updated_at: string;
}

export interface ConnectionScore {
  entity_type: EntityType;
  entity_id: number;
  score: number;
  total_links: number;
  required_links: number;
  missing_link_types: string[];
  status: string;
}

// --- GitHub ---
export interface GitHubRepo {
  id: number;
  github_id: number;
  full_name: string;
  name: string;
  owner: string;
  default_branch: string;
  html_url: string;
  description?: string;
  is_private: boolean;
  connected_by_user_id: number;
  created_at: string;
  synced_at?: string;
}

export interface GitHubPR {
  id: number;
  github_id: number;
  number: number;
  repo_id: number;
  title: string;
  body?: string;
  status: string;
  author: string;
  head_branch: string;
  base_branch: string;
  html_url: string;
  is_linked: boolean;
  ci_status?: string;
  labels?: string[];
  merged_at?: string;
  created_at: string;
  updated_at: string;
}

// --- Search ---
export interface SearchResult {
  entity_type: EntityType;
  entity_id: number;
  title: string;
  snippet?: string;
  score: number;
  metadata?: Record<string, unknown>;
  created_at?: string;
  updated_at?: string;
}

export interface SearchResponse {
  results: SearchResult[];
  total: number;
  query: string;
  took_ms: number;
}

// --- Governance ---
export interface GovernanceAlert {
  id: number;
  rule_id: number;
  severity: string;
  status: string;
  message: string;
  entity_type: string;
  entity_id: number;
  assigned_to_id?: number;
  resolved_at?: string;
  created_at: string;
}

export interface GovernanceHealth {
  project_key: string;
  connectivity_score: number;
  total_artifacts: number;
  connected_artifacts: number;
  orphaned_artifacts: number;
  stale_artifacts: number;
  open_alerts: number;
  governance_violations: number;
}

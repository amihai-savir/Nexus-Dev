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
export type WorkItemType = 'theme' | 'initiative' | 'epic' | 'feature' | 'story' | 'bug' | 'task' | 'subtask';
export type WorkItemStatus = 'backlog' | 'todo' | 'in_progress' | 'in_review' | 'testing' | 'done' | 'blocked' | 'cancelled' | 'active' | 'paused';
export type WorkItemPriority = 'critical' | 'high' | 'medium' | 'low';
export type SeverityLevel = 'critical' | 'major' | 'minor' | 'trivial';
export type RiskLevel = 'low' | 'medium' | 'high';
export type WILinkType = 'blocks' | 'is_blocked_by' | 'relates_to' | 'duplicates' | 'is_duplicated_by' | 'requires' | 'is_required_by' | 'tests' | 'is_tested_by';

export interface WorkItem {
  id: number;
  key: string;
  title: string;
  description?: string;
  item_type: WorkItemType;
  status: WorkItemStatus;
  priority: WorkItemPriority;
  parent_id?: number;
  hierarchy_path?: string;
  assignee_id?: number;
  reporter_id: number;
  team_id?: number;
  story_points?: number;
  time_estimate_minutes?: number;
  time_logged_minutes?: number;
  sprint_id?: number;
  board_id?: number;
  project_key: string;
  start_date?: string;
  due_date?: string;
  resolved_at?: string;
  acceptance_criteria?: string;
  business_value_statement?: string;
  strategic_objective?: string;
  problem_statement?: string;
  success_metrics?: string[];
  user_value_statement?: string;
  definition_of_done?: string[];
  severity?: SeverityLevel;
  environment?: string;
  browser_os?: string;
  root_cause?: string;
  product_area?: string;
  risk_level?: RiskLevel;
  labels?: string[];
  color_label?: string;
  target_quarter?: string;
  release_version?: string;
  fix_version?: string;
  budget?: number;
  progress_pct: number;
  connection_score: number;
  staleness_status: string;
  ai_summary?: string;
  custom_fields?: Record<string, unknown>;
  checklist?: string[];
  children_count?: number;
  created_at: string;
  updated_at: string;
}

export interface WorkItemComment {
  id: number;
  work_item_id: number;
  author_id: number;
  body: string;
  parent_comment_id?: number;
  created_at: string;
  updated_at: string;
}

export interface WorkItemAttachment {
  id: number;
  work_item_id: number;
  file_name: string;
  file_url: string;
  file_size?: number;
  content_type?: string;
  uploaded_by: number;
  created_at: string;
}

export interface ActivityEntry {
  id: number;
  work_item_id: number;
  user_id: number;
  field_changed: string;
  old_value?: string;
  new_value?: string;
  created_at: string;
}

export interface WorkItemLinkEntry {
  id: number;
  source_id: number;
  target_id: number;
  link_type: WILinkType;
  created_by?: number;
  created_at: string;
}

export interface HierarchyNode {
  id: number;
  key: string;
  title: string;
  item_type: WorkItemType;
  status: WorkItemStatus;
  priority: WorkItemPriority;
  assignee_id?: number;
  story_points?: number;
  progress_pct: number;
  children: HierarchyNode[];
}

export interface WorkItemDetail extends WorkItem {
  comments: WorkItemComment[];
  attachments_list: WorkItemAttachment[];
  activity_list: ActivityEntry[];
  links: WorkItemLinkEntry[];
  watchers: number[];
  children: WorkItem[];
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

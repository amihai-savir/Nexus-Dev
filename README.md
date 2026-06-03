# 🧠 NexusOps — Unified Development Intelligence Platform

> A Next-Generation Platform Replacing Confluence + Jira + Jira Align + SharePoint Docs, with Deep GitHub Integration — in One Connected, AI-Powered Workspace.

## Overview

NexusOps eliminates fragmentation across development tools by building a single, deeply connected platform where **every artifact — from a business capability to a line of code — is traceable, governed, searchable, and AI-augmented**.

**North Star:** Nothing ships without a connected trail from business intent to shipped code — enforced, governed, AI-assisted, and always searchable.

## Architecture

### Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3.13 + FastAPI (REST + WebSocket) |
| **Frontend** | React 18 + TypeScript + TailwindCSS + shadcn/ui |
| **Database** | PostgreSQL 16 + pgvector |
| **Cache** | Redis 7 |
| **Search** | PostgreSQL full-text search + pgvector semantic search |
| **Auth** | OAuth 2.0 + JWT |
| **Containerization** | Docker + Docker Compose |

### Project Structure

```
nexusops/
├── backend/               # FastAPI backend
│   ├── app/
│   │   ├── api/           # API route handlers
│   │   ├── core/          # Config, security, database
│   │   ├── models/        # SQLAlchemy ORM models
│   │   ├── schemas/       # Pydantic request/response schemas
│   │   ├── services/      # Business logic layer
│   │   └── main.py        # Application entrypoint
│   ├── alembic/           # Database migrations
│   ├── tests/             # Backend tests
│   └── requirements.txt   # Python dependencies
├── frontend/              # React frontend
│   ├── src/
│   │   ├── components/    # Reusable UI components
│   │   ├── pages/         # Page-level components
│   │   ├── hooks/         # Custom React hooks
│   │   ├── services/      # API client services
│   │   ├── store/         # State management
│   │   └── types/         # TypeScript type definitions
│   └── package.json
├── docker-compose.yml     # Multi-service orchestration
└── README.md
```

## Core Modules (Phase 1)

### 1. Document & Knowledge Hub
- Block-based rich-text page editor
- Hierarchical Spaces → Sections → Pages structure
- File versioning and document management
- Page-level change history and rollback
- Connection Score — completeness indicator for document linkage

### 2. Work Tracking & Agile Board
- **6-level agile hierarchy**: Theme → Initiative → Epic → Feature → Story/Bug → Task/Sub-task
- Strict parent-child enforcement (e.g., Stories must live under Features)
- Rollup progress & story points from children to parents
- Cascade status updates (auto-close parent when all children done)
- Scrum/Kanban boards, sprint planning, backlog views
- Comments, attachments, watchers, work item links, activity log
- Teams with project assignments
- Frontend: hierarchy tree view, board view, list view, detail panel, create modal
- **AI-powered**: Story writer, acceptance criteria generator, item decomposer, improvement suggester

### 3. GitHub Deep Integration
- Branches, PRs, commits auto-linked to Stories/Bugs
- PR titles auto-stamped with linked ticket IDs
- Unlinked PR detector
- CI/CD status bubbled up to Epic/Feature level

### 4. Connectivity Engine
- Universal Entity Graph with bidirectional traceability
- Connection Score per artifact
- Forward/backward trace: Capability → Feature → Story → PR → Code → Test → Deployment
- Staleness detection and data freshness rules

### 5. Hybrid Search
- Unified search across all entity types
- Keyword + vector semantic search
- Filters by entity type, project, team, date, status

### 6. Rules Engine
- Configurable enforcement rules (hard/soft mode)
- Story completion gates
- Unlinked PR blocking
- Stale doc warnings

## Getting Started

### Prerequisites
- Docker & Docker Compose
- Node.js 20+ (for frontend development)
- Python 3.12+ (for backend development)

### Quick Start (Docker)

```bash
# Clone the repository
git clone <repo-url>
cd nexusops

# Start all services
docker-compose up -d

# Backend: http://localhost:8000
# Frontend: http://localhost:3000
# API Docs: http://localhost:8000/docs
```

### Local Development (no Docker required)

The backend defaults to **SQLite** when no `DATABASE_URL` env var is set, so you can run locally without PostgreSQL or Docker.

```powershell
# One-command start (PowerShell) — installs deps, starts both servers:
.\start.ps1

# Or skip dependency install:
.\start.ps1 -SkipInstall
```

Or manually:

```bash
# Backend
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev   # Starts on http://localhost:3000, proxies /api to backend
```

### Running Integration Tests

```bash
# With backend running on port 8001:
cd backend
python tests/test_api_integration.py
```

## AI / LLM Configuration

NexusOps uses a **pluggable LLM provider framework**. Configure your preferred AI provider via **Settings** in the UI (`/settings`).

### Supported Providers

| Provider | Description | Setup |
|---|---|---|
| **OpenAI** | GPT-4o, GPT-4o-mini, o1, etc. | Get API key from [platform.openai.com](https://platform.openai.com) |
| **Anthropic Claude** | Claude Sonnet, Opus, Haiku | Get API key from [console.anthropic.com](https://console.anthropic.com) |
| **Ollama (Local)** | Run models locally (Llama 3, Mistral, etc.) | Install [Ollama](https://ollama.ai), no API key needed |
| **Mock (Offline)** | Placeholder responses for demo/testing | No configuration needed |

**Dell Internal Only**: If you're on Dell's network, a Dell AIA provider is also available (requires `aia_auth` SSO client).

### Configuration Steps

1. Navigate to **Settings** (`/settings`) in the UI
2. Select your provider (OpenAI, Anthropic, Ollama, or Mock)
3. Enter your API key and model name
4. Click **Test Connection** to verify
5. Click **Save Settings**

All AI features (content generation, work item AI, inline editor AI) will use your configured provider.

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | Database connection string | `sqlite+aiosqlite:///./nexusops.db` (local) / `postgresql+asyncpg://...` (prod) |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `SECRET_KEY` | JWT secret key | (required) |
| `GITHUB_CLIENT_ID` | GitHub OAuth App client ID | (optional) |
| `GITHUB_CLIENT_SECRET` | GitHub OAuth App secret | (optional) |
| `GITHUB_WEBHOOK_SECRET` | GitHub webhook secret | (optional) |

## API Documentation

Once running, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Phase 1 Status

| Module | Backend API | Frontend UI | Tests |
|---|---|---|---|
| Authentication | ✅ Register + Login + JWT | ✅ Login / Register pages | ✅ |
| Document Hub | ✅ Spaces / Sections / Pages / Versions | ✅ CRUD UI | ✅ |
| Work Tracker | ✅ 6-level hierarchy + comments/watchers/links/activity/teams + AI | ✅ Tree/Board/List views + detail panel + AI assistant | ✅ |
| Connectivity Engine | ✅ Links / Scores / Tracing | ✅ (via Dashboard) | ✅ |
| GitHub Integration | ✅ Repos / PRs / Webhooks / Unlinked PR detect | ✅ Repo + PR views | ✅ |
| Search | ✅ Unified hybrid search | ✅ Search page | ✅ |
| Governance | ✅ Rules / Alerts / Health / Staleness check | ✅ Rules + Alerts UI | ✅ |
| **Data Import** | ✅ Confluence XML/HTML + Jira CSV/JSON | ✅ Import page with file upload + data preview | ✅ |
| **Data Export** | ✅ Confluence-compatible HTML ZIP export | ✅ Export button per space | ✅ |
| **Enhanced Documents** | ✅ Rich editor, hierarchy, attachments, permissions | ✅ TipTap editor + tree view + file uploads | ⏳ |
| **AI Assistant** | ✅ Dell AIA GenAI (SSO) + mock fallback — editor AI + work-item AI | ✅ Inline editor AI + work-item AI panel | ✅ |
| **Live Integrations** | ✅ Confluence + Jira + GitHub PAT — bi-directional sync, dashboard feed, markdown recommendations | ✅ Integrations page with token config, browse, sync, push | ⏳ |

**55/55 backend integration tests passing** (29 core + 26 import).

### Enhanced Document Hub (v0.3.0)

**Rich Text Editor** (TipTap):
- Full formatting: Bold, italic, underline, strikethrough, code
- Headings (H1-H6), lists (bullet, numbered), blockquotes
- Text alignment, colors (8 colors), highlighting
- Tables with add/delete rows/columns
- Images, links, horizontal rules
- Subscript, superscript
- Undo/redo

**Hierarchical Structure**:
- Spaces → Sections → Pages → Sub-pages (unlimited nesting)
- Collapsible tree view with expand/collapse
- Drag-to-reorder (order_index)
- Context menu for quick actions

**File Attachments**:
- Upload files to pages (100MB limit)
- Supported: Documents (PDF, Office), images, archives, code files
- Download, preview, delete attachments
- File metadata: size, upload date, uploader

**Permissions System**:
- 4 levels: VIEW, COMMENT, EDIT, ADMIN
- Per-page permissions for specific users or all users
- Page author always has ADMIN access
- Permission inheritance from space/section (planned)

**Audit Trail**:
- Track page author, last editor
- Created/modified timestamps
- Version history with change summaries
- Diff view (planned)

### Data Import

Import your existing data from Confluence and Jira:

| Source | Formats | What Gets Imported |
|---|---|---|
| **Confluence** | `.xml` (entities.xml), `.zip` (HTML export) | Spaces → Sections → Pages with full hierarchy, content (extracted from `#main-content`), embedded images & file attachments, author & date metadata |
| **Jira** | `.csv` (Issue Navigator export), `.json` (REST API) | Board, Sprints, Work Items (Epics, Stories, Bugs, Sub-tasks) with status, priority, story points, labels, and all original Jira fields preserved in `custom_fields` |

**Confluence HTML Import Details**:
- Parses `index.html` for nested page tree hierarchy
- Extracts clean body content from `#main-content` (strips Confluence chrome)
- Imports embedded images and file attachments to local storage
- Rewrites attachment URLs in page content to NexusOps download endpoints
- Preserves author name and creation date from page metadata
- Strips oversized Confluence CSS class attributes while keeping HTML structure

All original data points are preserved — Jira keys, assignees, reporters, components, fix versions, timestamps — accessible via the work item detail view.

### Data Export

Export spaces as Confluence-compatible HTML ZIP for migration back to Confluence:

| Endpoint | Description |
|---|---|
| `GET /documents/spaces/{id}/export/confluence` | Download space as HTML ZIP with index.html, page files, and attachments |

**Export Format** (Confluence-compatible):
- `SpaceKey/index.html` — space metadata table + nested `<ul>` page tree
- `SpaceKey/PageSlug_ID.html` — each page with breadcrumbs, title, author, body content
- `SpaceKey/attachments/PageID/filename` — all page attachments
- `SpaceKey/styles/site.css` — basic CSS for readability
- Round-trip tested: export → re-import preserves all pages, hierarchy, and attachments

### Live Integrations — Confluence, Jira & GitHub (v0.7.0)

NexusOps can connect to your existing Confluence, Jira, and GitHub instances via API tokens for **live, bi-directional sync**.

| Integration | What You Get |
|---|---|
| **Confluence** | Browse spaces & pages, pull pages into NexusOps wiki, edit locally, push changes back to Confluence |
| **Jira** | Browse projects & issues, sync issues into NexusOps work items, edit locally, push updates back to Jira |
| **GitHub** | List repos via PAT, scan for `.md` files, recommend importing them as wiki docs, unified activity feed |

**Setup:**
1. Go to **Integrations** (`/integrations`) in the sidebar
2. Enter your Atlassian email + API token (from [id.atlassian.com](https://id.atlassian.com)) or GitHub PAT
3. Click **Test Connection** to verify
4. Browse remote content and click **Sync** to pull into NexusOps

**Key Features:**
- **Encrypted token storage** — tokens are encrypted with Fernet (AES) using the app's SECRET_KEY
- **Bi-directional sync** — pull from origin, edit in NexusOps, push back
- **Unified Dashboard Feed** — see recent updates from all connected tools in one place
- **Markdown Recommendations** — scan GitHub repos for `.md` files and import them as rich wiki docs
- **Per-user tokens** — each user configures their own credentials; no shared service accounts needed

**API Endpoints:**

| Category | Endpoints |
|---|---|
| **Token Management** | `GET /integrations/status`, `POST /integrations/tokens`, `DELETE /integrations/tokens/{type}`, `POST /integrations/test/{type}` |
| **Confluence** | `GET /integrations/confluence/spaces`, `GET /integrations/confluence/spaces/{key}/pages`, `POST /integrations/confluence/sync-page`, `POST /integrations/confluence/push-page` |
| **Jira** | `GET /integrations/jira/projects`, `GET /integrations/jira/projects/{key}/issues`, `POST /integrations/jira/sync-issue`, `POST /integrations/jira/push-item` |
| **GitHub** | `GET /integrations/github/repos`, `POST /integrations/github/scan-markdown`, `GET /integrations/github/markdown-recommendations`, `POST /integrations/github/import-markdown` |
| **Dashboard** | `GET /integrations/dashboard-feed` |

### Work Items AI Features (v0.6.0)

| Feature | Endpoint | Description |
|---|---|---|
| **Story Writer** | `POST /ai/work/write-story` | Generate full user story body (description, AC, DoD, SP estimate) from a title |
| **AC Generator** | `POST /ai/work/generate-ac` | Given/When/Then acceptance criteria from title + description |
| **Decomposer** | `POST /ai/work/decompose` | Break large items into 3-8 child items with estimates |
| **Improvement Suggester** | `POST /ai/work/suggest-improvements` | Improved title, description, and actionable tips |
| **Hierarchy Validator** | `POST /ai/work/validate-hierarchy` | Detect Agile anti-patterns in item hierarchy |

All AI features gracefully fall back to mock responses when Dell AIA is unavailable.

## Key Dependencies

### Backend (Python)
- FastAPI 0.115, SQLAlchemy 2.0, asyncpg, aiosqlite
- python-jose (JWT), passlib + bcrypt (auth)
- httpx (GitHub + Confluence + Jira API), python-slugify
- cryptography (Fernet encryption for integration tokens)
- pydantic 2.10, pydantic-settings
- openai (Dell AIA GenAI client), certifi

### Frontend (TypeScript)
- React 18, React Router 6, Vite 6
- TailwindCSS 3, Lucide React (icons)
- Axios, Zustand (state), React Query
- React Hot Toast (notifications)

## License

Proprietary — All Rights Reserved.

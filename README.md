# R&D Manager

A Flask-based research & development management platform with integrated AI capabilities for problem analysis, technology scouting, solution generation, and export. Built for R&D teams who need to track problems from discovery through investigation to prototype delivery.

---

## Table of Contents

- [Overview](#overview)
- [Getting Started](#getting-started)
- [User Guide](#user-guide)
- [Application Architecture](#application-architecture)
- [Core Entities](#core-entities)
- [AI Features](#ai-features)
- [Export](#export)
- [Authentication](#authentication)
- [Dashboard](#dashboard)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Testing](#testing)

---

## Overview

R&D Manager provides a structured pipeline for managing the full lifecycle of research problems:

```
Problem → Refine → Map → Scout → Investigate → Prototype → Hand Off
```

Each stage is supported by manual workflow tools and optional AI-powered analysis. The platform connects demand-side challenges (Problems) with supply-side technologies (Radar Items) through Investigations, ultimately producing Prototypes ready for handoff.

---

## Getting Started

### Prerequisites

- Python 3.10+
- An [Anthropic API key](https://console.anthropic.com/) for AI features

### Installation

```bash
# Clone the repo
git clone <repo-url> && cd rd-manager

# Create a virtual environment and install dependencies
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Configure environment
cp .env.example .env   # then edit .env with your API key
```

### Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | Yes | — | API key for Claude AI features |
| `ANTHROPIC_MODEL` | No | `claude-sonnet-4-20250514` | Model used for all AI calls |
| `SECRET_KEY` | No | Auto-generated | Flask session secret |

### Running

```bash
source venv/bin/activate
flask run
```

The app starts on `http://localhost:5000`. On first run the SQLite database is created automatically. Register a user account, then log in.

---

## User Guide

This section walks through a typical workflow from registering your first account to handing off a prototype.

### 1. Register and Log In

Navigate to `http://localhost:5000`. You'll be redirected to the login page. Click **Register** to create an account (username + password, minimum 6 characters). After registering, log in with your credentials. All routes require authentication.

### 2. Create a Problem

From the sidebar, click **Problems** → **New Problem**. Fill in the key fields:

- **Title** — a short, descriptive name for the challenge
- **Description** — detailed context about the problem
- **Source Name / Team** — who raised the problem
- **Category** — classify the domain (e.g. "Infrastructure", "Data", "UX")
- **Impact & Urgency** — used to calculate priority score
- **Tags** — comma-separated labels for filtering

The problem starts in **New** status. As you progress through the pipeline, update the status: New → Triaged → Investigating → Prototyping → Closed.

### 3. Refine the Problem (AI)

On the problem detail page, click the **Refine** button. The AI will analyse your description and produce:

- A concise restated summary
- 4–8 sub-challenges with priorities
- 3–6 key questions to resolve
- Explicit scope boundaries (in-scope / out-of-scope)

The refined output is saved to the problem and automatically used as context by the Scout and Solver features. You can re-run the refiner at any time to update it.

### 4. Map the Problem Space (AI)

Click **Map Problem Space** to generate a hierarchical mindmap. This produces a tree of branches and sub-branches representing the problem's dimensions, plus cross-cutting connections between them. The map gives you and your team a shared understanding of the problem's structure.

### 5. Scout for Technologies (AI)

Navigate to the **Scout** tab on the problem detail page. Click **Run Scout** and optionally specify:

- **Topic** — narrow the search focus (e.g. "edge inference")
- **Time range** — how far back to search (week, fortnight, month, quarter, year)

The scout searches the web for relevant technologies and produces a report with 6–10 findings. Each finding includes a title, description, source link, relevance rating, and maturity estimate.

To track a promising finding, click **Add to Radar** — this creates a Radar Item linked to the problem automatically.

### 6. Add Radar Items

Radar items represent supply-side technologies that may help solve your problems. You can create them in two ways:

- **Manually**: from the problem detail page, navigate to the Radar section and click **New Radar Item**
- **From Scout**: promote a scout finding with one click (see step 5)

Track each item's maturity (Emerging → Maturing → Established), relevance (High / Medium / Low), and status (Watching → Evaluating → Adopted → Archived).

### 7. Create Investigations

When you're ready to dig deeper, create an **Investigation** from the sidebar (Investigations → New). An investigation is your lab notebook:

- State a **hypothesis** to test
- Document your **approach** and **findings**
- Record a **recommendation**: Pursue Prototype, Park, Abandon, or Needs More Research
- Track **effort** (hours / days / weeks) and **owner**

Link investigations to relevant problems and radar items using the association controls on the detail page. You can link multiple problems to the same investigation and vice versa.

### 8. Generate Solutions (AI Solver)

On the problem detail page, click **Solve**. The solver gathers all available context (description, refined analysis, problem map, radar items, investigations, prototypes) and generates 3–4 distinct approaches. You can optionally:

- Select scout reports to include as intelligence input
- Add free-text guidance in the "additional info" field

Each approach includes a title, summary, rationale, relevant items, estimated effort, and risk level.

**Go deeper**: Click **Expand Tasks** on any approach to get 5–8 implementation tasks, each with a self-contained prompt. Click **Expand Sub-tasks** on any task for further breakdown (3–6 sub-tasks). All solver runs are saved to your history — you can upvote, label, or export them.

### 9. Build Prototypes

Create a **Prototype** from the sidebar (Prototypes → New). Track:

- **Stage**: Scoping → Active Development → Demo Ready → Handed Off → On Hold → Retired
- **Handoff status**: Not Started → In Progress → Complete
- **Decision log**: add timestamped entries recording decisions, rationale, and author as you go
- **Links**: demo URL, repo URL, target team, acceptance criteria

Link prototypes to the originating problems. The decision log is particularly useful for portfolio reviews and post-mortems.

### 10. Collaborate with Comments

Every entity (Problem, Radar Item, Investigation, Prototype) has a comments section at the bottom of its detail page. Use comments for discussion, status updates, and activity logging. Comments show the author and timestamp.

### 11. Export

From any problem detail page, use the **Export** dropdown:

- **Markdown** — a structured document with all problem data, refined analysis, radar items, and solver output
- **PowerPoint** — a presentation-ready deck with one slide per section

Exports bundle everything associated with the problem into a single downloadable file.

### Typical Weekly Workflow

| Day | Activity | Where in the app |
|---|---|---|
| Monday | **Triage** — review new problems, score impact/urgency | Problems → filter by "New" |
| Monday | **Scout** — run AI scouts on high-priority problems | Problem detail → Scout tab |
| Tuesday–Thursday | **Investigate** — run experiments, document findings | Investigations |
| Thursday | **Radar Review** — reassess technology items | Radar Items (via Problems) |
| Friday | **Solve & Plan** — generate approaches for next sprint | Problem detail → Solver |
| Ongoing | **Prototype** — build and track deliverables | Prototypes |

---

## Application Architecture

### High-Level Overview

R&D Manager follows a classic **server-rendered MVC architecture** using Flask. The browser makes standard HTTP requests; the server renders HTML via Jinja2 templates and returns complete pages. AI features use asynchronous-style JSON endpoints called from vanilla JavaScript on the client.

```
┌─────────────────────────────────────────────────────────┐
│                      Browser                            │
│  Jinja2-rendered HTML + vanilla JS for AI interactions  │
└──────────────────────┬──────────────────────────────────┘
                       │ HTTP (HTML forms + JSON for AI)
┌──────────────────────▼──────────────────────────────────┐
│                   Flask Application                     │
│                                                         │
│  ┌─────────┐  ┌──────────┐  ┌────────────────────────┐ │
│  │  Routes  │→ │  Models  │→ │  SQLite (SQLAlchemy)   │ │
│  │(Blueprints)│ │  (ORM)  │  │  instance/rd_manager.db│ │
│  └────┬─────┘  └──────────┘  └────────────────────────┘ │
│       │                                                  │
│  ┌────▼──────────────────┐                              │
│  │      Services         │                              │
│  │  ai_refiner.py        │──→  Anthropic API (Claude)   │
│  │  ai_scout.py          │──→  (+ web_search tool)      │
│  │  ai_solver.py         │                              │
│  │  export_service.py    │──→  .md / .pptx files        │
│  └───────────────────────┘                              │
└─────────────────────────────────────────────────────────┘
```

### Layer Breakdown

#### 1. Presentation Layer (Templates + Static Assets)

- **`templates/base.html`** — master layout with a collapsible sidebar, breadcrumb bar, and content area
- **Page templates** — one directory per entity (problems, radar, investigations, prototypes, scout) plus auth and dashboard
- **`static/styles.css`** — a design token system using CSS custom properties (colours, spacing, typography) with a component library (buttons, forms, cards, tables, badges, alerts) and responsive breakpoints
- **Client-side JS** — inline scripts in templates handle AI feature interactions (refine, map, scout, solve) by posting to JSON endpoints and updating the DOM with results. No JavaScript build step or framework.

#### 2. Routing Layer (Flask Blueprints)

Each domain has its own Blueprint, registered in `app.py`:

| Blueprint | URL prefix | Responsibility |
|---|---|---|
| `auth` | `/auth` | Registration, login, logout |
| `dashboard` | `/` | Landing page with summary stats |
| `problems` | `/problems` | Problem CRUD + linking |
| `radar` | `/problems/<id>/radar` | Radar item CRUD (nested under problem) |
| `investigations` | `/investigations` | Investigation CRUD + linking |
| `prototypes` | `/prototypes` | Prototype CRUD + decision log |
| `comments` | `/comments` | Polymorphic comment creation |
| `scout` | `/problems/<id>/scout` | Scout run + report viewing + finding promotion |
| `solver` | `/problems/<id>/solve` | Approach generation + task breakdown + history |
| `refiner` | `/problems/<id>` | Refine + map endpoints |
| `audio` | `/problems/<id>/audio` | Audio summary generation, status polling, MP3 check |

Routes handle request parsing, authentication checks (`@login_required`), model operations, and template rendering. AI routes return JSON for client-side consumption.

#### 3. Service Layer

Business logic for AI and export is separated into `services/`:

- **`ai_refiner.py`** — sends problem context to Claude and parses structured JSON responses for refinement (sub-challenges, key questions, scope) and space mapping (branches, connections)
- **`ai_scout.py`** — uses the Anthropic SDK with the `web_search_20250305` tool to search the web. Enriches queries with refined descriptions and problem maps when available. Parses results into ScoutReport + ScoutFinding records.
- **`ai_solver.py`** — assembles a comprehensive context bundle (problem, radar, investigations, prototypes, refined data, scout intelligence) and generates approaches with optional task and sub-task expansion. Caches results in `instance/solver_cache/`.
- **`export_service.py`** — generates Markdown documents and PowerPoint presentations from problem data using python-pptx.

#### 6. Audio Overview Module (`audio_overview/`)

A standalone module that integrates Google NotebookLM to generate podcast-style audio summaries of problems.

- **`service.py`** — `AudioOverviewService` orchestrates the full pipeline: create notebook → upload text → request audio → poll for completion → download MP3
- **`progress.py`** — `ProgressReporter` emits (message, percentage) updates to a callback, decoupling pipeline logic from the UI
- **Route (`routes/audio.py`)** — exposes three endpoints: generate (POST, kicks off a background thread), status (GET, polled by frontend), and check (GET, detects existing MP3 on page load)
- **Background execution** — uses `threading.Thread` with its own `asyncio` event loop and Flask app context, since Flask lacks native async background tasks. Job state is stored in an in-memory dict (safe for single-process Flask).

#### 4. Data Layer (Models + SQLite)

All models are defined in `models.py` using Flask-SQLAlchemy:

```
┌──────────┐     M:N      ┌───────────────┐     M:N      ┌───────────┐
│ Problem  │◄────────────►│ Investigation │◄────────────►│ RadarItem │
│          │              │               │              │           │
│          │◄──M:N──────►│               │              │           │
│          │  (prototypes)│               │──N:1────────►│           │
└────┬─────┘              └───────────────┘  (spawns)    └───────────┘
     │                                         │
     │ M:N                                     │
     ▼                                         ▼
┌──────────┐                            ┌───────────┐
│Prototype │◄───────────────────────────│           │
└──────────┘     (investigation FK)     └───────────┘

┌──────────┐     M:N      ┌─────────────┐    1:N     ┌──────────────┐
│ Problem  │◄────────────►│ ScoutReport │───────────►│ ScoutFinding │
└──────────┘              └─────────────┘            └──────────────┘

┌──────────┐    1:N       ┌───────────┐
│ Problem  │─────────────►│ SolverRun │
└──────────┘              └───────────┘

┌─────────┐  (polymorphic — entity_type + entity_id)
│ Comment │──────────────► Problem | RadarItem | Investigation | Prototype
└─────────┘
```

**Association tables** (five) manage the many-to-many relationships: `problem_investigations`, `radar_item_investigations`, `problem_prototypes`, `problem_radar_items`, `problem_scout_reports`.

**Database**: SQLite via SQLAlchemy. The database file (`instance/rd_manager.db`) is auto-created on first run. No migrations tool is used — tables are created via `db.create_all()`.

#### 5. Authentication

Session-based authentication using Flask-Login:

1. User registers → password hashed with Werkzeug → stored in `User` model
2. User logs in → session cookie created → `@login_required` gates all core routes
3. `app.py` registers a `load_user` callback that fetches the user by session ID

No role-based access control — all authenticated users have full access.

### AI Integration Pattern

All AI features follow the same pattern:

1. **Route** receives a POST request and gathers entity data from the database
2. **Service** assembles a prompt with structured context, calls the Anthropic API with `response_format=json`, and parses the response
3. **Route** persists the result (to the entity or as a new record) and returns JSON
4. **Client JS** receives the JSON and updates the DOM without a full page reload

The Scout service is unique in that it uses Claude's `web_search_20250305` tool capability, allowing the model to search the web during its response generation.

### Request Flow Example

Here's how a "Run Scout" request flows through the system:

```
Browser                    Flask                     Service                  Anthropic API
  │                          │                          │                          │
  │  POST /scout/run         │                          │                          │
  │  {topic, time_range}     │                          │                          │
  │─────────────────────────►│                          │                          │
  │                          │  load problem + context   │                          │
  │                          │─────────────────────────►│                          │
  │                          │                          │  build prompt + call API  │
  │                          │                          │─────────────────────────►│
  │                          │                          │                          │
  │                          │                          │  (Claude searches web)    │
  │                          │                          │◄─────────────────────────│
  │                          │                          │                          │
  │                          │  ScoutReport + Findings   │                          │
  │                          │◄─────────────────────────│                          │
  │                          │                          │                          │
  │  JSON {report, findings} │                          │                          │
  │◄─────────────────────────│                          │                          │
  │                          │                          │                          │
  │  (JS updates DOM)        │                          │                          │
```

### Design Decisions

| Decision | Rationale |
|---|---|
| **Server-rendered HTML** over SPA | Simpler deployment, no JS build step, better for internal tools with low traffic |
| **SQLite** over PostgreSQL | Zero-config, single-file database, suitable for team-scale usage |
| **No migrations** | Small team, early-stage — `db.create_all()` handles schema. Consider adding Flask-Migrate for production |
| **Blueprints per domain** | Clear separation of concerns, each file stays under ~400 lines |
| **Many-to-many relationships** | R&D work is non-linear — one investigation may address multiple problems, one technology may apply to many |
| **Polymorphic comments** | Single table for comments on all entity types avoids schema duplication |
| **JSON fields for structured data** | Tags, artifacts, decision logs, and AI outputs stored as JSON columns — flexible without needing extra tables |
| **Vanilla JS for AI interactions** | AI calls are the only dynamic UI; a framework would be overkill for a few fetch + DOM-update patterns |

---

## Core Entities

Four core entities connected by many-to-many relationships:

```
Problem ←——M:N——→ Investigation ←——M:N——→ RadarItem
Problem ←——M:N——→ Prototype    ←——N:1——→ Investigation
Problem ←——M:N——→ ScoutReport  ——1:N——→ ScoutFinding
```

### Problems

The central entity. A problem represents a demand-side challenge or opportunity that the R&D team is tracking.

- **Fields**: title, description, source (name & team), category, impact, urgency, priority score, status, closure reason, tags
- **Statuses**: New → Triaged → Investigating → Prototyping → Closed
- **Closure reasons**: Solved, Not Viable, Deferred, Duplicate, Out of Scope
- **Relationships**: links to Investigations, Prototypes, Radar Items, and Scout Reports (all many-to-many)

Filtering by status and category is available on the list view. Problems are sorted by priority score (descending).

### Radar Items

Supply-side technologies, tools, or approaches that may be relevant to one or more problems. Radar items are nested under a parent problem.

- **Fields**: name, category, summary, maturity, relevance, source URL, date spotted, status, notes, tags
- **Maturity levels**: Emerging, Maturing, Established
- **Relevance**: High, Medium, Low
- **Statuses**: Watching → Evaluating → Adopted → Archived

Radar items can be created manually or promoted from AI Scout findings with one click.

### Investigations

Research activities that explore a problem or evaluate a radar item. Serves as a lab notebook.

- **Fields**: title, hypothesis, approach, findings, recommendation, status, owner, start/end dates, effort estimate, artifacts (JSON), tags
- **Statuses**: Planned → In Progress → Blocked → Complete
- **Recommendations**: Pursue Prototype, Park, Abandon, Needs More Research
- **Effort estimates**: Hours, Days, Weeks
- **Relationships**: links to Problems and Radar Items; can spawn a Prototype

### Prototypes

Deliverable artifacts built from investigation findings, tracked through to team handoff.

- **Fields**: name, description, stage, owner, target team, acceptance criteria, start date, demo URL, repo URL, tech stack (JSON), handoff status, decision log (JSON), tags
- **Stages**: Scoping → Active Development → Demo Ready → Handed Off → On Hold → Retired
- **Handoff status**: Not Started → In Progress → Complete
- **Decision log**: timestamped entries recording decision, rationale, and author

### Comments

A polymorphic comment system that attaches to any entity type (Problem, Radar Item, Investigation, or Prototype) for team discussion and activity logging.

---

## AI Features

All AI features use the Anthropic SDK and are powered by Claude. Each feature is manually triggered by the user — nothing runs automatically.

### Problem Refiner

Expands a problem description into a structured analysis.

- **Trigger**: "Refine" button on the problem detail page
- **Output**:
  - **Refined summary** — concise 2–3 sentence restatement
  - **Sub-challenges** (4–8) — each with title, description, and priority
  - **Key questions** (3–6) — critical unknowns to resolve
  - **Scope boundaries** — explicit in-scope and out-of-scope items
- **Used by**: Scout searches and Solver prompts automatically incorporate the refined description when available

### Problem Space Mapper

Creates a hierarchical mindmap of the problem space.

- **Trigger**: "Map Problem Space" button on the problem detail page
- **Output**:
  - **Central topic** with label and description
  - **Branches** — recursive tree structure (4–7 top-level) with sub-branches
  - **Connections** (3–6) — cross-cutting links between branches with rationale
- **Used by**: Scout and Solver include the map as contextual input when available

### AI Scout

Automated technology scouting that searches the web for recent developments relevant to a problem.

- **Trigger**: "Run Scout" from the problem's Scout tab, with optional topic and time range (week / fortnight / month / quarter / year)
- **Output**: a Scout Report containing 6–10 findings, each with:
  - Title, category, description
  - Source URL and title
  - Relevance rating (High / Medium / Low)
  - Maturity estimate (Emerging / Maturing / Established)
  - Tags
- **Promote to Radar**: each finding has an "Add to Radar" button that creates a Radar Item and links it to the problem
- **Search**: full-text search across all scout reports and findings for a problem
- **Context enrichment**: if a refined description or problem space map exists, scout searches are automatically augmented with sub-challenges and problem dimensions

### Problem Solver

Generates implementation approaches for a problem using all available context.

- **Trigger**: "Solve" button on the problem detail page
- **Inputs**:
  - Optional selection of scout reports to include as intelligence
  - Optional free-text "additional info" field for user guidance
- **Context gathered automatically**: problem description, radar items, investigations, prototypes, refined description, problem space map
- **Output**: 3–4 distinct approaches, each with:
  - Title, summary, rationale
  - Relevant items (radar/investigation references)
  - Estimated effort and risk level

#### Go Deeper

- **Approach → Tasks**: expand any approach into 5–8 implementation tasks, each with a self-contained prompt suitable for a developer (human or AI)
- **Task → Sub-tasks**: further break any individual task into 3–6 detailed sub-tasks

#### Solver History

- All solver runs are saved per-user and can be browsed from the problem detail page
- Runs can be upvoted, given custom labels, or deleted
- Tasks can be exported as a plain-text prompt document

### Audio Summary (NotebookLM)

Generates a podcast-style audio overview of a problem using Google NotebookLM. All problem data is assembled into a comprehensive document and sent as the source material.

- **Trigger**: "Audio Summary" button in the page actions bar on the problem detail page
- **Customisable instructions**: an editable text field lets you control the tone and audience level (default: "Make it engaging and accessible to people with mid-level understanding of technical concepts")
- **Data included**: description, refined analysis, problem space map, radar items, scout reports with findings, investigations, prototypes, solver runs (up to 3 most recent), and comments
- **Output**: MP3 file playable in an in-app HTML5 audio player with a download link
- **Timing**: generation takes 1–5 minutes (runs as a background job with progress polling every 5 seconds)
- **Caching**: on page reload, if an MP3 already exists for the problem, the player appears automatically

#### Setup

```bash
pip install "notebooklm-py[browser]==0.3.3"
playwright install chromium
notebooklm login   # one-time Google OAuth — opens a browser
```

Credentials are saved to `~/.notebooklm/` and reused automatically.

#### Limitations

- Requires a Google account with NotebookLM access
- Uses undocumented Google APIs — may break on NotebookLM updates
- Not suitable for high-volume or real-time use cases
- Pin dependency to `notebooklm-py==0.3.3` and test after any upgrade

---

## Export

Problem-level export bundles all key data into a single downloadable file. Available from the **Export** dropdown on any problem detail page.

### Markdown (.md)

A structured document containing:

- Problem metadata (status, impact, urgency, category, tags, source)
- Description (original)
- Refined analysis (summary, sub-challenges, key questions, scope)
- Problem space map (branches and connections as nested lists)
- Radar items (table with name, category, maturity, relevance, status)
- Most recent solver output (approaches with tasks and sub-tasks)

### PowerPoint (.pptx)

A presentation with slides for:

- Title slide
- Description
- Refined analysis (sub-challenges)
- Key questions
- Problem space map
- Radar items (table)
- One slide per solver approach with task breakdowns

### Audio Summary (.mp3)

A podcast-style audio overview generated via Google NotebookLM. Includes all problem data (description, refined analysis, investigations, prototypes, scout reports, solver output, comments). See the [Audio Summary](#audio-summary-notebooklm) section under AI Features for setup and details.

---

## Authentication

Session-based authentication via Flask-Login. All routes require login.

- **Register**: `/auth/register` — username + password (minimum 6 characters)
- **Login**: `/auth/login`
- **Logout**: `/auth/logout`

Passwords are stored as hashed values using Werkzeug's security utilities.

---

## Dashboard

The landing page (`/`) provides a high-level overview:

- **Summary cards**: counts for Problems, Radar Items, Investigations, and Prototypes (with status breakdowns)
- **Scout stats**: total completed reports, total findings, date of last run
- **Recent activity**: the 5 most recent Problems, Investigations, and Prototypes

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Flask 3.1, Python 3.12 |
| Database | SQLite via Flask-SQLAlchemy |
| Auth | Flask-Login (session-based) |
| AI | Anthropic SDK (Claude Sonnet) |
| Audio | notebooklm-py (Google NotebookLM) |
| Export | python-pptx (PowerPoint), native Markdown |
| Frontend | Jinja2 templates, vanilla JS, custom CSS |
| Testing | pytest |

No JavaScript build tools. No npm. No Docker required.

---

## Project Structure

```
rd-manager/
├── app.py                  # App factory, blueprint registration
├── config.py               # Config classes (prod / test)
├── models.py               # SQLAlchemy models
├── requirements.txt
├── .env                    # API keys (not committed)
├── routes/
│   ├── auth.py             # Login / register / logout
│   ├── dashboard.py        # Dashboard view
│   ├── problems.py         # Problem CRUD
│   ├── radar.py            # Radar item CRUD (nested under problems)
│   ├── investigations.py   # Investigation CRUD
│   ├── prototypes.py       # Prototype CRUD
│   ├── comments.py         # Polymorphic comments
│   ├── scout.py            # AI Scout endpoints
│   ├── solver.py           # AI Solver + export endpoints
│   ├── refiner.py          # AI Refiner + Mapper endpoints
│   └── audio.py            # Audio summary generation + status polling
├── services/
│   ├── ai_solver.py        # Approach generation, task breakdown
│   ├── ai_scout.py         # Web-search scouting
│   ├── ai_refiner.py       # Problem refinement + space mapping
│   └── export_service.py   # Markdown + PPTX generation
├── audio_overview/
│   ├── __init__.py          # Module exports
│   ├── service.py           # NotebookLM audio pipeline
│   └── progress.py          # Progress reporting callback
├── templates/
│   ├── base.html           # Layout with sidebar nav
│   ├── dashboard.html
│   ├── auth/               # login.html, register.html
│   ├── problems/           # list, form, detail
│   ├── radar/              # list, form, detail
│   ├── investigations/     # list, form, detail
│   ├── prototypes/         # list, form, detail
│   └── scout/              # list, detail, search_results
├── static/
│   ├── styles.css          # Design tokens, components, responsive layout
│   └── audio/              # Generated MP3 files (git-ignored)
├── instance/
│   └── rd_manager.db       # SQLite database (auto-created)
└── tests/
    ├── conftest.py              # Fixtures (app, client, auth_client)
    ├── test_auth.py             # Auth flow tests
    ├── test_models.py           # Model + relationship tests
    ├── test_routes.py           # Route + CRUD tests
    └── test_audio_overview.py   # Audio service, data assembly, route tests
```

---

## Testing

```bash
source venv/bin/activate
python -m pytest tests/ -v
```

67 tests covering:

- **Authentication**: registration, login, logout, route protection
- **Models**: creation, relationships, JSON fields, password hashing
- **Routes**: CRUD operations, linking, comments, filtering
- **Audio overview**: service pipeline (mocked NotebookLM client), data assembly from all problem entities, route endpoints

Tests use an in-memory SQLite database and an auto-authenticated test client.

---

## Team Processes

The app supports these recurring rituals:

1. **Triage** (weekly) — Review new problems, score impact/urgency, prioritise
2. **Radar Review** (fortnightly) — Scan for new technologies, reassess existing items
3. **Sprint Planning** (weekly) — Allocate capacity between research and prototyping
4. **Portfolio Review** (monthly) — Assess prototype health, decide what to accelerate/pause/retire

---

## Licence

Internal tool — not for distribution.

# CLAUDE.md

## Project Overview

R&D Manager — a Flask web app for tracking R&D problems from discovery through investigation to prototype delivery. Includes AI-powered analysis (Claude) and audio summary generation (Google NotebookLM).

## Quick Start

```bash
source venv/bin/activate
flask run                    # http://localhost:5000
python -m pytest tests/ -v   # run all tests
```

## Key Commands

```bash
# Run specific test file
python -m pytest tests/test_audio_overview.py -v

# Run the app
python app.py

# NotebookLM auth (one-time)
notebooklm login
```

## Architecture

- **Framework**: Flask 3.1, Python 3.12, SQLite (Flask-SQLAlchemy)
- **Auth**: Flask-Login (session-based, `@login_required` on all routes)
- **Frontend**: Jinja2 templates + vanilla JS (no build step, no framework)
- **AI**: Anthropic SDK (Claude) for refiner/scout/solver; notebooklm-py for audio
- **Testing**: pytest with in-memory SQLite (`config.TestConfig`)

## Project Structure

```
app.py              # App factory, blueprint registration
models.py           # All SQLAlchemy models (Problem, Investigation, Prototype, RadarItem, etc.)
config.py           # Config classes (prod/test)
routes/             # Flask blueprints (one per domain)
  problems.py       # Problem CRUD + linking
  solver.py         # AI solver endpoints
  refiner.py        # AI refiner + mapper endpoints
  scout.py          # AI scout endpoints
  audio.py          # Audio summary generation (NotebookLM)
  ...
services/           # Business logic for AI and export
  ai_refiner.py     # Problem refinement + space mapping
  ai_solver.py      # Approach generation + task breakdown
  ai_scout.py       # Web-search scouting
  export_service.py # Markdown + PPTX export
audio_overview/     # NotebookLM audio pipeline module
  service.py        # AudioOverviewService (async pipeline)
  progress.py       # ProgressReporter (callback-based)
templates/          # Jinja2 templates (one dir per entity)
static/
  styles.css        # CSS design tokens + components
  audio/            # Generated MP3s (git-ignored)
tests/              # pytest tests
  conftest.py       # Shared fixtures (app, client, auth_client)
```

## Patterns to Follow

### Adding AI Features
1. Create a service in `services/` that calls the Anthropic API
2. Add a route in `routes/` that returns JSON
3. Add inline JS in the template that calls the route via `fetch()` and updates the DOM
4. Pattern: disable button → show spinner → fetch → render results → hide spinner

### Adding Routes
- Create a Blueprint, register it in `app.py`
- Use `@login_required` on all routes
- JSON endpoints return `jsonify(...)`, form endpoints redirect

### Audio Summary (NotebookLM)
- `routes/audio.py` — assembles ALL problem data into Markdown via `assemble_problem_text()`
- Runs in a background thread (daemon) with its own asyncio event loop
- Job state stored in module-level `_audio_jobs` dict (in-memory, single-process only)
- Frontend polls `/problems/<id>/audio/status/<job_id>` every 5 seconds
- Instructions are customisable from the UI textarea
- Timeout set to 600s for `wait_for_completion`

### Database
- All models in `models.py`, no migrations (uses `db.create_all()`)
- Many-to-many via association tables (5 join tables)
- Comments are polymorphic (`entity_type` + `entity_id`)

### Testing
- Fixtures in `tests/conftest.py`: `app`, `client`, `auth_client`
- Tests use `config.TestConfig` (in-memory SQLite)
- Audio tests mock the NotebookLM client (`AsyncMock`)
- Run: `python -m pytest tests/ -v`

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes | For Claude AI features |
| `ANTHROPIC_MODEL` | No | Default: `claude-sonnet-4-20250514` |
| `SECRET_KEY` | No | Flask session secret (auto-generated if missing) |

## External Dependencies

- **Anthropic API**: powers refiner, scout, solver
- **Google NotebookLM** (via `notebooklm-py`): powers audio summary generation. Requires one-time `notebooklm login` for Google OAuth. Uses undocumented APIs — pin to `==0.3.3`.

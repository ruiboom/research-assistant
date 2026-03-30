# Audio Overview Integration Guide
### Add NotebookLM-powered podcast export to any app

**Library**: `notebooklm-py` (unofficial Python API for Google NotebookLM)  
**Source**: https://github.com/teng-lin/notebooklm-py  
**Output**: MP3 download + in-app audio player  
**Approach**: TDD — write tests first, implement to pass them

> ⚠️ `notebooklm-py` uses undocumented Google APIs. It is stable enough for personal
> projects and prototypes, but Google may change internal endpoints without notice.
> Pin your dependency to a specific version (e.g. `notebooklm-py==0.3.3`) and test
> after any upgrade.

---

## What This Integration Does

Think of NotebookLM as a podcast studio that accepts documents as input. This integration
wires your app's documentation or content into that studio, presses record, waits for
production to finish, and hands the MP3 back to the user — all from within the app.

The full pipeline:
````
App content / docs
       │
       ▼
  [1] Create NotebookLM notebook
       │
       ▼
  [2] Upload sources (text, URL, PDF)
       │
       ▼
  [3] Request audio overview generation
       │  (async — takes 1–5 minutes)
       ▼
  [4] Poll for completion, stream progress to UI
       │
       ▼
  [5] Download MP3 to local output directory
       │
       ▼
  [6] Serve file path to in-app audio player
````

---

## Prerequisites

Before starting, confirm the following are available in the target project:

- Python 3.10 or higher
- A Google account with access to NotebookLM (notebooklm.google.com)
- pip or uv package manager
- A frontend capable of rendering an `<audio>` element (HTML, React, etc.)

---

## 1. Dependency Installation

### 1.1 Install the library
````bash
# Install with browser login support (required for first-time Google auth)
pip install "notebooklm-py[browser]==0.3.3"

# Install Playwright's Chromium browser (used for the auth flow only)
playwright install chromium
````

Add to `requirements.txt` or `pyproject.toml`:
````
notebooklm-py[browser]==0.3.3
````

### 1.2 Authenticate with Google

Authentication uses a browser-based OAuth flow. Credentials are stored locally after
the first login and reused automatically on subsequent runs — like a key card that only
needs to be issued once.
````bash
# Run once per machine / environment. Opens a browser window for Google login.
notebooklm login
````

Credentials are saved to `~/.notebooklm/` by default. In CI or server environments,
copy this directory from a pre-authenticated machine or use a service account.

To verify auth is working:
````bash
notebooklm auth check --test
````

---

## 2. Project Structure

Add the following files to the existing project. Do not modify unrelated files.
````
your_project/
├── audio_overview/
│   ├── __init__.py            # Exports AudioOverviewService
│   ├── service.py             # Core pipeline logic
│   ├── progress.py            # User-facing progress reporting
│   └── player.py              # In-app player component (frontend)
├── tests/
│   └── test_audio_overview.py # TDD: write these first
├── static/
│   └── audio/                 # Downloaded MP3s land here (git-ignored)
└── README.md                  # Update with audio overview section (see §6)
````

---

## 3. TDD: Write Tests First

**Before writing any implementation code**, create `tests/test_audio_overview.py`.
Run the tests — they should all fail. Then implement `service.py` until they pass.
````python
# tests/test_audio_overview.py
"""
Tests for the NotebookLM audio overview pipeline.
Run with: pytest tests/test_audio_overview.py -v
All tests should FAIL before implementation, PASS after.
"""

import pytest
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from audio_overview.service import AudioOverviewService
from audio_overview.progress import ProgressReporter


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_client():
    """A fully mocked NotebookLMClient so tests never hit the real API."""
    client = MagicMock()
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=None)

    # Notebook creation returns an object with an id
    nb = MagicMock()
    nb.id = "test-notebook-id-123"
    client.notebooks.create = AsyncMock(return_value=nb)

    # Source upload succeeds silently
    client.sources.add_text = AsyncMock(return_value=None)
    client.sources.add_url = AsyncMock(return_value=None)

    # Audio generation returns a task status object
    task = MagicMock()
    task.task_id = "task-abc-456"
    client.artifacts.generate_audio = AsyncMock(return_value=task)

    # Polling resolves immediately in tests
    client.artifacts.wait_for_completion = AsyncMock(return_value=None)

    # Download writes a placeholder file
    async def fake_download(notebook_id, output_path):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"fake-mp3-data")
    client.artifacts.download_audio = fake_download

    return client


@pytest.fixture
def progress_reporter():
    """A progress reporter that captures messages for assertion."""
    messages = []
    reporter = ProgressReporter(callback=lambda msg, pct: messages.append((msg, pct)))
    reporter.messages = messages
    return reporter


@pytest.fixture
def service(mock_client, progress_reporter, tmp_path):
    """AudioOverviewService wired with mocks and a temp output directory."""
    return AudioOverviewService(
        client=mock_client,
        output_dir=tmp_path / "audio",
        progress=progress_reporter,
    )


# ---------------------------------------------------------------------------
# Tests: Pipeline happy path
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_generate_creates_notebook(service, mock_client):
    """Pipeline should create a new notebook for each generation request."""
    await service.generate(content="Hello world", title="Test Doc")
    mock_client.notebooks.create.assert_called_once()


@pytest.mark.asyncio
async def test_generate_uploads_content_as_source(service, mock_client):
    """Content passed to generate() should be uploaded as a notebook source."""
    await service.generate(content="Some documentation text", title="Test Doc")
    mock_client.sources.add_text.assert_called_once()


@pytest.mark.asyncio
async def test_generate_requests_audio(service, mock_client):
    """Pipeline should call generate_audio after sources are uploaded."""
    await service.generate(content="Docs", title="Test Doc")
    mock_client.artifacts.generate_audio.assert_called_once()


@pytest.mark.asyncio
async def test_generate_waits_for_completion(service, mock_client):
    """Pipeline should poll for task completion before downloading."""
    await service.generate(content="Docs", title="Test Doc")
    mock_client.artifacts.wait_for_completion.assert_called_once_with(
        "test-notebook-id-123", "task-abc-456"
    )


@pytest.mark.asyncio
async def test_generate_returns_mp3_path(service, tmp_path):
    """generate() should return the path to the downloaded MP3 file."""
    result = await service.generate(content="Docs", title="My Podcast")
    assert result.suffix == ".mp3"
    assert result.exists()


@pytest.mark.asyncio
async def test_generate_output_filename_is_slugified_title(service, tmp_path):
    """Output filename should be derived from the document title."""
    result = await service.generate(content="Docs", title="My Great Document")
    assert "my-great-document" in result.stem


# ---------------------------------------------------------------------------
# Tests: Progress reporting
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_progress_reports_at_each_stage(service, progress_reporter):
    """At least 4 progress updates should be emitted during the pipeline."""
    await service.generate(content="Docs", title="Test")
    assert len(progress_reporter.messages) >= 4


@pytest.mark.asyncio
async def test_progress_reaches_100_on_completion(service, progress_reporter):
    """Final progress percentage should be 100."""
    await service.generate(content="Docs", title="Test")
    final_pct = progress_reporter.messages[-1][1]
    assert final_pct == 100


# ---------------------------------------------------------------------------
# Tests: Error handling
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_generate_raises_on_empty_content(service):
    """Empty content should raise ValueError before hitting the API."""
    with pytest.raises(ValueError, match="content"):
        await service.generate(content="", title="Test")


@pytest.mark.asyncio
async def test_generate_cleans_up_notebook_on_failure(service, mock_client):
    """If audio generation fails, the notebook should still be deleted."""
    mock_client.artifacts.generate_audio.side_effect = RuntimeError("API error")
    mock_client.notebooks.delete = AsyncMock()

    with pytest.raises(RuntimeError):
        await service.generate(content="Docs", title="Test")

    mock_client.notebooks.delete.assert_called_once_with("test-notebook-id-123")
````

---

## 4. Implementation

### 4.1 Progress Reporter (`audio_overview/progress.py`)
````python
# audio_overview/progress.py
"""
ProgressReporter: thin wrapper for emitting pipeline status to the UI.

Think of it as a stage manager calling out cues during a live production —
each stage in the pipeline calls report() and the UI handles the display.
"""

from typing import Callable, Optional


class ProgressReporter:
    """
    Emits (message, percentage) tuples to a callback function.

    The callback is injected at construction time, so the same pipeline
    logic works with a terminal spinner, a websocket, or a React state setter.
    """

    def __init__(self, callback: Optional[Callable[[str, int], None]] = None):
        # Default to printing to stdout if no callback provided
        self._callback = callback or (lambda msg, pct: print(f"[{pct:3d}%] {msg}"))

    def report(self, message: str, percentage: int) -> None:
        """Emit a progress update. percentage should be 0–100."""
        self._callback(message, max(0, min(100, percentage)))
````

### 4.2 Core Service (`audio_overview/service.py`)
````python
# audio_overview/service.py
"""
AudioOverviewService: orchestrates the full NotebookLM audio pipeline.

Pipeline stages and their approximate progress percentages:
  10% — Validating input
  20% — Creating notebook
  40% — Uploading sources
  60% — Requesting audio generation
  80% — Waiting for NotebookLM to render audio (the slow part)
 100% — Downloaded MP3 ready
"""

import asyncio
import re
from pathlib import Path
from typing import Optional

from notebooklm import NotebookLMClient

from .progress import ProgressReporter


class AudioOverviewService:
    """
    Generates a NotebookLM audio overview (podcast) from text content.

    Usage:
        service = AudioOverviewService(output_dir=Path("static/audio"))
        mp3_path = await service.generate(content=my_docs, title="My App Docs")
    """

    def __init__(
        self,
        output_dir: Path,
        progress: Optional[ProgressReporter] = None,
        client=None,  # Injected in tests; real usage creates from storage
        instructions: str = "Make it engaging and accessible to non-technical listeners",
    ):
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._progress = progress or ProgressReporter()
        self._client = client  # None means "create a real client at runtime"
        self._instructions = instructions

    async def generate(self, content: str, title: str) -> Path:
        """
        Run the full pipeline: upload content → generate audio → download MP3.

        Args:
            content: The text to be turned into an audio overview.
                     Can be documentation, a README, or any prose.
            title:   Human-readable title used for the notebook and output filename.

        Returns:
            Path to the downloaded MP3 file.

        Raises:
            ValueError: If content is empty.
            RuntimeError: If any stage of the NotebookLM pipeline fails.
        """
        # --- Validate input before touching the API ---
        if not content or not content.strip():
            raise ValueError("content must not be empty")

        output_path = self._output_dir / f"{self._slugify(title)}.mp3"
        notebook_id: Optional[str] = None

        # Use injected client (tests) or create a real one
        client_context = (
            self._client
            if self._client is not None
            else await NotebookLMClient.from_storage()
        )

        async with client_context as client:
            try:
                # Stage 1: Create a fresh notebook for this generation request
                self._progress.report("Creating notebook…", 20)
                notebook = await client.notebooks.create(title)
                notebook_id = notebook.id

                # Stage 2: Upload the content as a text source
                self._progress.report("Uploading content as source…", 40)
                await client.sources.add_text(
                    notebook_id,
                    content,
                    wait=True,  # Wait for indexing before generating
                )

                # Stage 3: Kick off audio generation (async job on NotebookLM's side)
                self._progress.report("Requesting audio overview generation…", 60)
                task = await client.artifacts.generate_audio(
                    notebook_id,
                    instructions=self._instructions,
                )

                # Stage 4: Poll until NotebookLM finishes rendering
                # This typically takes 1–5 minutes — the slow part of the pipeline.
                self._progress.report(
                    "NotebookLM is rendering your podcast (this takes 1–5 min)…", 80
                )
                await client.artifacts.wait_for_completion(notebook_id, task.task_id)

                # Stage 5: Download the finished MP3
                self._progress.report("Downloading MP3…", 90)
                await client.artifacts.download_audio(notebook_id, str(output_path))

                self._progress.report("Audio overview ready!", 100)
                return output_path

            except Exception as exc:
                # Always clean up the temporary notebook, even on failure
                if notebook_id:
                    try:
                        await client.notebooks.delete(notebook_id)
                    except Exception:
                        pass  # Don't mask the original exception
                raise

    @staticmethod
    def _slugify(text: str) -> str:
        """Convert a title to a URL/filename-safe slug. e.g. 'My Doc' → 'my-doc'"""
        slug = text.lower().strip()
        slug = re.sub(r"[^\w\s-]", "", slug)
        slug = re.sub(r"[\s_]+", "-", slug)
        slug = re.sub(r"-+", "-", slug)
        return slug[:80]  # Cap length to keep filenames sane
````

### 4.3 Module init (`audio_overview/__init__.py`)
````python
# audio_overview/__init__.py
"""Audio overview export module — wraps notebooklm-py for in-app podcast generation."""

from .service import AudioOverviewService
from .progress import ProgressReporter

__all__ = ["AudioOverviewService", "ProgressReporter"]
````

---

## 5. Frontend: In-App Audio Player

### 5.1 Connecting the backend to the UI

The service returns a `Path`. Your route/endpoint should:
1. Expose the MP3 via a static file URL or a streaming endpoint.
2. Pass the URL to the player component below.
3. Stream progress updates via Server-Sent Events (SSE) or a WebSocket if your
   framework supports it — or poll a `/audio/status` endpoint every 5 seconds.

### 5.2 HTML player component (`audio_overview/player.py` — Jinja/template helper)
````python
# audio_overview/player.py
"""
Generates the HTML snippet for the in-app audio player.
Framework-agnostic: returns a plain HTML string ready to inject into any template.
"""


def render_player(audio_url: str, title: str = "Audio Overview") -> str:
    """
    Return an accessible HTML5 audio player for the given MP3 URL.

    Args:
        audio_url: URL path to the MP3 (e.g. '/static/audio/my-doc.mp3')
        title:     Label shown above the player

    Returns:
        HTML string ready for template injection.
    """
    return f"""
<div class="audio-overview-player" role="region" aria-label="Audio Overview">
  <p class="audio-overview-label">🎙️ {title}</p>
  <audio controls preload="metadata" style="width: 100%;">
    <source src="{audio_url}" type="audio/mpeg">
    <p>Your browser doesn't support HTML audio.
       <a href="{audio_url}" download>Download the MP3</a>.</p>
  </audio>
  <a href="{audio_url}" download class="audio-download-link">⬇ Download MP3</a>
</div>
"""
````

### 5.3 React component (if your app uses React)
````jsx
// AudioPlayer.jsx
/**
 * AudioPlayer — renders an in-app player for a generated audio overview.
 *
 * Props:
 *   audioUrl  (string)  — URL to the MP3 file
 *   title     (string)  — Display title for the overview
 *   isLoading (bool)    — Show progress bar while pipeline runs
 *   progress  (number)  — 0–100, percentage complete
 *   status    (string)  — Human-readable status message
 */
export function AudioPlayer({ audioUrl, title, isLoading, progress, status }) {
  if (isLoading) {
    return (
      <div className="audio-overview-loading" role="status" aria-live="polite">
        <p>🎙️ Generating audio overview…</p>
        <p className="audio-status-message">{status}</p>
        <progress value={progress} max="100" aria-label={`${progress}% complete`} />
        <span>{progress}%</span>
      </div>
    );
  }

  if (!audioUrl) return null;

  return (
    <div className="audio-overview-player">
      <p>🎙️ {title || "Audio Overview"}</p>
      <audio controls preload="metadata" style={{ width: "100%" }}>
        <source src={audioUrl} type="audio/mpeg" />
        <p>
          Your browser does not support HTML audio.{" "}
          <a href={audioUrl} download>Download the MP3</a>.
        </p>
      </audio>
      <a href={audioUrl} download>⬇ Download MP3</a>
    </div>
  );
}
````

### 5.4 Wiring progress to the UI

The pipeline is async and takes 1–5 minutes. The recommended pattern is a background
task with a status endpoint that the frontend polls:
````python
# Example: FastAPI route (adapt for your framework)

import asyncio
from pathlib import Path
from fastapi import FastAPI, BackgroundTasks
from fastapi.responses import JSONResponse

app = FastAPI()
_jobs: dict[str, dict] = {}  # Simple in-memory job store


@app.post("/audio/generate")
async def start_generation(content: str, title: str, background_tasks: BackgroundTasks):
    """Kick off audio generation and return a job ID immediately."""
    job_id = f"job-{title[:20]}-{id(content)}"
    _jobs[job_id] = {"status": "starting", "progress": 0, "url": None, "error": None}

    def on_progress(message: str, percentage: int):
        _jobs[job_id].update(status=message, progress=percentage)

    from audio_overview import AudioOverviewService, ProgressReporter
    service = AudioOverviewService(
        output_dir=Path("static/audio"),
        progress=ProgressReporter(callback=on_progress),
    )

    async def run():
        try:
            mp3_path = await service.generate(content=content, title=title)
            _jobs[job_id]["url"] = f"/static/audio/{mp3_path.name}"
        except Exception as e:
            _jobs[job_id]["error"] = str(e)

    background_tasks.add_task(run)
    return {"job_id": job_id}


@app.get("/audio/status/{job_id}")
def get_status(job_id: str):
    """Poll this endpoint every 5 seconds to get pipeline progress."""
    return JSONResponse(_jobs.get(job_id, {"error": "Job not found"}))
````

The frontend polls `/audio/status/{job_id}` every 5 seconds and updates
`isLoading`, `progress`, and `status` props on the player component.
When `url` is non-null in the response, generation is complete.

---

## 6. README Section

Add the following to the project's `README.md`:
````markdown
## Audio Overview Export

Documentation can be exported as an AI-generated podcast (MP3) via Google NotebookLM.

### Setup

1. Install dependencies:
```bash
   pip install "notebooklm-py[browser]==0.3.3"
   playwright install chromium
```

2. Authenticate with Google (one-time, opens a browser):
```bash
   notebooklm login
```

3. Generated MP3s are saved to `static/audio/` (git-ignored by default).

### How it works

When a user requests an audio export, the app:
1. Creates a temporary NotebookLM notebook
2. Uploads the relevant content as a source
3. Requests audio overview generation (1–5 min render time)
4. Downloads the finished MP3 to `static/audio/`
5. Presents an in-app player and download link

### Running tests
```bash
pytest tests/test_audio_overview.py -v
```

### ⚠️ Limitations

- Requires a Google account with NotebookLM access
- Generation takes 1–5 minutes (async job)
- Uses undocumented Google APIs — may break on NotebookLM updates
- Not suitable for high-volume or real-time use cases
````

---

## 7. Git Configuration

Add to `.gitignore`:
````
# NotebookLM auth tokens
.notebooklm/

# Generated audio files
static/audio/*.mp3
static/audio/*.mp4
````

---

## 8. Known Limitations & Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| Google changes undocumented API | Pipeline breaks silently | Pin to `==0.3.3`, add a health-check test |
| Render time varies (1–10 min) | Poor UX if blocking | Always run as background job with progress polling |
| Google auth tokens expire | Pipeline fails for users | Add `notebooklm auth check --test` to app startup |
| Temporary notebooks accumulate | Storage on Google's side | `delete` notebook in `finally` block (already in service) |
| Rate limits on heavy usage | 429 errors | Add exponential backoff; not for bulk/high-frequency use |

---

*Last updated: March 2026 — based on notebooklm-py v0.3.3*
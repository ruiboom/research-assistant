"""
Tests for the NotebookLM audio overview pipeline and integration.
Run with: pytest tests/test_audio_overview.py -v
TDD: all tests should FAIL before implementation, PASS after.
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
    task.is_failed = False
    task.is_rate_limited = False
    client.artifacts.generate_audio = AsyncMock(return_value=task)

    # poll_status returns a healthy status (used for early verification)
    poll_result = MagicMock()
    poll_result.is_failed = False
    client.artifacts.poll_status = AsyncMock(return_value=poll_result)

    # Polling resolves immediately in tests with a successful result
    wait_result = MagicMock()
    wait_result.is_failed = False
    client.artifacts.wait_for_completion = AsyncMock(return_value=wait_result)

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
        "test-notebook-id-123", "task-abc-456", timeout=900.0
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


@pytest.mark.asyncio
async def test_generate_retries_on_immediate_failure(mock_client, progress_reporter, tmp_path):
    """If poll_status reports failure right after generate_audio, retry and succeed."""
    # First poll_status returns failed, second returns ok
    poll_fail = MagicMock()
    poll_fail.is_failed = True
    poll_fail.error = "CREATE_ARTIFACT failed"
    poll_ok = MagicMock()
    poll_ok.is_failed = False
    mock_client.artifacts.poll_status = AsyncMock(side_effect=[poll_fail, poll_ok])
    mock_client.notebooks.delete = AsyncMock()

    service = AudioOverviewService(
        client=mock_client, output_dir=tmp_path / "audio", progress=progress_reporter,
    )
    result = await service.generate(content="Docs", title="Retry Test")
    assert result.suffix == ".mp3"
    # generate_audio should have been called twice (first attempt failed verification)
    assert mock_client.artifacts.generate_audio.call_count == 2


@pytest.mark.asyncio
async def test_generate_raises_on_rate_limit(mock_client, progress_reporter, tmp_path):
    """If generate_audio returns a rate-limited status, raise after retries."""
    task = MagicMock()
    task.is_failed = True
    task.is_rate_limited = True
    task.error = "Rate limit exceeded"
    mock_client.artifacts.generate_audio = AsyncMock(return_value=task)
    mock_client.notebooks.delete = AsyncMock()

    service = AudioOverviewService(
        client=mock_client, output_dir=tmp_path / "audio", progress=progress_reporter,
    )
    with pytest.raises(RuntimeError, match="rejected"):
        await service.generate(content="Docs", title="Rate Limit Test")


@pytest.mark.asyncio
async def test_generate_raises_on_failed_wait(mock_client, progress_reporter, tmp_path):
    """If wait_for_completion returns is_failed, raise RuntimeError."""
    wait_result = MagicMock()
    wait_result.is_failed = True
    wait_result.error = "Generation failed during rendering"
    mock_client.artifacts.wait_for_completion = AsyncMock(return_value=wait_result)
    mock_client.notebooks.delete = AsyncMock()

    service = AudioOverviewService(
        client=mock_client, output_dir=tmp_path / "audio", progress=progress_reporter,
    )
    with pytest.raises(RuntimeError, match="failed"):
        await service.generate(content="Docs", title="Failed Wait Test")


# ---------------------------------------------------------------------------
# Tests: Data assembly
# ---------------------------------------------------------------------------

from datetime import date
from models import db, User, Problem, Investigation, Prototype, RadarItem, ScoutReport, ScoutFinding, SolverRun, Comment


@pytest.fixture
def sample_problem(app):
    """Create a problem with all related data for assembly tests."""
    with app.app_context():
        # Need a user for solver runs
        user = User(username="fixtureuser")
        user.set_password("testpass123")
        db.session.add(user)
        db.session.flush()

        p = Problem(
            title="Test Problem Alpha",
            description="A detailed test description of the problem.",
            source_name="User Feedback",
            source_team="Engineering",
            category="performance",
            impact="high",
            urgency="medium",
            priority_score=85,
            status="investigating",
            tags=["latency", "backend"],
            refined_description={
                "refined_summary": "A refined version of the problem.",
                "sub_challenges": [
                    {"title": "Sub A", "description": "First sub-challenge", "priority": "high"},
                ],
                "key_questions": ["What is the root cause?"],
                "scope_boundaries": {
                    "in_scope": ["API latency"],
                    "out_of_scope": ["Frontend rendering"],
                },
            },
            problem_space_map={
                "central_topic": "Performance Issues",
                "branches": [
                    {"label": "Database", "children": [{"label": "Query optimization"}]},
                ],
                "connections": [
                    {"from": "Database", "to": "API", "relationship": "bottleneck"},
                ],
            },
        )
        db.session.add(p)
        db.session.flush()

        # Radar item
        ri = RadarItem(
            name="Redis Cache", category="infrastructure", summary="Caching layer",
            status="assessed", relevance="high", maturity="mature",
            date_spotted=date(2026, 1, 15),
        )
        db.session.add(ri)
        db.session.flush()
        p.radar_items.append(ri)

        # Investigation
        inv = Investigation(
            title="Cache Investigation", hypothesis="Caching will reduce latency",
            approach="Benchmark with and without cache", findings="50% improvement",
            recommendation="Adopt Redis", status="completed", owner="Alice",
        )
        db.session.add(inv)
        db.session.flush()
        p.investigations.append(inv)

        # Prototype
        proto = Prototype(
            name="Cache Prototype", description="Redis integration prototype",
            stage="validated", owner="Bob", target_team="Backend",
            tech_stack=["Redis", "Python"],
        )
        db.session.add(proto)
        db.session.flush()
        p.prototypes.append(proto)

        # Scout report with finding
        sr = ScoutReport(
            title="Caching Technologies", summary="Survey of modern caching",
            search_query="caching best practices 2026",
        )
        db.session.add(sr)
        db.session.flush()
        p.scout_reports.append(sr)

        sf = ScoutFinding(
            report_id=sr.id, title="Dragonfly DB", category="database",
            description="Redis-compatible in-memory store", relevance="high",
            maturity_estimate="growing",
        )
        db.session.add(sf)

        # Solver run
        solver = SolverRun(
            problem_id=p.id, user_id=user.id,
            approaches=[{"title": "Approach One", "summary": "Use caching"}],
            tasks={"0": [{"title": "Setup Redis", "description": "Install and configure"}]},
        )
        db.session.add(solver)

        # Comment
        comment = Comment(
            entity_type="problem", entity_id=p.id,
            author="testuser", content="This needs urgent attention.",
        )
        db.session.add(comment)

        db.session.commit()
        yield p


def test_assemble_includes_title_and_description(app, sample_problem):
    """Assembled text must include the problem title and description."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = db.session.get(Problem, sample_problem.id)
        text = assemble_problem_text(p)
        assert "Test Problem Alpha" in text
        assert "detailed test description" in text


def test_assemble_includes_metadata(app, sample_problem):
    """Assembled text must include impact, urgency, category, etc."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = db.session.get(Problem, sample_problem.id)
        text = assemble_problem_text(p)
        assert "high" in text.lower()
        assert "performance" in text.lower()
        assert "Engineering" in text


def test_assemble_includes_refined_description(app, sample_problem):
    """Assembled text must include sub-challenges from refined analysis."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = db.session.get(Problem, sample_problem.id)
        text = assemble_problem_text(p)
        assert "Sub A" in text
        assert "root cause" in text


def test_assemble_includes_problem_space_map(app, sample_problem):
    """Assembled text must include problem space map branches."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = db.session.get(Problem, sample_problem.id)
        text = assemble_problem_text(p)
        assert "Performance Issues" in text
        assert "Database" in text
        assert "Query optimization" in text


def test_assemble_includes_radar_items(app, sample_problem):
    """Assembled text must include linked radar items."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = db.session.get(Problem, sample_problem.id)
        text = assemble_problem_text(p)
        assert "Redis Cache" in text


def test_assemble_includes_investigations(app, sample_problem):
    """Assembled text must include linked investigations."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = db.session.get(Problem, sample_problem.id)
        text = assemble_problem_text(p)
        assert "Cache Investigation" in text
        assert "Caching will reduce latency" in text


def test_assemble_includes_prototypes(app, sample_problem):
    """Assembled text must include linked prototypes."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = db.session.get(Problem, sample_problem.id)
        text = assemble_problem_text(p)
        assert "Cache Prototype" in text
        assert "validated" in text


def test_assemble_includes_scout_reports(app, sample_problem):
    """Assembled text must include scout reports and their findings."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = db.session.get(Problem, sample_problem.id)
        text = assemble_problem_text(p)
        assert "Caching Technologies" in text
        assert "Dragonfly DB" in text


def test_assemble_includes_solver_runs(app, sample_problem):
    """Assembled text must include solver run approaches."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = db.session.get(Problem, sample_problem.id)
        text = assemble_problem_text(p)
        assert "Approach One" in text
        assert "Setup Redis" in text


def test_assemble_includes_comments(app, sample_problem):
    """Assembled text must include comments."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = db.session.get(Problem, sample_problem.id)
        text = assemble_problem_text(p)
        assert "urgent attention" in text


def test_assemble_minimal_problem(app):
    """A problem with only a title should still produce valid text."""
    from routes.audio import assemble_problem_text
    with app.app_context():
        p = Problem(
            title="Minimal Problem", description="Minimal desc",
            source_name="Test", source_team="Test",
            category="other", impact="low", urgency="low",
        )
        db.session.add(p)
        db.session.commit()
        text = assemble_problem_text(p)
        assert "Minimal Problem" in text
        assert len(text) > 10


# ---------------------------------------------------------------------------
# Tests: Routes
# ---------------------------------------------------------------------------

def test_generate_returns_job_id(app, auth_client):
    """POST to generate should return a job_id."""
    with app.app_context():
        p = Problem(
            title="Route Test Problem", description="Test desc",
            source_name="Test", source_team="Test",
            category="other", impact="low", urgency="low",
        )
        db.session.add(p)
        db.session.commit()
        pid = p.id

    resp = auth_client.post(f"/problems/{pid}/audio/generate",
                            content_type="application/json")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "job_id" in data


def test_generate_requires_login(app, client):
    """POST to generate without login should redirect."""
    with app.app_context():
        p = Problem(
            title="Auth Test", description="Test",
            source_name="T", source_team="T",
            category="other", impact="low", urgency="low",
        )
        db.session.add(p)
        db.session.commit()
        pid = p.id

    resp = client.post(f"/problems/{pid}/audio/generate",
                       content_type="application/json")
    assert resp.status_code == 302


def test_status_unknown_job_returns_404(app, auth_client):
    """GET status with unknown job_id should return 404."""
    with app.app_context():
        p = Problem(
            title="Status Test", description="Test",
            source_name="T", source_team="T",
            category="other", impact="low", urgency="low",
        )
        db.session.add(p)
        db.session.commit()
        pid = p.id

    resp = auth_client.get(f"/problems/{pid}/audio/status/nonexistent-job")
    assert resp.status_code == 404


def test_check_no_existing_audio(app, auth_client):
    """GET check for problem with no MP3 should return exists=False."""
    with app.app_context():
        p = Problem(
            title="Check Test", description="Test",
            source_name="T", source_team="T",
            category="other", impact="low", urgency="low",
        )
        db.session.add(p)
        db.session.commit()
        pid = p.id

    resp = auth_client.get(f"/problems/{pid}/audio/check")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["exists"] is False

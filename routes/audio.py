"""
Audio overview routes.

Provides endpoints for generating NotebookLM audio summaries of problems,
polling generation status, and checking for existing audio files.
"""

import asyncio
import re
import threading
import time
from pathlib import Path

from flask import Blueprint, jsonify, request, current_app
from flask_login import login_required
from models import db, Problem, SolverRun, Comment

from audio_overview.service import AudioOverviewService
from audio_overview.progress import ProgressReporter

audio_bp = Blueprint("audio", __name__)

# In-memory job store. Safe for single-process Flask (GIL protects dict writes).
_audio_jobs: dict[str, dict] = {}


# ---------------------------------------------------------------------------
# Data assembly
# ---------------------------------------------------------------------------

def _md_branches(branches, indent=0):
    """Recursively format problem space map branches as indented list."""
    lines = []
    for branch in branches:
        lines.append("  " * indent + "- " + (branch.get("label") or ""))
        if branch.get("children"):
            lines.extend(_md_branches(branch["children"], indent + 1))
    return lines


def assemble_problem_text(problem):
    """
    Build a comprehensive Markdown document from all problem data.

    This text is sent to NotebookLM as the source for audio generation.
    Covers: metadata, description, refined analysis, problem space map,
    radar items, investigations, prototypes, scout reports, solver runs,
    and comments.
    """
    lines = []

    # --- Section 1: Overview ---
    lines.append(f"# {problem.title}")
    lines.append("")
    lines.append(
        f"**Status:** {problem.status} | "
        f"**Impact:** {problem.impact} | "
        f"**Urgency:** {problem.urgency} | "
        f"**Category:** {problem.category}"
    )
    if problem.priority_score is not None:
        lines.append(f"**Priority Score:** {problem.priority_score}")
    if problem.source_name:
        lines.append(f"**Source:** {problem.source_name}")
    if problem.source_team:
        lines.append(f"**Source Team:** {problem.source_team}")
    if problem.closure_reason:
        lines.append(f"**Closure Reason:** {problem.closure_reason}")
    if problem.tags:
        lines.append(f"**Tags:** {', '.join(problem.tags)}")
    lines.append("")

    # --- Section 2: Description ---
    lines.append("## Description")
    lines.append("")
    lines.append(problem.description or "(No description)")
    lines.append("")

    # --- Section 3: Refined Analysis ---
    rd = problem.refined_description
    if rd:
        lines.append("## Refined Analysis")
        lines.append("")
        if rd.get("refined_summary"):
            lines.append(rd["refined_summary"])
            lines.append("")

        if rd.get("sub_challenges"):
            lines.append("### Sub-Challenges")
            lines.append("")
            for sc in rd["sub_challenges"]:
                lines.append(
                    f"- **[{sc.get('priority', 'medium')}] {sc['title']}:** "
                    f"{sc['description']}"
                )
            lines.append("")

        if rd.get("key_questions"):
            lines.append("### Key Questions")
            lines.append("")
            for q in rd["key_questions"]:
                lines.append(f"- {q}")
            lines.append("")

        if rd.get("scope_boundaries"):
            sb = rd["scope_boundaries"]
            lines.append("### Scope")
            lines.append("")
            if sb.get("in_scope"):
                lines.append("**In scope:** " + "; ".join(sb["in_scope"]))
            if sb.get("out_of_scope"):
                lines.append("**Out of scope:** " + "; ".join(sb["out_of_scope"]))
            lines.append("")

    # --- Section 4: Problem Space Map ---
    psm = problem.problem_space_map
    if psm:
        lines.append("## Problem Space Map")
        lines.append("")
        if psm.get("central_topic"):
            lines.append(f"**Central Topic:** {psm['central_topic']}")
            lines.append("")
        if psm.get("branches"):
            lines.extend(_md_branches(psm["branches"]))
            lines.append("")
        if psm.get("connections"):
            lines.append("**Cross-connections:**")
            lines.append("")
            for conn in psm["connections"]:
                lines.append(
                    f"- {conn.get('from', '')} -> {conn.get('to', '')}: "
                    f"{conn.get('relationship', '')}"
                )
            lines.append("")

    # --- Section 5: Radar Items ---
    if problem.radar_items:
        lines.append("## Radar Items")
        lines.append("")
        for item in problem.radar_items:
            lines.append(f"### {item.name}")
            lines.append(
                f"Category: {item.category} | Status: {item.status} | "
                f"Relevance: {item.relevance}"
            )
            if item.maturity:
                lines.append(f"Maturity: {item.maturity}")
            if item.summary:
                lines.append(item.summary)
            if item.source_url:
                lines.append(f"Source: {item.source_url}")
            lines.append("")

    # --- Section 6: Scout Reports ---
    if problem.scout_reports:
        lines.append("## Scout Reports")
        lines.append("")
        for report in sorted(problem.scout_reports, key=lambda r: r.created_at, reverse=True):
            lines.append(f"### {report.title}")
            lines.append(f"*Query: {report.search_query}*")
            lines.append("")
            if report.summary:
                lines.append(report.summary)
                lines.append("")
            if report.findings:
                lines.append("**Findings:**")
                lines.append("")
                for finding in report.findings:
                    lines.append(f"- **{finding.title}** ({finding.category})")
                    lines.append(f"  {finding.description}")
                    if finding.source_url:
                        lines.append(f"  Source: {finding.source_url}")
                    lines.append(
                        f"  Relevance: {finding.relevance} | "
                        f"Maturity: {finding.maturity_estimate}"
                    )
                lines.append("")

    # --- Section 7: Linked Investigations ---
    if problem.investigations:
        lines.append("## Investigations")
        lines.append("")
        for inv in problem.investigations:
            lines.append(f"### {inv.title}")
            lines.append(f"Status: {inv.status} | Owner: {inv.owner}")
            if inv.effort_estimate:
                lines.append(f"Effort: {inv.effort_estimate}")
            lines.append("")
            lines.append(f"**Hypothesis:** {inv.hypothesis}")
            lines.append("")
            lines.append(f"**Approach:** {inv.approach}")
            lines.append("")
            if inv.findings:
                lines.append(f"**Findings:** {inv.findings}")
                lines.append("")
            if inv.recommendation:
                lines.append(f"**Recommendation:** {inv.recommendation}")
                lines.append("")

    # --- Section 8: Linked Prototypes ---
    if problem.prototypes:
        lines.append("## Prototypes")
        lines.append("")
        for proto in problem.prototypes:
            lines.append(f"### {proto.name}")
            lines.append(
                f"Stage: {proto.stage} | Owner: {proto.owner} | "
                f"Target Team: {proto.target_team}"
            )
            lines.append("")
            if proto.description:
                lines.append(proto.description)
                lines.append("")
            if proto.tech_stack:
                stack = proto.tech_stack if isinstance(proto.tech_stack, list) else [proto.tech_stack]
                lines.append(f"**Tech Stack:** {', '.join(str(t) for t in stack)}")
            if proto.acceptance_criteria:
                lines.append(f"**Acceptance Criteria:** {proto.acceptance_criteria}")
            if proto.handoff_status:
                lines.append(f"**Handoff Status:** {proto.handoff_status}")
            lines.append("")

    # --- Section 9: AI Solver Runs (most recent 3) ---
    solver_runs = (
        SolverRun.query
        .filter_by(problem_id=problem.id)
        .order_by(SolverRun.created_at.desc())
        .limit(3)
        .all()
    )
    if solver_runs:
        lines.append("## AI Solver Output")
        lines.append("")
        for run in solver_runs:
            if run.label:
                lines.append(f"### Solver Run: {run.label}")
            else:
                lines.append(f"### Solver Run ({run.created_at.strftime('%Y-%m-%d %H:%M')})")
            lines.append("")
            if run.additional_info:
                lines.append(f"*Guidance: {run.additional_info}*")
                lines.append("")

            for i, approach in enumerate(run.approaches or [], 1):
                lines.append(f"**Approach {i}: {approach.get('title', '')}**")
                lines.append("")
                if approach.get("summary"):
                    lines.append(approach["summary"])
                    lines.append("")
                if approach.get("rationale"):
                    lines.append(f"Rationale: {approach['rationale']}")
                if approach.get("estimated_effort"):
                    lines.append(f"Effort: {approach['estimated_effort']}")
                if approach.get("risk_level"):
                    lines.append(f"Risk: {approach['risk_level']}")
                lines.append("")

                # Tasks for this approach
                tasks = (run.tasks or {}).get(str(i - 1), [])
                if tasks:
                    for j, task in enumerate(tasks, 1):
                        lines.append(
                            f"  {j}. **{task.get('title', '')}** — "
                            f"{task.get('description', '')}"
                        )
                        if task.get("subtasks"):
                            for st in task["subtasks"]:
                                lines.append(
                                    f"     - {st.get('title', '')} — "
                                    f"{st.get('description', '')}"
                                )
                    lines.append("")

    # --- Section 10: Comments ---
    comments = (
        Comment.query
        .filter_by(entity_type="problem", entity_id=problem.id)
        .order_by(Comment.created_at.desc())
        .all()
    )
    if comments:
        lines.append("## Comments")
        lines.append("")
        for c in comments:
            date_str = c.created_at.strftime("%Y-%m-%d %H:%M") if c.created_at else ""
            lines.append(f"**{c.author}** ({date_str}):")
            lines.append(c.content or "")
            lines.append("")

    lines.append("---")
    lines.append("*Exported from R&D Manager*")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Background job runner
# ---------------------------------------------------------------------------

def _slugify(text: str) -> str:
    """Convert a title to a filename-safe slug."""
    slug = text.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug[:80]


DEFAULT_AUDIO_INSTRUCTIONS = (
    "Make it engaging and accessible to people with mid-level "
    "understanding of technical concepts"
)


def _run_audio_job(app, job_id, content, title, instructions):
    """Run in a background thread with its own event loop and app context."""
    with app.app_context():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(
                _generate_audio(job_id, content, title, instructions)
            )
        finally:
            loop.close()


async def _generate_audio(job_id, content, title, instructions):
    """Async function that runs the AudioOverviewService pipeline."""
    def on_progress(message: str, percentage: int):
        _audio_jobs[job_id].update(message=message, progress=percentage)

    service = AudioOverviewService(
        output_dir=Path("static/audio"),
        progress=ProgressReporter(callback=on_progress),
        instructions=instructions,
    )

    try:
        mp3_path = await service.generate(content=content, title=title)
        _audio_jobs[job_id]["url"] = f"/static/audio/{mp3_path.name}"
        _audio_jobs[job_id]["message"] = "Audio overview ready!"
        _audio_jobs[job_id]["progress"] = 100
        _audio_jobs[job_id]["status"] = "complete"
    except Exception as e:
        _audio_jobs[job_id]["error"] = str(e)
        _audio_jobs[job_id]["message"] = f"Failed: {e}"
        _audio_jobs[job_id]["status"] = "failed"


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@audio_bp.route("/<int:id>/audio/generate", methods=["POST"])
@login_required
def generate(id):
    """Start audio overview generation as a background job."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    data = request.get_json(silent=True) or {}
    instructions = (data.get("instructions") or "").strip() or DEFAULT_AUDIO_INSTRUCTIONS

    content = assemble_problem_text(problem)
    job_id = f"audio-{id}-{int(time.time())}"

    _audio_jobs[job_id] = {
        "status": "running",
        "progress": 0,
        "message": "Starting audio generation...",
        "url": None,
        "error": None,
    }

    thread = threading.Thread(
        target=_run_audio_job,
        args=(current_app._get_current_object(), job_id, content, problem.title, instructions),
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id})


@audio_bp.route("/<int:id>/audio/status/<job_id>")
@login_required
def status(id, job_id):
    """Poll this endpoint to get audio generation progress."""
    job = _audio_jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    return jsonify(job)


@audio_bp.route("/<int:id>/audio/check")
@login_required
def check(id):
    """Check if an MP3 already exists for this problem."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    slug = _slugify(problem.title)
    mp3_path = Path("static/audio") / f"{slug}.mp3"

    if mp3_path.exists():
        return jsonify({"exists": True, "url": f"/static/audio/{slug}.mp3"})
    return jsonify({"exists": False, "url": None})

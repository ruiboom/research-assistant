"""
AI Problem Solver routes.

Provides JSON endpoints for generating approaches, drilling into tasks,
and exporting prompts — called via fetch() from the problem detail page.

Results are persisted in the SolverRun model so they survive navigation
and previous generations are kept as browsable history.

Run management: edit labels, upvote, delete.
Scout report selection: user picks which reports to feed into the AI.
"""

from flask import Blueprint, jsonify, request, Response, current_app
from flask_login import login_required, current_user
from models import db, Problem, Investigation, Prototype, SolverRun, ScoutReport
from services.ai_solver import generate_approaches, generate_tasks, generate_subtasks, format_export
from services.ai_scout import format_scout_context_for_reports

solver_bp = Blueprint("solver", __name__)


# ---------------------------------------------------------------------------
# Scout report list (for the picker UI)
# ---------------------------------------------------------------------------

@solver_bp.route("/<int:id>/solve/scout-reports")
@login_required
def scout_reports(id):
    """Return completed scout reports linked to this problem for the checkbox picker."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify([])

    reports = [r for r in problem.scout_reports if r.status == "complete"]
    reports.sort(key=lambda r: r.created_at, reverse=True)

    return jsonify([
        {
            "id": r.id,
            "title": r.title,
            "created_at": r.created_at.strftime("%Y-%m-%d"),
            "findings_count": len(r.findings),
        }
        for r in reports
    ])


# ---------------------------------------------------------------------------
# Core solve endpoints
# ---------------------------------------------------------------------------

@solver_bp.route("/<int:id>/solve", methods=["POST"])
@login_required
def solve(id):
    """Generate 3-4 approaches for a problem using AI and persist them."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    data = request.get_json() or {}
    selected_report_ids = data.get("scout_report_ids", [])
    additional_info = data.get("additional_info", "").strip() or ""

    # Use problem-scoped radar items + all investigations and prototypes
    radar_items = problem.radar_items
    investigations = Investigation.query.all()
    prototypes = Prototype.query.all()

    # Build scout context from selected reports only (or none)
    if selected_report_ids:
        scout_ctx = format_scout_context_for_reports(selected_report_ids)
    else:
        scout_ctx = ""

    try:
        result = generate_approaches(
            problem, radar_items, investigations, prototypes, scout_ctx, additional_info,
            refined_description=problem.refined_description,
            problem_space_map=problem.problem_space_map,
        )
    except ValueError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": f"AI service error: {e}"}), 500

    # Persist the new run
    run = SolverRun(
        problem_id=id,
        user_id=current_user.id,
        approaches=result.get("approaches", []),
        tasks={},
        scout_report_ids=selected_report_ids,
        additional_info=additional_info or None,
    )
    db.session.add(run)
    db.session.commit()

    return jsonify({
        "run_id": run.id,
        "approaches": run.approaches,
        "tasks": run.tasks,
        "upvotes": run.upvotes,
        "label": run.label,
        "scout_report_ids": run.scout_report_ids or [],
        "additional_info": run.additional_info or "",
        "created_at": run.created_at.strftime("%Y-%m-%d %H:%M"),
    })


@solver_bp.route("/<int:id>/solve/deeper", methods=["POST"])
@login_required
def solve_deeper(id):
    """Break a specific approach into implementation tasks."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    data = request.get_json() or {}
    run_id = data.get("run_id")
    approach_index = data.get("approach_index")

    if run_id is None or approach_index is None:
        return jsonify({"error": "run_id and approach_index are required"}), 400

    run = db.session.get(SolverRun, run_id)
    if not run or run.problem_id != id or run.user_id != current_user.id:
        return jsonify({"error": "Solver run not found."}), 404

    approaches = run.approaches or []
    if approach_index < 0 or approach_index >= len(approaches):
        return jsonify({"error": "Invalid approach index"}), 400

    approach = approaches[approach_index]

    try:
        result = generate_tasks(problem, approach)
    except Exception as e:
        return jsonify({"error": f"AI service error: {e}"}), 500

    # Persist tasks on the run (JSON column — need to copy to trigger update)
    tasks = dict(run.tasks or {})
    tasks[str(approach_index)] = result.get("tasks", [])
    run.tasks = tasks
    db.session.commit()

    return jsonify(result)


@solver_bp.route("/<int:id>/solve/subtasks", methods=["POST"])
@login_required
def solve_subtasks(id):
    """Break a specific task into detailed sub-tasks."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    data = request.get_json() or {}
    run_id = data.get("run_id")
    approach_index = data.get("approach_index")
    task_index = data.get("task_index")

    if run_id is None or approach_index is None or task_index is None:
        return jsonify({"error": "run_id, approach_index, and task_index are required"}), 400

    run = db.session.get(SolverRun, run_id)
    if not run or run.problem_id != id or run.user_id != current_user.id:
        return jsonify({"error": "Solver run not found."}), 404

    approaches = run.approaches or []
    if approach_index < 0 or approach_index >= len(approaches):
        return jsonify({"error": "Invalid approach index"}), 400

    approach = approaches[approach_index]
    tasks_list = (run.tasks or {}).get(str(approach_index), [])

    if task_index < 0 or task_index >= len(tasks_list):
        return jsonify({"error": "Invalid task index"}), 400

    task = tasks_list[task_index]

    try:
        result = generate_subtasks(problem, approach, task)
    except Exception as e:
        return jsonify({"error": f"AI service error: {e}"}), 500

    # Persist subtasks on the task (JSON column — need to copy to trigger update)
    tasks = dict(run.tasks or {})
    task_list_copy = list(tasks.get(str(approach_index), []))
    task_copy = dict(task_list_copy[task_index])
    task_copy["subtasks"] = result.get("subtasks", [])
    task_list_copy[task_index] = task_copy
    tasks[str(approach_index)] = task_list_copy
    run.tasks = tasks
    db.session.commit()

    return jsonify(result)


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

@solver_bp.route("/<int:id>/solve/history")
@login_required
def history(id):
    """Return all saved solver runs for this problem (newest first)."""
    runs = (
        SolverRun.query
        .filter_by(problem_id=id, user_id=current_user.id)
        .order_by(SolverRun.created_at.desc())
        .all()
    )
    return jsonify([
        {
            "run_id": r.id,
            "approaches": r.approaches,
            "tasks": r.tasks or {},
            "upvotes": r.upvotes,
            "label": r.label,
            "scout_report_ids": r.scout_report_ids or [],
            "additional_info": r.additional_info or "",
            "created_at": r.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for r in runs
    ])


# ---------------------------------------------------------------------------
# Run management: upvote, edit label, delete
# ---------------------------------------------------------------------------

@solver_bp.route("/<int:id>/solve/<int:run_id>/upvote", methods=["POST"])
@login_required
def upvote(id, run_id):
    """Toggle upvote on a solver run."""
    run = db.session.get(SolverRun, run_id)
    if not run or run.problem_id != id or run.user_id != current_user.id:
        return jsonify({"error": "Run not found"}), 404

    data = request.get_json() or {}
    # Toggle: if already upvoted (>0) and user sends upvote again, remove it
    if data.get("remove"):
        run.upvotes = max(0, run.upvotes - 1)
    else:
        run.upvotes = run.upvotes + 1
    db.session.commit()
    return jsonify({"upvotes": run.upvotes})


@solver_bp.route("/<int:id>/solve/<int:run_id>/label", methods=["POST"])
@login_required
def edit_label(id, run_id):
    """Update the user-editable label on a solver run."""
    run = db.session.get(SolverRun, run_id)
    if not run or run.problem_id != id or run.user_id != current_user.id:
        return jsonify({"error": "Run not found"}), 404

    data = request.get_json() or {}
    run.label = (data.get("label") or "").strip()[:200]
    db.session.commit()
    return jsonify({"label": run.label})


@solver_bp.route("/<int:id>/solve/<int:run_id>", methods=["DELETE"])
@login_required
def delete_run(id, run_id):
    """Delete a solver run."""
    run = db.session.get(SolverRun, run_id)
    if not run or run.problem_id != id or run.user_id != current_user.id:
        return jsonify({"error": "Run not found"}), 404

    db.session.delete(run)
    db.session.commit()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

@solver_bp.route("/<int:id>/solve/export")
@login_required
def export(id):
    """Export tasks for an approach as a downloadable text file."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    run_id = request.args.get("run_id", type=int)
    approach_index = request.args.get("approach_index", type=int)

    if run_id is None or approach_index is None:
        return jsonify({"error": "run_id and approach_index are required"}), 400

    run = db.session.get(SolverRun, run_id)
    if not run or run.problem_id != id or run.user_id != current_user.id:
        return jsonify({"error": "Solver run not found."}), 404

    approaches = run.approaches or []
    if approach_index < 0 or approach_index >= len(approaches):
        return jsonify({"error": "Invalid approach index"}), 400

    tasks = (run.tasks or {}).get(str(approach_index))
    if not tasks:
        return jsonify({"error": "No tasks found for this approach. Click 'Go Deeper' first."}), 400

    approach = approaches[approach_index]
    content = format_export(problem, approach, tasks)

    return Response(
        content,
        mimetype="text/plain",
        headers={
            "Content-Disposition": f'attachment; filename="problem-{id}-approach-{approach_index + 1}-prompts.txt"'
        },
    )


# ---------------------------------------------------------------------------
# Problem-level export (Markdown / PowerPoint)
# ---------------------------------------------------------------------------

@solver_bp.route("/<int:id>/export")
@login_required
def export_problem(id):
    """Export full problem data as Markdown or PowerPoint."""
    import re as _re
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    fmt = request.args.get("format", "md")
    slug = _re.sub(r'[^a-z0-9-]', '', problem.title[:50].lower().replace(" ", "-"))

    if fmt == "pptx":
        from services.export_service import export_pptx
        buf = export_pptx(problem)
        return Response(
            buf.getvalue(),
            mimetype="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            headers={"Content-Disposition": f'attachment; filename="problem-{id}-{slug}.pptx"'},
        )
    else:
        from services.export_service import export_markdown
        content = export_markdown(problem)
        return Response(
            content,
            mimetype="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="problem-{id}-{slug}.md"'},
        )

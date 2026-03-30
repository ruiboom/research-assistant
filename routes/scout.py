"""
AI Scout blueprint.

Scout reports are nested under problems: /problems/<problem_id>/scout/...
A report must belong to at least one problem and can be shared across multiple.
"""

from datetime import date
from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required
from models import db, ScoutReport, ScoutFinding, RadarItem, Problem
from services.ai_scout import run_scout, get_last_scout_date

scout_bp = Blueprint("scout", __name__, template_folder="../templates")


@scout_bp.route("/")
@login_required
def list(problem_id):
    """Scout reports for a specific problem."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash("Problem not found.", "error")
        return redirect(url_for("problems.list"))

    reports = sorted(problem.scout_reports, key=lambda r: r.created_at, reverse=True)

    # Last scout date for this problem's reports
    last_date = reports[0].created_at if reports else None

    return render_template(
        "scout/list.html",
        reports=reports,
        problem=problem,
        last_scout_date=last_date,
    )


@scout_bp.route("/run", methods=["POST"])
@login_required
def run(problem_id):
    """Trigger a new scout run for this problem. Returns JSON."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    data = request.get_json() or {}
    topic = (data.get("topic") or "").strip() or None
    time_range = data.get("range", "month")

    # Auto-enrich topic with problem context
    problem_context = f"Problem: {problem.title}"
    if problem.description:
        problem_context += f"\nDescription: {problem.description}"

    # Enrich with refiner/mapper output if available
    if problem.refined_description:
        rd = problem.refined_description
        if rd.get("refined_summary"):
            problem_context += f"\nRefined Summary: {rd['refined_summary']}"
        if rd.get("sub_challenges"):
            challenges = ", ".join(c["title"] for c in rd["sub_challenges"])
            problem_context += f"\nSub-challenges: {challenges}"

    if problem.problem_space_map:
        pm = problem.problem_space_map
        if pm.get("branches"):
            branch_labels = ", ".join(b["label"] for b in pm["branches"])
            problem_context += f"\nProblem dimensions: {branch_labels}"

    if topic:
        topic = f"{problem_context}\n\nAdditional focus: {topic}"
    else:
        topic = problem_context

    try:
        report = run_scout(search_topic=topic, time_range=time_range)
    except ValueError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": f"Scout failed: {e}"}), 500

    # Link the report to this problem
    report.problems.append(problem)
    db.session.commit()

    return jsonify({
        "report_id": report.id,
        "title": report.title,
        "status": report.status,
        "findings_count": len(report.findings),
    })


@scout_bp.route("/<int:id>")
@login_required
def detail(problem_id, id):
    """View a single scout report with all findings."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash("Problem not found.", "error")
        return redirect(url_for("problems.list"))

    report = db.session.get(ScoutReport, id)
    if not report:
        flash("Report not found.", "error")
        return redirect(url_for("scout.list", problem_id=problem_id))

    return render_template("scout/detail.html", report=report, problem=problem)


@scout_bp.route("/finding/<int:id>/add-to-radar", methods=["POST"])
@login_required
def add_to_radar(problem_id, id):
    """Create a RadarItem from a ScoutFinding and link to the parent problem."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    finding = db.session.get(ScoutFinding, id)
    if not finding:
        return jsonify({"error": "Finding not found"}), 404

    if finding.radar_item_id:
        return jsonify({"error": "Already added to radar", "radar_item_id": finding.radar_item_id}), 400

    new_item = RadarItem(
        name=finding.title,
        category=finding.category,
        summary=finding.description,
        maturity=finding.maturity_estimate,
        relevance=finding.relevance,
        source_url=finding.source_url,
        date_spotted=date.today(),
        status="watching",
        tags=finding.tags or [],
        notes=f"Added from Scout Report #{finding.report_id}",
    )
    # Link to parent problem
    new_item.problems.append(problem)

    db.session.add(new_item)
    db.session.flush()

    finding.radar_item_id = new_item.id
    db.session.commit()

    return jsonify({
        "success": True,
        "radar_item_id": new_item.id,
        "name": new_item.name,
    })


@scout_bp.route("/search")
@login_required
def search(problem_id):
    """Full-text search across reports and findings for this problem."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash("Problem not found.", "error")
        return redirect(url_for("problems.list"))

    q = request.args.get("q", "").strip()
    if not q:
        return redirect(url_for("scout.list", problem_id=problem_id))

    pattern = f"%{q}%"

    # Get report IDs for this problem
    problem_report_ids = {r.id for r in problem.scout_reports}
    if not problem_report_ids:
        return render_template(
            "scout/search_results.html",
            query=q,
            reports=[],
            matching_finding_ids=set(),
            problem=problem,
        )

    matching_reports = ScoutReport.query.filter(
        ScoutReport.id.in_(problem_report_ids),
        db.or_(
            ScoutReport.summary.ilike(pattern),
            ScoutReport.title.ilike(pattern),
        )
    ).order_by(ScoutReport.created_at.desc()).all()

    matching_findings = ScoutFinding.query.filter(
        ScoutFinding.report_id.in_(problem_report_ids),
        db.or_(
            ScoutFinding.title.ilike(pattern),
            ScoutFinding.description.ilike(pattern),
        )
    ).all()

    finding_report_ids = {f.report_id for f in matching_findings}
    extra_reports = ScoutReport.query.filter(
        ScoutReport.id.in_(finding_report_ids)
    ).all() if finding_report_ids else []

    seen = {r.id for r in matching_reports}
    all_reports = list(matching_reports)
    for r in extra_reports:
        if r.id not in seen:
            all_reports.append(r)
            seen.add(r.id)

    matching_finding_ids = {f.id for f in matching_findings}

    return render_template(
        "scout/search_results.html",
        query=q,
        reports=all_reports,
        matching_finding_ids=matching_finding_ids,
        problem=problem,
    )

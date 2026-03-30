"""
Flask Blueprint for Problem CRUD Operations

Provides routes for listing, creating, editing, and viewing problems,
as well as linking investigations and prototypes to problems.
All routes require authentication.
"""

from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required
from models import (
    db,
    Problem,
    Investigation,
    Prototype,
    Comment,
    PROBLEM_CATEGORIES_DEFAULTS,
    IMPACT_LEVELS,
    URGENCY_LEVELS,
    PROBLEM_STATUSES,
    CLOSURE_REASONS,
)

# Create the blueprint with url_prefix to be set in app.py
problems_bp = Blueprint("problems", __name__, template_folder="../templates")


def _get_distinct_categories():
    """Return distinct categories from existing problems for datalist suggestions."""
    rows = db.session.query(Problem.category).distinct().order_by(Problem.category).all()
    existing = [r[0] for r in rows if r[0]]
    seen = set(existing)
    for d in PROBLEM_CATEGORIES_DEFAULTS:
        if d not in seen:
            existing.append(d)
            seen.add(d)
    return existing


@problems_bp.route("/", methods=["GET"])
@login_required
def list():
    """
    List all problems, ordered by priority_score descending.
    Filterable by status and category via query parameters.
    """
    # Get filter parameters from query string
    status_filter = request.args.get("status", type=str)
    category_filter = request.args.get("category", type=str)

    # Build base query
    query = Problem.query

    # Apply filters if provided
    if status_filter:
        query = query.filter_by(status=status_filter)
    if category_filter:
        query = query.filter_by(category=category_filter)

    # Sort by priority_score descending (nulls last)
    problems = query.order_by(Problem.priority_score.desc()).all()

    return render_template(
        "problems/list.html",
        problems=problems,
        statuses=PROBLEM_STATUSES,
        categories=_get_distinct_categories(),
        selected_status=status_filter,
        selected_category=category_filter,
    )


@problems_bp.route("/new", methods=["GET"])
@login_required
def new():
    """Render the form for creating a new problem."""
    return render_template(
        "problems/form.html",
        categories=_get_distinct_categories(),
        impacts=IMPACT_LEVELS,
        urgencies=URGENCY_LEVELS,
        statuses=PROBLEM_STATUSES,
        closure_reasons=CLOSURE_REASONS,
        problem=None,
    )


@problems_bp.route("/create", methods=["POST"])
@login_required
def create():
    """
    Create a new problem from form data.
    Expects form fields: title, description, source_name, source_team,
    category, impact, urgency, priority_score (optional), status,
    closure_reason, tags (comma-separated).
    """
    try:
        # Extract form data
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        source_name = request.form.get("source_name", "").strip()
        source_team = request.form.get("source_team", "").strip()
        category = request.form.get("category", "").strip()
        impact = request.form.get("impact", "").strip()
        urgency = request.form.get("urgency", "").strip()
        status = request.form.get("status", "").strip()
        closure_reason = request.form.get("closure_reason", None)
        tags_str = request.form.get("tags", "").strip()

        # Parse priority_score (optional integer)
        priority_score = None
        if request.form.get("priority_score", "").strip():
            try:
                priority_score = int(request.form.get("priority_score"))
            except ValueError:
                flash("Priority score must be an integer", "error")
                return redirect(url_for("problems.new"))

        # Parse tags from comma-separated string
        tags = (
            [tag.strip() for tag in tags_str.split(",") if tag.strip()]
            if tags_str
            else []
        )

        # Validate required fields
        if not title or not category or not impact or not urgency:
            flash("Title, category, impact, and urgency are required", "error")
            return redirect(url_for("problems.new"))

        # Create new problem
        problem = Problem(
            title=title,
            description=description,
            source_name=source_name,
            source_team=source_team,
            category=category,
            impact=impact,
            urgency=urgency,
            priority_score=priority_score,
            status=status,
            closure_reason=closure_reason,
            tags=tags,
        )

        db.session.add(problem)
        db.session.commit()

        flash(f"Problem '{title}' created successfully", "success")
        return redirect(url_for("problems.detail", id=problem.id))

    except Exception as e:
        db.session.rollback()
        flash(f"Error creating problem: {str(e)}", "error")
        return redirect(url_for("problems.new"))


@problems_bp.route("/<int:id>", methods=["GET"])
@login_required
def detail(id):
    """
    Display detail view for a problem.
    Shows the problem, linked investigations, linked prototypes, and comments.
    """
    problem = Problem.query.get_or_404(id)

    # Fetch linked investigations and prototypes
    investigations = problem.investigations
    prototypes = problem.prototypes

    # Fetch all investigations/prototypes for linking
    available_investigations = Investigation.query.order_by(Investigation.title).all()
    available_prototypes = Prototype.query.order_by(Prototype.name).all()

    # Fetch comments for this problem, ordered by most recent first
    comments = Comment.query.filter_by(
        entity_type="problem", entity_id=id
    ).order_by(Comment.created_at.desc()).all()

    return render_template(
        "problems/detail.html",
        problem=problem,
        investigations=investigations,
        prototypes=prototypes,
        available_investigations=available_investigations,
        available_prototypes=available_prototypes,
        comments=comments,
    )


@problems_bp.route("/<int:id>/edit", methods=["GET"])
@login_required
def edit(id):
    """Render the form for editing an existing problem."""
    problem = Problem.query.get_or_404(id)

    return render_template(
        "problems/form.html",
        problem=problem,
        categories=_get_distinct_categories(),
        impacts=IMPACT_LEVELS,
        urgencies=URGENCY_LEVELS,
        statuses=PROBLEM_STATUSES,
        closure_reasons=CLOSURE_REASONS,
    )


@problems_bp.route("/<int:id>/update", methods=["POST"])
@login_required
def update(id):
    """
    Update an existing problem from form data.
    Expects same form fields as create_problem.
    """
    problem = Problem.query.get_or_404(id)

    try:
        # Extract form data
        problem.title = request.form.get("title", "").strip()
        problem.description = request.form.get("description", "").strip()
        problem.source_name = request.form.get("source_name", "").strip()
        problem.source_team = request.form.get("source_team", "").strip()
        problem.category = request.form.get("category", "").strip()
        problem.impact = request.form.get("impact", "").strip()
        problem.urgency = request.form.get("urgency", "").strip()
        problem.status = request.form.get("status", "").strip()
        problem.closure_reason = request.form.get("closure_reason", None)

        # Parse priority_score (optional integer)
        if request.form.get("priority_score", "").strip():
            try:
                problem.priority_score = int(request.form.get("priority_score"))
            except ValueError:
                flash("Priority score must be an integer", "error")
                return redirect(url_for("problems.edit", id=id))
        else:
            problem.priority_score = None

        # Parse tags from comma-separated string
        tags_str = request.form.get("tags", "").strip()
        problem.tags = (
            [tag.strip() for tag in tags_str.split(",") if tag.strip()]
            if tags_str
            else []
        )

        # Validate required fields
        if not problem.title or not problem.category or not problem.impact or not problem.urgency:
            flash("Title, category, impact, and urgency are required", "error")
            return redirect(url_for("problems.edit", id=id))

        db.session.commit()
        flash(f"Problem '{problem.title}' updated successfully", "success")
        return redirect(url_for("problems.detail", id=problem.id))

    except Exception as e:
        db.session.rollback()
        flash(f"Error updating problem: {str(e)}", "error")
        return redirect(url_for("problems.edit", id=id))


@problems_bp.route("/<int:id>/link-investigation", methods=["POST"])
@login_required
def link_investigation(id):
    """
    Link an existing investigation to this problem.
    Expects form field: investigation_id (the ID of the investigation to link).
    """
    problem = Problem.query.get_or_404(id)
    investigation_id = request.form.get("investigation_id", type=int)

    try:
        investigation = Investigation.query.get_or_404(investigation_id)

        # Check if already linked
        if investigation not in problem.investigations:
            problem.investigations.append(investigation)
            db.session.commit()
            flash(
                f"Investigation '{investigation.title}' linked to problem",
                "success",
            )
        else:
            flash("Investigation is already linked to this problem", "info")

    except Exception as e:
        db.session.rollback()
        flash(f"Error linking investigation: {str(e)}", "error")

    return redirect(url_for("problems.detail", id=id))


@problems_bp.route("/<int:id>/link-prototype", methods=["POST"])
@login_required
def link_prototype(id):
    """
    Link an existing prototype to this problem.
    Expects form field: prototype_id (the ID of the prototype to link).
    """
    problem = Problem.query.get_or_404(id)
    prototype_id = request.form.get("prototype_id", type=int)

    try:
        prototype = Prototype.query.get_or_404(prototype_id)

        # Check if already linked
        if prototype not in problem.prototypes:
            problem.prototypes.append(prototype)
            db.session.commit()
            flash(
                f"Prototype '{prototype.title}' linked to problem",
                "success",
            )
        else:
            flash("Prototype is already linked to this problem", "info")

    except Exception as e:
        db.session.rollback()
        flash(f"Error linking prototype: {str(e)}", "error")

    return redirect(url_for("problems.detail", id=id))

"""
Prototype CRUD operations blueprint.
Handles listing, creating, updating, and managing prototypes with their linked
investigations, problems, decision logs, and comments.
"""

from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required
from models import db, Prototype, Investigation, Problem, Comment, PROTOTYPE_STAGES, HANDOFF_STATUSES
from datetime import date

# Create blueprint with custom template folder
prototypes_bp = Blueprint('prototypes', __name__, template_folder="../templates")


@prototypes_bp.route('/', methods=['GET'])
@login_required
def list():
    """
    List all prototypes with optional filtering by stage and handoff_status.
    Query params: stage, handoff_status
    """
    query = Prototype.query

    # Filter by stage if provided
    stage_filter = request.args.get('stage')
    if stage_filter:
        query = query.filter_by(stage=stage_filter)

    # Filter by handoff_status if provided
    handoff_filter = request.args.get('handoff_status')
    if handoff_filter:
        query = query.filter_by(handoff_status=handoff_filter)

    prototypes = query.all()

    return render_template(
        'prototypes/list.html',
        prototypes=prototypes,
        stages=PROTOTYPE_STAGES,
        handoff_statuses=HANDOFF_STATUSES,
        selected_stage=stage_filter,
        selected_handoff_status=handoff_filter
    )


@prototypes_bp.route('/new', methods=['GET'])
@login_required
def new():
    """Render the create prototype form."""
    investigations = Investigation.query.all()

    return render_template(
        'prototypes/form.html',
        prototype=None,
        stages=PROTOTYPE_STAGES,
        handoff_statuses=HANDOFF_STATUSES,
        investigations=investigations
    )


@prototypes_bp.route('/create', methods=['POST'])
@login_required
def create():
    """
    Create a new prototype from form data.
    Expected fields:
    - name, description, stage, owner, target_team, acceptance_criteria
    - start_date (parse from string), demo_url, repo_url
    - tech_stack (comma-separated → list), handoff_status
    - investigation_id (optional int), tags (comma-separated → list)
    """
    try:
        # Parse basic fields
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        stage = request.form.get('stage', '').strip()
        owner = request.form.get('owner', '').strip()
        target_team = request.form.get('target_team', '').strip()
        acceptance_criteria = request.form.get('acceptance_criteria', '').strip()
        demo_url = request.form.get('demo_url', '').strip()
        repo_url = request.form.get('repo_url', '').strip()
        handoff_status = request.form.get('handoff_status', '').strip()

        # Parse start_date
        start_date_str = request.form.get('start_date', '').strip()
        start_date_obj = None
        if start_date_str:
            try:
                start_date_obj = date.fromisoformat(start_date_str)
            except ValueError:
                flash('Invalid start_date format. Use YYYY-MM-DD.', 'error')
                return redirect(url_for('prototypes.new'))

        # Parse tech_stack (comma-separated → list)
        tech_stack_str = request.form.get('tech_stack', '').strip()
        tech_stack = [t.strip() for t in tech_stack_str.split(',') if t.strip()] if tech_stack_str else []

        # Parse tags (comma-separated → list)
        tags_str = request.form.get('tags', '').strip()
        tags = [t.strip() for t in tags_str.split(',') if t.strip()] if tags_str else []

        # Parse investigation_id (optional)
        investigation_id = request.form.get('investigation_id', '').strip()
        investigation_id = int(investigation_id) if investigation_id else None

        # Validate required fields
        if not name:
            flash('Prototype name is required.', 'error')
            return redirect(url_for('prototypes.new'))

        # Create prototype
        prototype = Prototype(
            name=name,
            description=description,
            stage=stage,
            owner=owner,
            target_team=target_team,
            acceptance_criteria=acceptance_criteria,
            start_date=start_date_obj,
            demo_url=demo_url if demo_url else None,
            repo_url=repo_url if repo_url else None,
            tech_stack=tech_stack,
            handoff_status=handoff_status,
            investigation_id=investigation_id,
            tags=tags,
            decision_log=[]
        )

        db.session.add(prototype)
        db.session.commit()

        flash(f'Prototype "{name}" created successfully.', 'success')
        return redirect(url_for('prototypes.detail', id=prototype.id))

    except Exception as e:
        db.session.rollback()
        flash(f'Error creating prototype: {str(e)}', 'error')
        return redirect(url_for('prototypes.new'))


@prototypes_bp.route('/<int:id>', methods=['GET'])
@login_required
def detail(id):
    """
    Detail view showing the prototype, linked investigation, linked problems,
    decision log, and comments.
    """
    prototype = Prototype.query.get_or_404(id)

    # Fetch linked investigation
    investigation = None
    if prototype.investigation_id:
        investigation = Investigation.query.get(prototype.investigation_id)

    # Fetch linked problems
    problems = prototype.problems if hasattr(prototype, 'problems') else []

    # Fetch comments for this prototype
    comments = Comment.query.filter_by(
        entity_type='prototype',
        entity_id=id
    ).all()

    # Fetch all problems for the linking form
    all_problems = Problem.query.order_by(Problem.title).all()

    return render_template(
        'prototypes/detail.html',
        prototype=prototype,
        investigation=investigation,
        comments=comments,
        available_problems=all_problems,
        stages=PROTOTYPE_STAGES,
        handoff_statuses=HANDOFF_STATUSES
    )


@prototypes_bp.route('/<int:id>/edit', methods=['GET'])
@login_required
def edit(id):
    """Render the edit prototype form."""
    prototype = Prototype.query.get_or_404(id)
    investigations = Investigation.query.all()

    return render_template(
        'prototypes/form.html',
        prototype=prototype,
        stages=PROTOTYPE_STAGES,
        handoff_statuses=HANDOFF_STATUSES,
        investigations=investigations
    )


@prototypes_bp.route('/<int:id>/update', methods=['POST'])
@login_required
def update(id):
    """
    Update a prototype from form data.
    Expected fields: same as create
    """
    prototype = Prototype.query.get_or_404(id)

    try:
        # Parse basic fields
        prototype.name = request.form.get('name', '').strip()
        prototype.description = request.form.get('description', '').strip()
        prototype.stage = request.form.get('stage', '').strip()
        prototype.owner = request.form.get('owner', '').strip()
        prototype.target_team = request.form.get('target_team', '').strip()
        prototype.acceptance_criteria = request.form.get('acceptance_criteria', '').strip()
        prototype.demo_url = request.form.get('demo_url', '').strip() or None
        prototype.repo_url = request.form.get('repo_url', '').strip() or None
        prototype.handoff_status = request.form.get('handoff_status', '').strip()

        # Parse start_date
        start_date_str = request.form.get('start_date', '').strip()
        if start_date_str:
            try:
                prototype.start_date = date.fromisoformat(start_date_str)
            except ValueError:
                flash('Invalid start_date format. Use YYYY-MM-DD.', 'error')
                return redirect(url_for('prototypes.edit', id=id))

        # Parse tech_stack (comma-separated → list)
        tech_stack_str = request.form.get('tech_stack', '').strip()
        prototype.tech_stack = [t.strip() for t in tech_stack_str.split(',') if t.strip()] if tech_stack_str else []

        # Parse tags (comma-separated → list)
        tags_str = request.form.get('tags', '').strip()
        prototype.tags = [t.strip() for t in tags_str.split(',') if t.strip()] if tags_str else []

        # Parse investigation_id (optional)
        investigation_id = request.form.get('investigation_id', '').strip()
        prototype.investigation_id = int(investigation_id) if investigation_id else None

        # Validate required fields
        if not prototype.name:
            flash('Prototype name is required.', 'error')
            return redirect(url_for('prototypes.edit', id=id))

        db.session.commit()

        flash(f'Prototype "{prototype.name}" updated successfully.', 'success')
        return redirect(url_for('prototypes.detail', id=id))

    except Exception as e:
        db.session.rollback()
        flash(f'Error updating prototype: {str(e)}', 'error')
        return redirect(url_for('prototypes.edit', id=id))


@prototypes_bp.route('/<int:id>/link-problem', methods=['POST'])
@login_required
def link_problem(id):
    """
    Link an existing problem to this prototype.
    Expected form field: problem_id (int)
    """
    prototype = Prototype.query.get_or_404(id)

    try:
        problem_id_str = request.form.get('problem_id', '').strip()
        if not problem_id_str:
            flash('Problem ID is required.', 'error')
            return redirect(url_for('prototypes.detail', id=id))

        problem_id = int(problem_id_str)
        problem = Problem.query.get_or_404(problem_id)

        # Add problem to prototype's problems if not already linked
        if not hasattr(prototype, 'problems'):
            prototype.problems = []

        if problem not in prototype.problems:
            prototype.problems.append(problem)
            db.session.commit()
            flash(f'Problem "{problem.name}" linked successfully.', 'success')
        else:
            flash('This problem is already linked to the prototype.', 'info')

    except ValueError:
        flash('Invalid problem ID.', 'error')
    except Exception as e:
        db.session.rollback()
        flash(f'Error linking problem: {str(e)}', 'error')

    return redirect(url_for('prototypes.detail', id=id))


@prototypes_bp.route('/<int:id>/add-decision', methods=['POST'])
@login_required
def add_decision(id):
    """
    Add a decision log entry to the prototype.
    Expected form fields: date, decision, rationale, made_by
    """
    prototype = Prototype.query.get_or_404(id)

    try:
        # Parse decision log entry
        decision_date_str = request.form.get('date', '').strip()
        decision_text = request.form.get('decision', '').strip()
        rationale = request.form.get('rationale', '').strip()
        made_by = request.form.get('made_by', '').strip()

        # Validate required fields
        if not decision_text:
            flash('Decision text is required.', 'error')
            return redirect(url_for('prototypes.detail', id=id))

        # Parse date
        decision_date = None
        if decision_date_str:
            try:
                decision_date = date.fromisoformat(decision_date_str)
            except ValueError:
                flash('Invalid date format. Use YYYY-MM-DD.', 'error')
                return redirect(url_for('prototypes.detail', id=id))
        else:
            decision_date = date.today()

        # Create decision log entry
        decision_entry = {
            'date': decision_date.isoformat(),
            'decision': decision_text,
            'rationale': rationale,
            'made_by': made_by
        }

        # Append to decision_log
        if not prototype.decision_log:
            prototype.decision_log = []

        prototype.decision_log.append(decision_entry)

        # Mark JSON as modified and commit
        from sqlalchemy import update
        db.session.execute(
            update(Prototype).where(Prototype.id == id).values(decision_log=prototype.decision_log)
        )
        db.session.commit()

        flash('Decision log entry added successfully.', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'Error adding decision log entry: {str(e)}', 'error')

    return redirect(url_for('prototypes.detail', id=id))

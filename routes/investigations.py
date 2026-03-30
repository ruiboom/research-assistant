from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required
from models import db, Investigation, Problem, RadarItem, Comment, INVESTIGATION_STATUSES, RECOMMENDATIONS, EFFORT_ESTIMATES
from datetime import date

# Create the investigations blueprint
investigations_bp = Blueprint(
    'investigations',
    __name__,
    url_prefix='/investigations',
    template_folder='../templates'
)


# Route 1: List all investigations with optional filtering
@investigations_bp.route('/', methods=['GET'])
@login_required
def list():
    """
    Display all investigations with optional filtering.
    Query parameters:
    - status: filter by investigation status
    - recommendation: filter by recommendation type
    """
    query = Investigation.query

    # Apply status filter if provided
    status_filter = request.args.get('status')
    if status_filter and status_filter in INVESTIGATION_STATUSES:
        query = query.filter_by(status=status_filter)

    # Apply recommendation filter if provided
    recommendation_filter = request.args.get('recommendation')
    if recommendation_filter and recommendation_filter in RECOMMENDATIONS:
        query = query.filter_by(recommendation=recommendation_filter)

    investigations = query.all()

    return render_template(
        'investigations/list.html',
        investigations=investigations,
        statuses=INVESTIGATION_STATUSES,
        recommendations=RECOMMENDATIONS,
        active_status=status_filter,
        active_recommendation=recommendation_filter
    )


# Route 2: Display create investigation form
@investigations_bp.route('/new', methods=['GET'])
@login_required
def new():
    """Render the form for creating a new investigation."""
    return render_template(
        'investigations/form.html',
        investigation=None,
        statuses=INVESTIGATION_STATUSES,
        recommendations=RECOMMENDATIONS,
        effort_estimates=EFFORT_ESTIMATES
    )


# Route 3: Create a new investigation from form submission
@investigations_bp.route('/create', methods=['POST'])
@login_required
def create():
    """
    Create a new investigation from form data.
    Expected form fields:
    - title: investigation title
    - hypothesis: research hypothesis
    - approach: investigation approach
    - findings: findings so far
    - recommendation: recommended action
    - status: current status
    - owner: investigation owner
    - start_date: when investigation started (YYYY-MM-DD)
    - end_date: when investigation ended (YYYY-MM-DD, optional)
    - effort_estimate: estimated effort level
    - tags: comma-separated tags
    """
    try:
        # Parse date fields
        start_date_str = request.form.get('start_date')
        end_date_str = request.form.get('end_date')

        start_date = date.fromisoformat(start_date_str) if start_date_str else None
        end_date = date.fromisoformat(end_date_str) if end_date_str else None

        # Parse tags from comma-separated string
        tags_str = request.form.get('tags', '')
        tags = [tag.strip() for tag in tags_str.split(',') if tag.strip()]

        # Create new investigation
        investigation = Investigation(
            title=request.form.get('title'),
            hypothesis=request.form.get('hypothesis'),
            approach=request.form.get('approach'),
            findings=request.form.get('findings'),
            recommendation=request.form.get('recommendation'),
            status=request.form.get('status'),
            owner=request.form.get('owner'),
            start_date=start_date,
            end_date=end_date,
            effort_estimate=request.form.get('effort_estimate'),
            tags=tags
        )

        db.session.add(investigation)
        db.session.commit()

        flash(f'Investigation "{investigation.title}" created successfully.', 'success')
        return redirect(url_for('investigations.detail', id=investigation.id))

    except Exception as e:
        db.session.rollback()
        flash(f'Error creating investigation: {str(e)}', 'danger')
        return redirect(url_for('investigations.new'))


# Route 4: Display investigation detail view
@investigations_bp.route('/<int:id>', methods=['GET'])
@login_required
def detail(id):
    """
    Display a single investigation with all related data:
    - Investigation details
    - Linked problems
    - Linked radar items
    - Spawned prototypes
    - Comments on this investigation
    """
    investigation = Investigation.query.get_or_404(id)

    # Fetch comments for this investigation
    comments = Comment.query.filter_by(
        entity_type='investigation',
        entity_id=id
    ).all()

    # Fetch all problems and radar items for the linking forms
    all_problems = Problem.query.order_by(Problem.title).all()
    all_radar_items = RadarItem.query.order_by(RadarItem.name).all()

    return render_template(
        'investigations/detail.html',
        investigation=investigation,
        comments=comments,
        available_problems=all_problems,
        available_radar_items=all_radar_items,
        statuses=INVESTIGATION_STATUSES,
        recommendations=RECOMMENDATIONS,
        effort_estimates=EFFORT_ESTIMATES
    )


# Route 5: Display edit investigation form
@investigations_bp.route('/<int:id>/edit', methods=['GET'])
@login_required
def edit(id):
    """Render the form for editing an existing investigation."""
    investigation = Investigation.query.get_or_404(id)

    return render_template(
        'investigations/form.html',
        investigation=investigation,
        statuses=INVESTIGATION_STATUSES,
        recommendations=RECOMMENDATIONS,
        effort_estimates=EFFORT_ESTIMATES
    )


# Route 6: Update an investigation from form submission
@investigations_bp.route('/<int:id>/update', methods=['POST'])
@login_required
def update(id):
    """
    Update an existing investigation from form data.
    Expected form fields (same as create):
    - title, hypothesis, approach, findings, recommendation, status,
    - owner, start_date, end_date, effort_estimate, tags
    """
    investigation = Investigation.query.get_or_404(id)

    try:
        # Parse date fields
        start_date_str = request.form.get('start_date')
        end_date_str = request.form.get('end_date')

        start_date = date.fromisoformat(start_date_str) if start_date_str else None
        end_date = date.fromisoformat(end_date_str) if end_date_str else None

        # Parse tags from comma-separated string
        tags_str = request.form.get('tags', '')
        tags = [tag.strip() for tag in tags_str.split(',') if tag.strip()]

        # Update investigation fields
        investigation.title = request.form.get('title')
        investigation.hypothesis = request.form.get('hypothesis')
        investigation.approach = request.form.get('approach')
        investigation.findings = request.form.get('findings')
        investigation.recommendation = request.form.get('recommendation')
        investigation.status = request.form.get('status')
        investigation.owner = request.form.get('owner')
        investigation.start_date = start_date
        investigation.end_date = end_date
        investigation.effort_estimate = request.form.get('effort_estimate')
        investigation.tags = tags

        db.session.commit()

        flash(f'Investigation "{investigation.title}" updated successfully.', 'success')
        return redirect(url_for('investigations.detail', id=investigation.id))

    except Exception as e:
        db.session.rollback()
        flash(f'Error updating investigation: {str(e)}', 'danger')
        return redirect(url_for('investigations.edit', id=investigation.id))


# Route 7: Link an existing problem to the investigation
@investigations_bp.route('/<int:id>/link-problem', methods=['POST'])
@login_required
def link_problem(id):
    """
    Link an existing problem to this investigation.
    Expected form field:
    - problem_id: the ID of the problem to link
    """
    investigation = Investigation.query.get_or_404(id)

    try:
        problem_id = request.form.get('problem_id', type=int)
        problem = Problem.query.get_or_404(problem_id)

        # Add problem if not already linked
        if problem not in investigation.problems:
            investigation.problems.append(problem)
            db.session.commit()
            flash(f'Problem "{problem.title}" linked successfully.', 'success')
        else:
            flash(f'Problem "{problem.title}" is already linked.', 'info')

    except Exception as e:
        db.session.rollback()
        flash(f'Error linking problem: {str(e)}', 'danger')

    return redirect(url_for('investigations.detail', id=investigation.id))


# Route 8: Link an existing radar item to the investigation
@investigations_bp.route('/<int:id>/link-radar-item', methods=['POST'])
@login_required
def link_radar_item(id):
    """
    Link an existing radar item to this investigation.
    Expected form field:
    - radar_item_id: the ID of the radar item to link
    """
    investigation = Investigation.query.get_or_404(id)

    try:
        radar_item_id = request.form.get('radar_item_id', type=int)
        radar_item = RadarItem.query.get_or_404(radar_item_id)

        # Add radar item if not already linked
        if radar_item not in investigation.radar_items:
            investigation.radar_items.append(radar_item)
            db.session.commit()
            flash(f'Radar item "{radar_item.title}" linked successfully.', 'success')
        else:
            flash(f'Radar item "{radar_item.title}" is already linked.', 'info')

    except Exception as e:
        db.session.rollback()
        flash(f'Error linking radar item: {str(e)}', 'danger')

    return redirect(url_for('investigations.detail', id=investigation.id))

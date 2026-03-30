"""
Flask blueprint for RadarItem CRUD operations.

Radar items are nested under problems: /problems/<problem_id>/radar/...
An item must belong to at least one problem and can be shared across multiple.
"""

from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required
from datetime import datetime
from models import db, RadarItem, Problem, Comment, RADAR_CATEGORIES_DEFAULTS, MATURITY_LEVELS, RELEVANCE_LEVELS, RADAR_STATUSES

# Create the blueprint — will be registered with url_prefix="/problems/<int:problem_id>/radar"
radar_bp = Blueprint('radar', __name__, template_folder="../templates")


def _get_distinct_categories():
    """Return distinct categories from existing radar items for datalist suggestions."""
    rows = db.session.query(RadarItem.category).distinct().order_by(RadarItem.category).all()
    existing = [r[0] for r in rows if r[0]]
    # Merge with defaults, preserving order (existing first, then defaults not already present)
    seen = set(existing)
    for d in RADAR_CATEGORIES_DEFAULTS:
        if d not in seen:
            existing.append(d)
            seen.add(d)
    return existing


@radar_bp.route('/', methods=['GET'])
@login_required
def list(problem_id):
    """List radar items for a specific problem."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash('Problem not found.', 'error')
        return redirect(url_for('problems.list'))

    # Filter params
    status = request.args.get('status')
    category = request.args.get('category')
    maturity = request.args.get('maturity')
    relevance = request.args.get('relevance')

    items = problem.radar_items
    if status:
        items = [i for i in items if i.status == status]
    if category:
        items = [i for i in items if i.category == category]
    if maturity:
        items = [i for i in items if i.maturity == maturity]
    if relevance:
        items = [i for i in items if i.relevance == relevance]

    # Sort by date spotted descending
    items = sorted(items, key=lambda i: i.date_spotted or datetime.min.date(), reverse=True)

    return render_template(
        'radar/list.html',
        items=items,
        problem=problem,
        statuses=RADAR_STATUSES,
        categories=_get_distinct_categories(),
        maturity_levels=MATURITY_LEVELS,
        relevance_levels=RELEVANCE_LEVELS,
        current_status=status,
        current_category=category,
        current_maturity=maturity,
        current_relevance=relevance,
    )


@radar_bp.route('/new', methods=['GET'])
@login_required
def new(problem_id):
    """Render the form for creating a new radar item under a problem."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash('Problem not found.', 'error')
        return redirect(url_for('problems.list'))

    return render_template(
        'radar/form.html',
        item=None,
        problem=problem,
        statuses=RADAR_STATUSES,
        categories=_get_distinct_categories(),
        maturity_levels=MATURITY_LEVELS,
        relevance_levels=RELEVANCE_LEVELS,
    )


@radar_bp.route('/create', methods=['POST'])
@login_required
def create(problem_id):
    """Create a new radar item and link it to the parent problem."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash('Problem not found.', 'error')
        return redirect(url_for('problems.list'))

    try:
        name = request.form.get('name', '').strip()
        category = request.form.get('category', '').strip()
        summary = request.form.get('summary', '').strip()
        maturity = request.form.get('maturity', '').strip()
        relevance = request.form.get('relevance', '').strip()
        status = request.form.get('status', '').strip()

        if not all([name, category, summary, maturity, relevance, status]):
            flash('All required fields must be filled in.', 'error')
            return redirect(url_for('radar.new', problem_id=problem_id))

        date_spotted_str = request.form.get('date_spotted', '').strip()
        try:
            date_spotted = datetime.strptime(date_spotted_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format. Please use YYYY-MM-DD.', 'error')
            return redirect(url_for('radar.new', problem_id=problem_id))

        source_url = request.form.get('source_url', '').strip() or None
        notes = request.form.get('notes', '').strip() or None
        tags_str = request.form.get('tags', '').strip()
        tags = [tag.strip() for tag in tags_str.split(',') if tag.strip()] if tags_str else []

        new_item = RadarItem(
            name=name,
            category=category,
            summary=summary,
            maturity=maturity,
            relevance=relevance,
            status=status,
            date_spotted=date_spotted,
            source_url=source_url,
            notes=notes,
            tags=tags,
        )
        # Link to parent problem
        new_item.problems.append(problem)

        db.session.add(new_item)
        db.session.commit()

        flash(f'Radar item "{name}" created successfully.', 'success')
        return redirect(url_for('radar.detail', problem_id=problem_id, id=new_item.id))

    except Exception as e:
        db.session.rollback()
        flash(f'Error creating radar item: {str(e)}', 'error')
        return redirect(url_for('radar.new', problem_id=problem_id))


@radar_bp.route('/<int:id>', methods=['GET'])
@login_required
def detail(problem_id, id):
    """Display detail view of a radar item."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash('Problem not found.', 'error')
        return redirect(url_for('problems.list'))

    item = db.session.get(RadarItem, id)
    if not item:
        flash('Radar item not found.', 'error')
        return redirect(url_for('radar.list', problem_id=problem_id))

    comments = Comment.query.filter_by(
        entity_type='radar_item',
        entity_id=id
    ).order_by(Comment.created_at.desc()).all()

    return render_template(
        'radar/detail.html',
        item=item,
        problem=problem,
        comments=comments,
    )


@radar_bp.route('/<int:id>/edit', methods=['GET'])
@login_required
def edit(problem_id, id):
    """Render the form for editing an existing radar item."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash('Problem not found.', 'error')
        return redirect(url_for('problems.list'))

    item = db.session.get(RadarItem, id)
    if not item:
        flash('Radar item not found.', 'error')
        return redirect(url_for('radar.list', problem_id=problem_id))

    return render_template(
        'radar/form.html',
        item=item,
        problem=problem,
        statuses=RADAR_STATUSES,
        categories=_get_distinct_categories(),
        maturity_levels=MATURITY_LEVELS,
        relevance_levels=RELEVANCE_LEVELS,
    )


@radar_bp.route('/<int:id>/update', methods=['POST'])
@login_required
def update(problem_id, id):
    """Update an existing radar item."""
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash('Problem not found.', 'error')
        return redirect(url_for('problems.list'))

    item = db.session.get(RadarItem, id)
    if not item:
        flash('Radar item not found.', 'error')
        return redirect(url_for('radar.list', problem_id=problem_id))

    try:
        name = request.form.get('name', '').strip()
        category = request.form.get('category', '').strip()
        summary = request.form.get('summary', '').strip()
        maturity = request.form.get('maturity', '').strip()
        relevance = request.form.get('relevance', '').strip()
        status = request.form.get('status', '').strip()

        if not all([name, category, summary, maturity, relevance, status]):
            flash('All required fields must be filled in.', 'error')
            return redirect(url_for('radar.edit', problem_id=problem_id, id=id))

        date_spotted_str = request.form.get('date_spotted', '').strip()
        try:
            date_spotted = datetime.strptime(date_spotted_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format. Please use YYYY-MM-DD.', 'error')
            return redirect(url_for('radar.edit', problem_id=problem_id, id=id))

        source_url = request.form.get('source_url', '').strip() or None
        notes = request.form.get('notes', '').strip() or None
        tags_str = request.form.get('tags', '').strip()
        tags = [tag.strip() for tag in tags_str.split(',') if tag.strip()] if tags_str else []

        item.name = name
        item.category = category
        item.summary = summary
        item.maturity = maturity
        item.relevance = relevance
        item.status = status
        item.date_spotted = date_spotted
        item.source_url = source_url
        item.notes = notes
        item.tags = tags

        db.session.commit()

        flash(f'Radar item "{name}" updated successfully.', 'success')
        return redirect(url_for('radar.detail', problem_id=problem_id, id=id))

    except Exception as e:
        db.session.rollback()
        flash(f'Error updating radar item: {str(e)}', 'error')
        return redirect(url_for('radar.edit', problem_id=problem_id, id=id))

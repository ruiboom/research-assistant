"""
Dashboard blueprint.

Shows summary counts and recent activity across all four domains.
This is the landing page after login.
"""

from flask import Blueprint, render_template
from flask_login import login_required
from models import db, Problem, RadarItem, Investigation, Prototype, ScoutReport, ScoutFinding

dashboard_bp = Blueprint("dashboard", __name__, template_folder="../templates")


@dashboard_bp.route("/")
@login_required
def index():
    """Render the main dashboard with summary stats."""
    stats = {
        "problems": {
            "total": Problem.query.count(),
            "new": Problem.query.filter_by(status="new").count(),
            "investigating": Problem.query.filter_by(status="investigating").count(),
        },
        "radar": {
            "total": RadarItem.query.count(),
            "watching": RadarItem.query.filter_by(status="watching").count(),
            "evaluating": RadarItem.query.filter_by(status="evaluating").count(),
        },
        "investigations": {
            "total": Investigation.query.count(),
            "in_progress": Investigation.query.filter_by(status="in_progress").count(),
            "planned": Investigation.query.filter_by(status="planned").count(),
        },
        "prototypes": {
            "total": Prototype.query.count(),
            "active": Prototype.query.filter_by(stage="active_development").count(),
            "demo_ready": Prototype.query.filter_by(stage="demo_ready").count(),
        },
        "scout": {
            "total_reports": ScoutReport.query.filter_by(status="complete").count(),
            "total_findings": ScoutFinding.query.count(),
            "last_run": ScoutReport.query.filter_by(status="complete").order_by(
                ScoutReport.created_at.desc()
            ).first(),
        },
    }

    # Recent items for the activity feed
    recent_problems = Problem.query.order_by(Problem.created_at.desc()).limit(5).all()
    recent_investigations = Investigation.query.order_by(Investigation.created_at.desc()).limit(5).all()
    recent_prototypes = Prototype.query.order_by(Prototype.created_at.desc()).limit(5).all()

    return render_template(
        "dashboard.html",
        stats=stats,
        recent_problems=recent_problems,
        recent_investigations=recent_investigations,
        recent_prototypes=recent_prototypes,
    )

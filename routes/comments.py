"""
Comments blueprint.

Handles adding comments to any entity type (polymorphic).
Comments are always created in the context of a parent entity
and redirect back to that entity's detail page.
"""

from flask import Blueprint, request, redirect, flash, url_for
from flask_login import login_required, current_user
from models import db, Comment

comments_bp = Blueprint("comments", __name__)


@comments_bp.route("/add", methods=["POST"])
@login_required
def add():
    """
    Add a comment to any entity.

    Expects form fields: entity_type, entity_id, content.
    Redirects back to the parent entity's detail page.
    """
    entity_type = request.form.get("entity_type", "")
    entity_id = request.form.get("entity_id", type=int)
    content = request.form.get("content", "").strip()

    if not content:
        flash("Comment cannot be empty.", "error")
    else:
        comment = Comment(
            entity_type=entity_type,
            entity_id=entity_id,
            author=current_user.username,
            content=content,
        )
        db.session.add(comment)
        db.session.commit()
        flash("Comment added.", "success")

    # Map entity_type to the correct route for redirect
    route_map = {
        "problem": "problems.detail",
        "radar_item": "radar.detail",
        "investigation": "investigations.detail",
        "prototype": "prototypes.detail",
    }
    redirect_route = route_map.get(entity_type, "dashboard.index")
    return redirect(url_for(redirect_route, id=entity_id))

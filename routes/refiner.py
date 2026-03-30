"""
AI Refiner & Problem Space Mapper routes.

Provides JSON endpoints for refining problems and mapping problem spaces.
Called via fetch() from the problem detail page.
"""

from datetime import datetime
from flask import Blueprint, jsonify
from flask_login import login_required
from models import db, Problem
from services.ai_refiner import refine_problem, map_problem_space

refiner_bp = Blueprint("refiner", __name__, url_prefix="/problems")


@refiner_bp.route("/<int:id>/refine", methods=["POST"])
@login_required
def refine(id):
    """Run the AI refiner on a problem and save the result."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    if not problem.description or not problem.description.strip():
        return jsonify({"error": "Problem needs a description before refining."}), 400

    try:
        result = refine_problem(problem)
    except ValueError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": f"AI service error: {e}"}), 500

    problem.refined_description = result
    problem.refined_at = datetime.utcnow()
    db.session.commit()

    return jsonify({
        "refined_description": result,
        "refined_at": problem.refined_at.strftime("%Y-%m-%d %H:%M"),
    })


@refiner_bp.route("/<int:id>/refined")
@login_required
def get_refined(id):
    """Return the saved refined description."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    if not problem.refined_description:
        return jsonify({"refined_description": None, "refined_at": None})

    return jsonify({
        "refined_description": problem.refined_description,
        "refined_at": problem.refined_at.strftime("%Y-%m-%d %H:%M") if problem.refined_at else None,
    })


@refiner_bp.route("/<int:id>/map", methods=["POST"])
@login_required
def map_space(id):
    """Run the AI problem space mapper and save the result."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    if not problem.description or not problem.description.strip():
        return jsonify({"error": "Problem needs a description before mapping."}), 400

    try:
        result = map_problem_space(problem)
    except ValueError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": f"AI service error: {e}"}), 500

    problem.problem_space_map = result
    problem.mapped_at = datetime.utcnow()
    db.session.commit()

    return jsonify({
        "problem_space_map": result,
        "mapped_at": problem.mapped_at.strftime("%Y-%m-%d %H:%M"),
    })


@refiner_bp.route("/<int:id>/map", methods=["GET"])
@login_required
def get_map(id):
    """Return the saved problem space map."""
    problem = db.session.get(Problem, id)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404

    if not problem.problem_space_map:
        return jsonify({"problem_space_map": None, "mapped_at": None})

    return jsonify({
        "problem_space_map": problem.problem_space_map,
        "mapped_at": problem.mapped_at.strftime("%Y-%m-%d %H:%M") if problem.mapped_at else None,
    })

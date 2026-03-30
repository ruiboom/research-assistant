"""
Flask application factory.

Uses the factory pattern so we can create different app instances
for production vs testing (different configs, different databases).
"""

from flask import Flask
from flask_login import LoginManager
from models import db, User


login_manager = LoginManager()
login_manager.login_view = "auth.login"


@login_manager.user_loader
def load_user(user_id):
    """Flask-Login callback: load a user by their primary key."""
    return db.session.get(User, int(user_id))


def create_app(config_class="config.Config"):
    """
    Create and configure the Flask application.

    Args:
        config_class: Dotted path to the config class.
                      Use 'config.TestConfig' for testing.
    """
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialise extensions
    db.init_app(app)
    login_manager.init_app(app)

    # Register blueprints
    from auth import auth_bp
    app.register_blueprint(auth_bp, url_prefix="/auth")

    from routes.dashboard import dashboard_bp
    app.register_blueprint(dashboard_bp)

    from routes.problems import problems_bp
    app.register_blueprint(problems_bp, url_prefix="/problems")

    from routes.radar import radar_bp
    app.register_blueprint(radar_bp, url_prefix="/problems/<int:problem_id>/radar")

    from routes.investigations import investigations_bp
    app.register_blueprint(investigations_bp, url_prefix="/investigations")

    from routes.prototypes import prototypes_bp
    app.register_blueprint(prototypes_bp, url_prefix="/prototypes")

    from routes.comments import comments_bp
    app.register_blueprint(comments_bp, url_prefix="/comments")

    from routes.solver import solver_bp
    app.register_blueprint(solver_bp, url_prefix="/problems")

    from routes.scout import scout_bp
    app.register_blueprint(scout_bp, url_prefix="/problems/<int:problem_id>/scout")

    from routes.refiner import refiner_bp
    app.register_blueprint(refiner_bp)

    from routes.audio import audio_bp
    app.register_blueprint(audio_bp, url_prefix="/problems")

    # Create tables on first request (dev convenience)
    with app.app_context():
        db.create_all()

    return app


# ---------------------------------------------------------------------------
# Run directly: python app.py
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = create_app()
    app.run(debug=True, port=5000)

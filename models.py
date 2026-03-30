"""
SQLAlchemy models for the R&D Team Manager.

Four core entities connected by many-to-many relationships:
  Problem ←→ Investigation ←→ RadarItem
  Problem ←→ Prototype ←— Investigation

Plus a polymorphic Comment model that attaches to any entity.
Think of it as two funnels (problems + technologies) converging
into investigations, which feed prototypes.
"""

from datetime import date, datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


# ---------------------------------------------------------------------------
# Association (join) tables for many-to-many relationships
# ---------------------------------------------------------------------------

problem_investigations = db.Table(
    "problem_investigations",
    db.Column("problem_id", db.Integer, db.ForeignKey("problem.id"), primary_key=True),
    db.Column("investigation_id", db.Integer, db.ForeignKey("investigation.id"), primary_key=True),
)

radar_item_investigations = db.Table(
    "radar_item_investigations",
    db.Column("radar_item_id", db.Integer, db.ForeignKey("radar_item.id"), primary_key=True),
    db.Column("investigation_id", db.Integer, db.ForeignKey("investigation.id"), primary_key=True),
)

problem_prototypes = db.Table(
    "problem_prototypes",
    db.Column("problem_id", db.Integer, db.ForeignKey("problem.id"), primary_key=True),
    db.Column("prototype_id", db.Integer, db.ForeignKey("prototype.id"), primary_key=True),
)

problem_radar_items = db.Table(
    "problem_radar_items",
    db.Column("problem_id", db.Integer, db.ForeignKey("problem.id"), primary_key=True),
    db.Column("radar_item_id", db.Integer, db.ForeignKey("radar_item.id"), primary_key=True),
)

problem_scout_reports = db.Table(
    "problem_scout_reports",
    db.Column("problem_id", db.Integer, db.ForeignKey("problem.id"), primary_key=True),
    db.Column("scout_report_id", db.Integer, db.ForeignKey("scout_report.id"), primary_key=True),
)


# ---------------------------------------------------------------------------
# User — basic authentication
# ---------------------------------------------------------------------------

class User(UserMixin, db.Model):
    """Application user with password-hashed authentication."""

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False, default="")

    def set_password(self, password):
        """Hash and store the password. Never store plain text."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verify a candidate password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


# ---------------------------------------------------------------------------
# Problem — the demand side
# ---------------------------------------------------------------------------

# Category is now free-text; these defaults are kept for datalist suggestions only
PROBLEM_CATEGORIES_DEFAULTS = [
    "intent_recognition", "dialogue_management", "nlp_nlu",
    "integration", "compliance_risk", "performance",
    "ux_design", "testing_quality", "other",
]
IMPACT_LEVELS = ["high", "medium", "low"]
URGENCY_LEVELS = ["high", "medium", "low"]
PROBLEM_STATUSES = ["new", "triaged", "investigating", "prototyping", "closed"]
CLOSURE_REASONS = ["solved", "not_viable", "deferred", "duplicate", "out_of_scope"]


class Problem(db.Model):
    """
    A challenge, opportunity, or pain point flowing in from
    feature teams, stakeholders, or internal observation.
    """

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    source_name = db.Column(db.String(100), nullable=False)
    source_team = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    impact = db.Column(db.String(10), nullable=False)
    urgency = db.Column(db.String(10), nullable=False)
    priority_score = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="new")
    closure_reason = db.Column(db.String(20), nullable=True)
    tags = db.Column(db.JSON, nullable=True, default=list)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # AI analysis artefacts
    refined_description = db.Column(db.JSON, nullable=True)   # structured refinement from AI
    problem_space_map = db.Column(db.JSON, nullable=True)      # structured mindmap from AI
    refined_at = db.Column(db.DateTime, nullable=True)
    mapped_at = db.Column(db.DateTime, nullable=True)

    # Relationships (back-populated from Investigation and Prototype)
    investigations = db.relationship(
        "Investigation", secondary=problem_investigations, back_populates="problems"
    )
    prototypes = db.relationship(
        "Prototype", secondary=problem_prototypes, back_populates="problems"
    )
    radar_items = db.relationship(
        "RadarItem", secondary=problem_radar_items, back_populates="problems"
    )
    scout_reports = db.relationship(
        "ScoutReport", secondary=problem_scout_reports, back_populates="problems"
    )

    def __repr__(self):
        return f"<Problem {self.id}: {self.title[:40]}>"


# ---------------------------------------------------------------------------
# RadarItem — the supply side
# ---------------------------------------------------------------------------

# Category is now free-text; these defaults are kept for datalist suggestions only
RADAR_CATEGORIES_DEFAULTS = ["model", "framework", "technique", "pattern", "tool", "dataset"]
MATURITY_LEVELS = ["emerging", "maturing", "established"]
RELEVANCE_LEVELS = ["high", "medium", "low"]
RADAR_STATUSES = ["watching", "evaluating", "adopted", "archived"]


class RadarItem(db.Model):
    """
    A technology, pattern, model, or technique the team is tracking.
    Think of this as the team's technology radar.
    """

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    summary = db.Column(db.Text, nullable=False)
    maturity = db.Column(db.String(20), nullable=False)
    relevance = db.Column(db.String(10), nullable=False)
    source_url = db.Column(db.String(500), nullable=True)
    date_spotted = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="watching")
    notes = db.Column(db.Text, nullable=True)
    tags = db.Column(db.JSON, nullable=True, default=list)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    investigations = db.relationship(
        "Investigation", secondary=radar_item_investigations, back_populates="radar_items"
    )
    problems = db.relationship(
        "Problem", secondary=problem_radar_items, back_populates="radar_items"
    )

    def __repr__(self):
        return f"<RadarItem {self.id}: {self.name}>"


# ---------------------------------------------------------------------------
# Investigation — the lab notebook
# ---------------------------------------------------------------------------

INVESTIGATION_STATUSES = ["planned", "in_progress", "blocked", "complete"]
RECOMMENDATIONS = ["pursue_prototype", "park", "abandon", "needs_more_research"]
EFFORT_ESTIMATES = ["hours", "days", "weeks"]


class Investigation(db.Model):
    """
    Connects problems and/or radar items to a hypothesis,
    an experiment, and findings. This is where research happens.
    """

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    hypothesis = db.Column(db.Text, nullable=False)
    approach = db.Column(db.Text, nullable=False)
    findings = db.Column(db.Text, nullable=True)
    recommendation = db.Column(db.String(30), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="planned")
    owner = db.Column(db.String(100), nullable=False)
    start_date = db.Column(db.Date, nullable=True)
    end_date = db.Column(db.Date, nullable=True)
    effort_estimate = db.Column(db.String(10), nullable=True)
    artifacts = db.Column(db.JSON, nullable=True, default=list)
    tags = db.Column(db.JSON, nullable=True, default=list)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Many-to-many relationships
    problems = db.relationship(
        "Problem", secondary=problem_investigations, back_populates="investigations"
    )
    radar_items = db.relationship(
        "RadarItem", secondary=radar_item_investigations, back_populates="investigations"
    )

    # One-to-many: an investigation can spawn multiple prototypes
    prototypes = db.relationship("Prototype", back_populates="investigation")

    def __repr__(self):
        return f"<Investigation {self.id}: {self.title[:40]}>"


# ---------------------------------------------------------------------------
# Prototype — where building happens
# ---------------------------------------------------------------------------

PROTOTYPE_STAGES = ["scoping", "active_development", "demo_ready", "handed_off", "on_hold", "retired"]
HANDOFF_STATUSES = ["not_started", "in_progress", "complete"]


class DecisionEntry:
    """Schema reference for prototype decision log entries (stored as JSON)."""
    # Not a DB model — just documents the expected shape:
    # { "date": str, "decision": str, "rationale": str, "made_by": str }
    pass


class Prototype(db.Model):
    """
    A tangible artifact demonstrating a potential solution,
    intended for handoff to a feature or component team.
    """

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    stage = db.Column(db.String(30), nullable=False, default="scoping")
    owner = db.Column(db.String(100), nullable=False)
    target_team = db.Column(db.String(100), nullable=False)
    acceptance_criteria = db.Column(db.Text, nullable=True)
    start_date = db.Column(db.Date, nullable=True)
    demo_url = db.Column(db.String(500), nullable=True)
    repo_url = db.Column(db.String(500), nullable=True)
    tech_stack = db.Column(db.JSON, nullable=True, default=list)
    handoff_status = db.Column(db.String(20), nullable=False, default="not_started")
    decision_log = db.Column(db.JSON, nullable=True, default=list)
    tags = db.Column(db.JSON, nullable=True, default=list)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Foreign key to the spawning investigation (optional)
    investigation_id = db.Column(db.Integer, db.ForeignKey("investigation.id"), nullable=True)
    investigation = db.relationship("Investigation", back_populates="prototypes")

    # Many-to-many with problems
    problems = db.relationship(
        "Problem", secondary=problem_prototypes, back_populates="prototypes"
    )

    def __repr__(self):
        return f"<Prototype {self.id}: {self.name}>"


# ---------------------------------------------------------------------------
# Comment — polymorphic activity log
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# ScoutReport & ScoutFinding — AI-powered technology scouting
# ---------------------------------------------------------------------------

SCOUT_STATUSES = ["running", "complete", "failed"]


class ScoutReport(db.Model):
    """
    A stored report from an AI scout run that searched for recent
    developments in AI models, libraries, techniques, and patterns.
    """

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    summary = db.Column(db.Text, nullable=False)
    search_query = db.Column(db.Text, nullable=False)
    raw_response = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="complete")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    findings = db.relationship(
        "ScoutFinding", back_populates="report", cascade="all, delete-orphan",
        order_by="ScoutFinding.relevance"
    )
    problems = db.relationship(
        "Problem", secondary=problem_scout_reports, back_populates="scout_reports"
    )

    def __repr__(self):
        return f"<ScoutReport {self.id}: {self.title[:40]}>"


class ScoutFinding(db.Model):
    """
    A single technology, model, or technique discovered during a scout run.
    Can be promoted to a RadarItem with one click.
    """

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("scout_report.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    source_url = db.Column(db.String(500), nullable=True)
    source_title = db.Column(db.String(300), nullable=True)
    relevance = db.Column(db.String(10), nullable=False, default="medium")
    maturity_estimate = db.Column(db.String(20), nullable=False, default="emerging")
    tags = db.Column(db.JSON, nullable=True, default=list)
    radar_item_id = db.Column(db.Integer, db.ForeignKey("radar_item.id"), nullable=True)

    report = db.relationship("ScoutReport", back_populates="findings")
    radar_item = db.relationship("RadarItem")

    def __repr__(self):
        return f"<ScoutFinding {self.id}: {self.title[:40]}>"


# ---------------------------------------------------------------------------
# Comment — polymorphic activity log
# ---------------------------------------------------------------------------

class SolverRun(db.Model):
    """
    Persists AI Problem Solver output so results survive navigation
    and previous generations are kept as history.
    """

    id = db.Column(db.Integer, primary_key=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("problem.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    label = db.Column(db.String(200), nullable=True)  # user-editable label
    approaches = db.Column(db.JSON, nullable=False, default=list)
    tasks = db.Column(db.JSON, nullable=True, default=dict)  # {"0": [tasks], "1": [tasks]}
    upvotes = db.Column(db.Integer, nullable=False, default=0)
    scout_report_ids = db.Column(db.JSON, nullable=True, default=list)  # which reports were used
    additional_info = db.Column(db.Text, nullable=True)  # user guidance: areas to focus/avoid
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    problem = db.relationship("Problem", backref="solver_runs")

    def __repr__(self):
        return f"<SolverRun {self.id} for Problem {self.problem_id}>"


ENTITY_TYPES = ["problem", "radar_item", "investigation", "prototype"]


class Comment(db.Model):
    """
    A polymorphic comment that can be attached to any core entity.
    Uses entity_type + entity_id rather than separate FKs per table.
    """

    id = db.Column(db.Integer, primary_key=True)
    entity_type = db.Column(db.String(20), nullable=False)
    entity_id = db.Column(db.Integer, nullable=False)
    author = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def __repr__(self):
        return f"<Comment {self.id} on {self.entity_type}:{self.entity_id}>"

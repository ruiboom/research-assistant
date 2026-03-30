"""
Tests for SQLAlchemy models.

TDD: These tests define the expected behaviour of every model
before any implementation code is written.
"""

import pytest
from datetime import date
from models import (
    db, User, Problem, RadarItem, Investigation, Prototype,
    Comment, DecisionEntry,
    # Join tables
    problem_investigations, radar_item_investigations, problem_prototypes,
)


# ---------------------------------------------------------------------------
# User model
# ---------------------------------------------------------------------------

class TestUser:
    def test_create_user(self, app):
        """Users can be created with a username and hashed password."""
        with app.app_context():
            user = User(username="alice")
            user.set_password("secret")
            db.session.add(user)
            db.session.commit()

            assert user.id is not None
            assert user.username == "alice"
            # Password should be hashed, not stored in plain text
            assert user.password_hash != "secret"

    def test_check_password(self, app):
        """Password verification works correctly."""
        with app.app_context():
            user = User(username="bob")
            user.set_password("correct-horse")
            assert user.check_password("correct-horse") is True
            assert user.check_password("wrong-password") is False


# ---------------------------------------------------------------------------
# Problem model
# ---------------------------------------------------------------------------

class TestProblem:
    def test_create_problem(self, app):
        """Problems can be created with required fields."""
        with app.app_context():
            p = Problem(
                title="Intent misclassification on balance queries",
                description="Customers asking about balance are routed to transfers",
                source_name="Jane Smith",
                source_team="Payments Team",
                category="intent_recognition",
                impact="high",
                urgency="medium",
            )
            db.session.add(p)
            db.session.commit()

            assert p.id is not None
            assert p.status == "new"  # default status
            assert p.created_at is not None

    def test_problem_priority_score(self, app):
        """Priority score can be set and queried."""
        with app.app_context():
            p = Problem(
                title="Test problem",
                description="Desc",
                source_name="Tester",
                source_team="Team A",
                category="other",
                impact="low",
                urgency="low",
                priority_score=42,
            )
            db.session.add(p)
            db.session.commit()

            fetched = db.session.get(Problem, p.id)
            assert fetched.priority_score == 42

    def test_problem_tags(self, app):
        """Tags are stored as a JSON list."""
        with app.app_context():
            p = Problem(
                title="Tagged problem",
                description="Desc",
                source_name="Tester",
                source_team="Team A",
                category="other",
                impact="low",
                urgency="low",
                tags=["payments", "urgent"],
            )
            db.session.add(p)
            db.session.commit()

            fetched = db.session.get(Problem, p.id)
            assert fetched.tags == ["payments", "urgent"]

    def test_problem_closure_reason(self, app):
        """Closed problems should have a closure reason."""
        with app.app_context():
            p = Problem(
                title="Closed problem",
                description="Desc",
                source_name="Tester",
                source_team="Team A",
                category="other",
                impact="low",
                urgency="low",
                status="closed",
                closure_reason="not_viable",
            )
            db.session.add(p)
            db.session.commit()

            fetched = db.session.get(Problem, p.id)
            assert fetched.closure_reason == "not_viable"


# ---------------------------------------------------------------------------
# RadarItem model
# ---------------------------------------------------------------------------

class TestRadarItem:
    def test_create_radar_item(self, app):
        """Radar items can be created with required fields."""
        with app.app_context():
            r = RadarItem(
                name="Claude 4 Opus",
                category="model",
                summary="Next-generation reasoning model from Anthropic",
                maturity="emerging",
                relevance="high",
                date_spotted=date(2026, 3, 1),
            )
            db.session.add(r)
            db.session.commit()

            assert r.id is not None
            assert r.status == "watching"  # default status

    def test_radar_item_source_url(self, app):
        """Source URL is optional but stored when provided."""
        with app.app_context():
            r = RadarItem(
                name="LangGraph",
                category="framework",
                summary="Graph-based agent orchestration",
                maturity="maturing",
                relevance="medium",
                date_spotted=date(2026, 2, 15),
                source_url="https://github.com/langchain-ai/langgraph",
            )
            db.session.add(r)
            db.session.commit()

            assert r.source_url == "https://github.com/langchain-ai/langgraph"


# ---------------------------------------------------------------------------
# Investigation model
# ---------------------------------------------------------------------------

class TestInvestigation:
    def test_create_investigation(self, app):
        """Investigations can be created with hypothesis and approach."""
        with app.app_context():
            inv = Investigation(
                title="RAG vs fine-tuning for FAQ accuracy",
                hypothesis="RAG will outperform fine-tuning for our FAQ use case",
                approach="Compare accuracy on 200 sample questions",
                owner="Alice",
            )
            db.session.add(inv)
            db.session.commit()

            assert inv.id is not None
            assert inv.status == "planned"  # default

    def test_investigation_artifacts(self, app):
        """Artifacts are stored as a JSON list of objects."""
        with app.app_context():
            inv = Investigation(
                title="Test investigation",
                hypothesis="Test hypothesis",
                approach="Test approach",
                owner="Bob",
                artifacts=[
                    {"label": "Jupyter notebook", "url": "http://example.com/nb", "type": "notebook"},
                    {"label": "Results doc", "url": "http://example.com/doc", "type": "document"},
                ],
            )
            db.session.add(inv)
            db.session.commit()

            fetched = db.session.get(Investigation, inv.id)
            assert len(fetched.artifacts) == 2
            assert fetched.artifacts[0]["type"] == "notebook"

    def test_investigation_linked_to_problems(self, app):
        """Investigations have a many-to-many relationship with problems."""
        with app.app_context():
            p1 = Problem(title="P1", description="D", source_name="S",
                         source_team="T", category="other", impact="low", urgency="low")
            p2 = Problem(title="P2", description="D", source_name="S",
                         source_team="T", category="other", impact="low", urgency="low")
            inv = Investigation(title="Inv", hypothesis="H", approach="A", owner="O")
            inv.problems.append(p1)
            inv.problems.append(p2)
            db.session.add(inv)
            db.session.commit()

            fetched = db.session.get(Investigation, inv.id)
            assert len(fetched.problems) == 2

    def test_investigation_linked_to_radar_items(self, app):
        """Investigations have a many-to-many relationship with radar items."""
        with app.app_context():
            r = RadarItem(name="Tech", category="tool", summary="S",
                          maturity="emerging", relevance="high",
                          date_spotted=date(2026, 1, 1))
            inv = Investigation(title="Inv", hypothesis="H", approach="A", owner="O")
            inv.radar_items.append(r)
            db.session.add(inv)
            db.session.commit()

            fetched = db.session.get(Investigation, inv.id)
            assert len(fetched.radar_items) == 1
            assert fetched.radar_items[0].name == "Tech"


# ---------------------------------------------------------------------------
# Prototype model
# ---------------------------------------------------------------------------

class TestPrototype:
    def test_create_prototype(self, app):
        """Prototypes can be created with required fields."""
        with app.app_context():
            proto = Prototype(
                name="FAQ Bot v2 Prototype",
                description="RAG-powered FAQ bot with bank product knowledge",
                owner="Charlie",
                target_team="Self-Service Team",
            )
            db.session.add(proto)
            db.session.commit()

            assert proto.id is not None
            assert proto.stage == "scoping"  # default
            assert proto.handoff_status == "not_started"  # default

    def test_prototype_linked_to_investigation(self, app):
        """A prototype can be linked to the investigation that spawned it."""
        with app.app_context():
            inv = Investigation(title="Inv", hypothesis="H", approach="A", owner="O")
            db.session.add(inv)
            db.session.commit()

            proto = Prototype(
                name="Proto", description="D", owner="O",
                target_team="Team", investigation_id=inv.id,
            )
            db.session.add(proto)
            db.session.commit()

            assert proto.investigation.title == "Inv"

    def test_prototype_linked_to_problems(self, app):
        """Prototypes have a many-to-many relationship with problems."""
        with app.app_context():
            p = Problem(title="P", description="D", source_name="S",
                        source_team="T", category="other", impact="low", urgency="low")
            proto = Prototype(name="Proto", description="D", owner="O", target_team="T")
            proto.problems.append(p)
            db.session.add(proto)
            db.session.commit()

            fetched = db.session.get(Prototype, proto.id)
            assert len(fetched.problems) == 1

    def test_prototype_decision_log(self, app):
        """Decision log entries are stored as JSON."""
        with app.app_context():
            proto = Prototype(
                name="Proto", description="D", owner="O", target_team="T",
                decision_log=[
                    {"date": "2026-03-01", "decision": "Use Flask", "rationale": "Minimal deps", "made_by": "Team"},
                ],
            )
            db.session.add(proto)
            db.session.commit()

            fetched = db.session.get(Prototype, proto.id)
            assert len(fetched.decision_log) == 1
            assert fetched.decision_log[0]["decision"] == "Use Flask"

    def test_prototype_tech_stack(self, app):
        """Tech stack is stored as a JSON list."""
        with app.app_context():
            proto = Prototype(
                name="Proto", description="D", owner="O", target_team="T",
                tech_stack=["Python", "Flask", "SQLite"],
            )
            db.session.add(proto)
            db.session.commit()

            fetched = db.session.get(Prototype, proto.id)
            assert fetched.tech_stack == ["Python", "Flask", "SQLite"]


# ---------------------------------------------------------------------------
# Comment model (polymorphic)
# ---------------------------------------------------------------------------

class TestComment:
    def test_create_comment_on_problem(self, app):
        """Comments can be attached to a problem."""
        with app.app_context():
            p = Problem(title="P", description="D", source_name="S",
                        source_team="T", category="other", impact="low", urgency="low")
            db.session.add(p)
            db.session.commit()

            c = Comment(
                entity_type="problem",
                entity_id=p.id,
                author="Alice",
                content="This looks like a duplicate of #12",
            )
            db.session.add(c)
            db.session.commit()

            assert c.id is not None
            assert c.created_at is not None

    def test_create_comment_on_investigation(self, app):
        """Comments can be attached to an investigation."""
        with app.app_context():
            inv = Investigation(title="Inv", hypothesis="H", approach="A", owner="O")
            db.session.add(inv)
            db.session.commit()

            c = Comment(
                entity_type="investigation",
                entity_id=inv.id,
                author="Bob",
                content="Initial results look promising",
            )
            db.session.add(c)
            db.session.commit()

            assert c.entity_type == "investigation"

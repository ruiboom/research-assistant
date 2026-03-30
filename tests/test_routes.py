"""
Tests for CRUD routes across all four entities.

Uses the auth_client fixture for authenticated requests.
"""

import pytest
from models import db, Problem, RadarItem, Investigation, Prototype, Comment
from datetime import date


# ---------------------------------------------------------------------------
# Problem routes
# ---------------------------------------------------------------------------

class TestProblemRoutes:
    def test_list_problems(self, auth_client):
        """GET /problems/ returns 200."""
        resp = auth_client.get("/problems/")
        assert resp.status_code == 200

    def test_create_problem(self, app, auth_client):
        """POST /problems/create adds a problem to the database."""
        resp = auth_client.post("/problems/create", data={
            "title": "Test Problem",
            "description": "A test problem",
            "source_name": "Tester",
            "source_team": "Test Team",
            "category": "other",
            "impact": "high",
            "urgency": "medium",
            "priority_score": "75",
            "status": "new",
            "tags": "test, tdd",
        }, follow_redirects=True)
        assert resp.status_code == 200

        with app.app_context():
            p = Problem.query.filter_by(title="Test Problem").first()
            assert p is not None
            assert p.impact == "high"
            assert p.tags == ["test", "tdd"]

    def test_problem_detail(self, app, auth_client):
        """GET /problems/<id> shows problem details."""
        with app.app_context():
            p = Problem(title="Detail Test", description="D", source_name="S",
                        source_team="T", category="other", impact="low", urgency="low")
            db.session.add(p)
            db.session.commit()
            pid = p.id

        resp = auth_client.get(f"/problems/{pid}")
        assert resp.status_code == 200
        assert b"Detail Test" in resp.data

    def test_update_problem(self, app, auth_client):
        """POST /problems/<id>/update modifies the problem."""
        with app.app_context():
            p = Problem(title="Old Title", description="D", source_name="S",
                        source_team="T", category="other", impact="low", urgency="low")
            db.session.add(p)
            db.session.commit()
            pid = p.id

        resp = auth_client.post(f"/problems/{pid}/update", data={
            "title": "New Title",
            "description": "D",
            "source_name": "S",
            "source_team": "T",
            "category": "other",
            "impact": "high",
            "urgency": "high",
            "status": "triaged",
            "tags": "",
        }, follow_redirects=True)
        assert resp.status_code == 200

        with app.app_context():
            p = db.session.get(Problem, pid)
            assert p.title == "New Title"
            assert p.impact == "high"


# ---------------------------------------------------------------------------
# Radar routes
# ---------------------------------------------------------------------------

class TestRadarRoutes:
    def _create_problem(self, app):
        """Helper to create a problem for nesting radar items under."""
        with app.app_context():
            p = Problem(title="Radar Parent", description="D", source_name="S",
                        source_team="T", category="other", impact="low", urgency="low")
            db.session.add(p)
            db.session.commit()
            return p.id

    def test_list_radar(self, app, auth_client):
        """GET /problems/<pid>/radar/ returns 200."""
        pid = self._create_problem(app)
        resp = auth_client.get(f"/problems/{pid}/radar/")
        assert resp.status_code == 200

    def test_create_radar_item(self, app, auth_client):
        """POST /problems/<pid>/radar/create adds a radar item."""
        pid = self._create_problem(app)
        resp = auth_client.post(f"/problems/{pid}/radar/create", data={
            "name": "Test Tech",
            "category": "tool",
            "summary": "A test technology",
            "maturity": "emerging",
            "relevance": "high",
            "date_spotted": "2026-03-01",
            "status": "watching",
            "tags": "",
        }, follow_redirects=True)
        assert resp.status_code == 200

        with app.app_context():
            r = RadarItem.query.filter_by(name="Test Tech").first()
            assert r is not None
            assert r.maturity == "emerging"
            assert len(r.problems) == 1

    def test_radar_detail(self, app, auth_client):
        """GET /problems/<pid>/radar/<id> shows radar item details."""
        pid = self._create_problem(app)
        with app.app_context():
            p = db.session.get(Problem, pid)
            r = RadarItem(name="Detail Tech", category="model", summary="S",
                          maturity="emerging", relevance="high",
                          date_spotted=date(2026, 3, 1))
            r.problems.append(p)
            db.session.add(r)
            db.session.commit()
            rid = r.id

        resp = auth_client.get(f"/problems/{pid}/radar/{rid}")
        assert resp.status_code == 200
        assert b"Detail Tech" in resp.data


# ---------------------------------------------------------------------------
# Investigation routes
# ---------------------------------------------------------------------------

class TestInvestigationRoutes:
    def test_list_investigations(self, auth_client):
        """GET /investigations/ returns 200."""
        resp = auth_client.get("/investigations/")
        assert resp.status_code == 200

    def test_create_investigation(self, app, auth_client):
        """POST /investigations/create adds an investigation."""
        resp = auth_client.post("/investigations/create", data={
            "title": "Test Investigation",
            "hypothesis": "Testing works",
            "approach": "Write tests first",
            "owner": "Tester",
            "status": "planned",
            "tags": "",
        }, follow_redirects=True)
        assert resp.status_code == 200

        with app.app_context():
            inv = Investigation.query.filter_by(title="Test Investigation").first()
            assert inv is not None
            assert inv.owner == "Tester"

    def test_investigation_detail(self, app, auth_client):
        """GET /investigations/<id> shows investigation details."""
        with app.app_context():
            inv = Investigation(title="Detail Inv", hypothesis="H",
                                approach="A", owner="O")
            db.session.add(inv)
            db.session.commit()
            iid = inv.id

        resp = auth_client.get(f"/investigations/{iid}")
        assert resp.status_code == 200
        assert b"Detail Inv" in resp.data


# ---------------------------------------------------------------------------
# Prototype routes
# ---------------------------------------------------------------------------

class TestPrototypeRoutes:
    def test_list_prototypes(self, auth_client):
        """GET /prototypes/ returns 200."""
        resp = auth_client.get("/prototypes/")
        assert resp.status_code == 200

    def test_create_prototype(self, app, auth_client):
        """POST /prototypes/create adds a prototype."""
        resp = auth_client.post("/prototypes/create", data={
            "name": "Test Proto",
            "description": "A test prototype",
            "owner": "Builder",
            "target_team": "Feature Team",
            "stage": "scoping",
            "handoff_status": "not_started",
            "tech_stack": "Python, Flask",
            "tags": "",
        }, follow_redirects=True)
        assert resp.status_code == 200

        with app.app_context():
            proto = Prototype.query.filter_by(name="Test Proto").first()
            assert proto is not None
            assert proto.tech_stack == ["Python", "Flask"]

    def test_prototype_detail(self, app, auth_client):
        """GET /prototypes/<id> shows prototype details."""
        with app.app_context():
            proto = Prototype(name="Detail Proto", description="D",
                              owner="O", target_team="T")
            db.session.add(proto)
            db.session.commit()
            pid = proto.id

        resp = auth_client.get(f"/prototypes/{pid}")
        assert resp.status_code == 200
        assert b"Detail Proto" in resp.data


# ---------------------------------------------------------------------------
# Comment routes
# ---------------------------------------------------------------------------

class TestCommentRoutes:
    def test_add_comment_to_problem(self, app, auth_client):
        """POST /comments/add creates a comment on a problem."""
        with app.app_context():
            p = Problem(title="P", description="D", source_name="S",
                        source_team="T", category="other", impact="low", urgency="low")
            db.session.add(p)
            db.session.commit()
            pid = p.id

        resp = auth_client.post("/comments/add", data={
            "entity_type": "problem",
            "entity_id": pid,
            "content": "This is a test comment",
        }, follow_redirects=True)
        assert resp.status_code == 200

        with app.app_context():
            comments = Comment.query.filter_by(entity_type="problem", entity_id=pid).all()
            assert len(comments) == 1
            assert comments[0].content == "This is a test comment"

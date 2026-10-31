from __future__ import annotations

from datetime import timedelta
import importlib
from pathlib import Path
import sys
import types

from flask import session


REPO_ROOT = Path(__file__).resolve().parents[1]


def portal_module():
    if "psycopg2" not in sys.modules:
        sys.modules["psycopg2"] = types.SimpleNamespace(
            connect=lambda **_: (_ for _ in ()).throw(AssertionError("database was not stubbed"))
        )
    return importlib.import_module("app.app")


class CancellationCursor:
    def __init__(self):
        self.calls = []
        self.closed = False

    def execute(self, query, params=None):
        self.calls.append((query, params))

    def fetchone(self):
        return ("PENDING",)

    def close(self):
        self.closed = True


class CancellationConnection:
    def __init__(self):
        self.cursor_instance = CancellationCursor()
        self.committed = False
        self.closed = False

    def cursor(self):
        return self.cursor_instance

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


def test_pending_application_can_be_cancelled_by_its_logged_in_citizen(monkeypatch):
    """A citizen should be able to correct a pending mistake without staff deletion."""
    portal = portal_module()
    conn = CancellationConnection()
    monkeypatch.setattr(portal, "get_db", lambda: conn)

    with portal.app.test_request_context("/application/41/cancel", method="POST"):
        session["logged_in"] = True
        session["portal_mobile"] = "9876543210"
        response = portal.cancel_application(41)

    assert response.status_code == 302
    assert response.location.endswith("/status")
    lookup_query, lookup_params = conn.cursor_instance.calls[0]
    update_query, update_params = conn.cursor_instance.calls[1]
    assert "WHERE id = %s AND mobile = %s" in lookup_query
    assert lookup_params == (41, "9876543210")
    assert "status = 'CANCELLED'" in update_query
    assert update_params[1:] == (41, "9876543210")
    assert conn.committed
    assert conn.closed


def test_form_allows_a_slower_mobile_journey_with_back_navigation():
    """Citizens must be able to revisit saved steps without restarting the form."""
    portal = portal_module()
    assert portal.app.permanent_session_lifetime >= timedelta(minutes=30)

    base = (REPO_ROOT / "app" / "templates" / "base.html").read_text(encoding="utf-8")
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in base

    expected_back_links = {
        "form_step2.html": "url_for('form_step', step=1)",
        "form_step3.html": "url_for('form_step', step=2)",
        "upload.html": "url_for('form_step', step=3)",
        "declaration.html": "url_for('upload')",
    }
    for filename, back_link in expected_back_links.items():
        template = (REPO_ROOT / "app" / "templates" / filename).read_text(encoding="utf-8")
        assert back_link in template

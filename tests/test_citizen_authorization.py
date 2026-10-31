from __future__ import annotations

import importlib
from pathlib import Path
import sys
import types

import pytest
from flask import session
from werkzeug.exceptions import Forbidden


def portal_module():
    if "psycopg2" not in sys.modules:
        sys.modules["psycopg2"] = types.SimpleNamespace(
            connect=lambda **_: (_ for _ in ()).throw(AssertionError("database was not stubbed"))
        )
    return importlib.import_module("app.app")


class Cursor:
    def __init__(self, row=None):
        self.calls = []
        self.row = row
        self.closed = False

    def execute(self, query, params=None):
        self.calls.append((query, params))

    def fetchone(self):
        return self.row

    def close(self):
        self.closed = True


class Connection:
    def __init__(self, row=None):
        self.cursor_instance = Cursor(row)
        self.committed = False
        self.closed = False

    def cursor(self):
        return self.cursor_instance

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


def test_citizen_status_view_is_scoped_to_the_logged_in_mobile(monkeypatch):
    portal = portal_module()
    application = (
        "SSP260001", "Citizen A", "9876543210", "1950-01-01", "Village", "Sonari",
        "1234567890", "TEST0001", "PENDING", "2026-01-01", None,
    )
    conn = Connection(application)
    monkeypatch.setattr(portal, "get_db", lambda: conn)

    with portal.app.test_request_context("/application/7"):
        session["logged_in"] = True
        session["portal_mobile"] = "9876543210"
        portal.view_application(7)

    query, params = conn.cursor_instance.calls[0]
    assert "WHERE id = %s AND mobile = %s" in query
    assert params == (7, "9876543210")


def test_acknowledgment_pdf_requires_a_logged_in_owner(monkeypatch, tmp_path):
    portal = portal_module()
    ack_dir = tmp_path / "ack"
    ack_dir.mkdir()
    (ack_dir / "7.pdf").write_bytes(b"%PDF-1.4\n")
    monkeypatch.setattr(portal, "UPLOAD_DIR", str(tmp_path))

    with portal.app.test_request_context("/ack/7.pdf"):
        with pytest.raises(Forbidden):
            portal.ack_pdf(7)


def test_citizen_cannot_approve_an_application(monkeypatch):
    portal = portal_module()
    conn = Connection()
    monkeypatch.setattr(portal, "get_db", lambda: conn)

    with portal.app.test_request_context("/admin/approve/7", method="POST"):
        session["logged_in"] = True
        with pytest.raises(Forbidden):
            portal.admin_approve(7)

    assert conn.cursor_instance.calls == []


def test_password_reset_uses_a_bound_parameter_for_the_mobile(monkeypatch):
    portal = portal_module()
    conn = Connection(row=None)
    monkeypatch.setattr(portal, "get_db", lambda: conn)
    attack_value = "' OR '1'='1"

    with portal.app.test_request_context("/status/reset", method="POST", data={"mobile": attack_value}):
        portal.reset_password()

    query, params = conn.cursor_instance.calls[0]
    assert query == "SELECT mobile FROM portal_users WHERE mobile = %s"
    assert params == (attack_value,)


def test_sms_gateway_denies_the_public_console_and_other_peoples_messages():
    portal = portal_module()

    with portal.app.test_request_context("/__gateway/"):
        with pytest.raises(Forbidden):
            portal.gateway_proxy("")

    with portal.app.test_request_context("/__gateway/api/messages?to=9000000000"):
        session["apply_mobile"] = "9876543210"
        with pytest.raises(Forbidden):
            portal.gateway_proxy("api/messages")

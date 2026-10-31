from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types

from flask import render_template


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "app" / "scripts" / "deemed_approval.py"
APP_CONFIG_PATH = REPO_ROOT / "app" / "config" / "app.ini"


def install_database_driver_stub():
    """Allow the unit tests to run without a local PostgreSQL client library."""
    if "psycopg2" not in sys.modules:
        sys.modules["psycopg2"] = types.SimpleNamespace(
            connect=lambda **_: (_ for _ in ()).throw(AssertionError("database was not stubbed"))
        )


def load_deemed_approval_module():
    """Load the scheduled job exactly as cron does."""
    install_database_driver_stub()
    spec = importlib.util.spec_from_file_location("deemed_approval_under_test", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeCursor:
    def __init__(self):
        self.calls = []
        self.closed = False

    def execute(self, query, params=None):
        self.calls.append((query, params))

    def fetchall(self):
        return [("SSP260001", "9876543210")]

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self):
        self.cursor_instance = FakeCursor()
        self.committed = False
        self.closed = False

    def cursor(self):
        return self.cursor_instance

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


def test_nightly_rtps_job_uses_deployed_config_and_approves_only_pending_files(monkeypatch):
    """Cron must start with app.ini and process only legally overdue pending files."""
    job = load_deemed_approval_module()
    conn = FakeConnection()
    sent = []

    monkeypatch.setattr(job.psycopg2, "connect", lambda **_: conn)
    monkeypatch.setattr(job.requests, "post", lambda url, json, timeout: sent.append((url, json, timeout)))

    job.main()

    query, params = conn.cursor_instance.calls[0]
    assert Path(job.CONFIG_PATH).resolve() == APP_CONFIG_PATH.resolve()
    assert "status = 'PENDING'" in query
    assert "DEEMED_APPROVED" in query
    assert params[0] == params[1] + job.timedelta(days=job.SLA_DAYS)
    assert conn.committed
    assert conn.closed
    assert sent == [
        (
            job.SMS_GATEWAY_URL + "/api/send",
            {
                "to": "9876543210",
                "text": "Sewa Setu: your pension application SSP260001 stands approved "
                "under the RTPS Act.",
            },
            5,
        )
    ]


def test_citizen_sees_deemed_approval_as_an_rtps_decision():
    """A statutory approval must not be presented as an unexplained internal code."""
    install_database_driver_stub()
    from app.app import app

    application = (
        "SSP260001",
        "Test Citizen",
        "9876543210",
        "1950-01-01",
        "Sonapur",
        "Sonari",
        "1234567890",
        "TEST0001",
        "DEEMED_APPROVED",
        "2026-01-01 10:00:00",
        "2026-01-16 02:00:00",
    )

    with app.test_request_context("/application/1"):
        page = render_template("application.html", a=application, app_id=1)

    assert "Approved under RTPS deemed approval" in page
    assert "DEEMED_APPROVED" not in page

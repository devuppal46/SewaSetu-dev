from __future__ import annotations

import importlib


def test_leaked_admin_credentials_are_rejected_and_secret_comes_from_environment():
    portal = importlib.import_module("app.app")

    with portal.app.test_request_context(
        "/admin",
        method="POST",
        data={"username": "admin", "password": "sewasetu@123"},
    ):
        response = portal.admin_login()

    assert "Invalid credentials." in response
    assert portal.app.secret_key == "test-secret-key-not-for-production"

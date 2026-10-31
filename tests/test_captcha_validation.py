from __future__ import annotations

import importlib

from flask import session


def test_apply_rejects_an_incorrect_captcha_before_creating_an_otp(monkeypatch):
    portal = importlib.import_module("app.app")
    monkeypatch.setattr(
        portal,
        "get_db",
        lambda: (_ for _ in ()).throw(AssertionError("captcha failure must not access the database")),
    )

    with portal.app.test_request_context(
        "/apply", method="POST", data={"mobile": "9876543210", "captcha": "99"}
    ):
        session["captcha_answer"] = 7
        response = portal.apply()

    assert "Security check answer is incorrect." in response

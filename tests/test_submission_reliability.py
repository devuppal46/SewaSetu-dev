from __future__ import annotations

from datetime import datetime
import importlib
import io
from zoneinfo import ZoneInfo

from flask import session


IST = ZoneInfo("Asia/Kolkata")


def portal_module():
    return importlib.import_module("app.app")


class PdfCursor:
    def execute(self, *_):
        pass

    def fetchone(self):
        return (
            "SSP260001", "Test Citizen", "9876543210", "1950-01-01", "Village", "Sonari",
            "1234567890", "TEST0001", "2026-01-01", "PENDING",
        )


class CountingPdf:
    instance = None

    def __init__(self):
        self.line_calls = 0
        self.rect_calls = 0
        CountingPdf.instance = self

    def add_page(self):
        pass

    def set_font(self, *_args, **_kwargs):
        pass

    def add_font(self, *_args, **_kwargs):
        pass

    def cell(self, *_args, **_kwargs):
        pass

    def ln(self, *_args, **_kwargs):
        pass

    def line(self, *_args, **_kwargs):
        self.line_calls += 1

    def rect(self, *_args, **_kwargs):
        self.rect_calls += 1

    def multi_cell(self, *_args, **_kwargs):
        pass

    def output(self):
        return bytearray(b"pdf")


def test_deadline_is_evaluated_in_india_standard_time(monkeypatch):
    portal = portal_module()
    assert portal.SCHEME_DEADLINE.tzinfo == IST

    monkeypatch.setattr(portal, "ist_now", lambda: datetime(2026, 10, 31, 23, 58, tzinfo=IST))
    assert portal.deadline_remaining() == 0
    monkeypatch.setattr(portal, "ist_now", lambda: datetime(2026, 11, 1, 0, 0, tzinfo=IST))
    assert portal.deadline_remaining() is None


def test_acknowledgement_uses_a_constant_time_border(monkeypatch):
    portal = portal_module()
    monkeypatch.setattr(portal, "FPDF", CountingPdf)

    assert portal.generate_acknowledgment(PdfCursor(), 1) == b"pdf"
    assert CountingPdf.instance.rect_calls == 1
    assert CountingPdf.instance.line_calls == 0


def test_upload_accepts_documented_jpgs_and_explains_invalid_uploads(monkeypatch, tmp_path):
    portal = portal_module()
    monkeypatch.setattr(portal, "UPLOAD_DIR", str(tmp_path))

    with portal.app.test_request_context(
        "/upload", method="POST", data={"document": (io.BytesIO(b"text"), "proof.txt")}
    ):
        session["verified_mobile"] = "9876543210"
        response = portal.upload()
    assert "Only PDF, JPG, or JPEG files are accepted." in response
    assert "ERR_VAL_47" not in response

    with portal.app.test_request_context(
        "/upload", method="POST", data={"document": (io.BytesIO(b"image"), "proof.jpg")}
    ):
        session["verified_mobile"] = "9876543210"
        response = portal.upload()
    assert response.status_code == 302
    assert response.location.endswith("/declaration")

from __future__ import annotations

import importlib
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_indian_language_names_are_limited_by_characters_not_utf8_bytes():
    portal = importlib.import_module("app.app")
    name = "অসমীয়া নাম টেস্ট"

    assert portal.sanitize(name) == name
    assert portal.sanitize("অ" * 101) == "অ" * 100


def test_acknowledgement_pdf_has_a_bundled_assamese_capable_font():
    font_path = REPO_ROOT / "app" / "assets" / "NotoSansBengali-Regular.ttf"
    assert font_path.is_file()

    portal = importlib.import_module("app.app")
    assert portal.PDF_FONT_PATH == str(font_path)

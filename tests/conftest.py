import os
import sys
import types


# Secure deployment configuration used whenever the portal module is imported
# by the test suite. Production must provide different, secret values.
os.environ.setdefault("ADMIN_USERNAME", "test-admin")
os.environ.setdefault("ADMIN_PASSWORD", "test-password-not-for-production")
os.environ.setdefault("FLASK_SECRET_KEY", "test-secret-key-not-for-production")

if "psycopg2" not in sys.modules:
    sys.modules["psycopg2"] = types.SimpleNamespace(
        connect=lambda **_: (_ for _ in ()).throw(AssertionError("database was not stubbed"))
    )

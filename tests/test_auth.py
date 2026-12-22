"""Email sign-up, login, session, and logout checks."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import auth  # noqa: E402
from app import cypher_db as db  # noqa: E402


class AuthTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "auth.db"
        self._old_db = os.environ.get("CYPHER_DB")
        os.environ["CYPHER_DB"] = str(self.db_path)
        db.init_db(db_path=self.db_path, seed_path=Path(self.tempdir.name) / "missing.json")

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("CYPHER_DB", None)
        else:
            os.environ["CYPHER_DB"] = self._old_db
        self.tempdir.cleanup()

    def test_signup_normalizes_email_and_hashes_password(self):
        user = auth.signup("  Ada@Example.COM ", "correct horse")
        self.assertEqual(user["email"], "ada@example.com")
        connection = db.connect(self.db_path)
        try:
            row = connection.execute("SELECT password_hash FROM users WHERE id=?", (user["id"],)).fetchone()
        finally:
            connection.close()
        self.assertNotIn("correct horse", row["password_hash"])
        self.assertTrue(row["password_hash"].startswith("pbkdf2_sha256$"))

    def test_duplicate_signup_is_rejected_case_insensitively(self):
        auth.signup("ada@example.com", "correct horse")
        with self.assertRaises(auth.AuthError) as caught:
            auth.signup("ADA@example.com", "another password")
        self.assertEqual(caught.exception.status, 409)

    def test_invalid_email_and_short_password_are_rejected(self):
        with self.assertRaises(auth.AuthError):
            auth.signup("not-an-email", "correct horse")
        with self.assertRaises(auth.AuthError):
            auth.signup("ada@example.com", "short")

    def test_login_and_wrong_password(self):
        user = auth.signup("ada@example.com", "correct horse")
        self.assertEqual(auth.login("ADA@example.com", "correct horse")["id"], user["id"])
        with self.assertRaises(auth.AuthError) as caught:
            auth.login("ada@example.com", "wrong password")
        self.assertEqual(caught.exception.status, 401)
        with self.assertRaises(auth.AuthError):
            auth.login("nobody@example.com", "correct horse")

    def test_session_round_trip_and_logout(self):
        user = auth.signup("ada@example.com", "correct horse")
        token = auth.create_session(user["id"])
        self.assertEqual(auth.user_for_token(token)["email"], "ada@example.com")
        self.assertIsNone(auth.user_for_token("not-a-real-token"))
        auth.delete_session(token)
        self.assertIsNone(auth.user_for_token(token))

    def test_reset_code_changes_password_and_ends_sessions(self):
        user = auth.signup("ada@example.com", "correct horse")
        old_token = auth.create_session(user["id"])
        code = auth.create_reset_code("ADA@example.com")
        self.assertRegex(code, r"^\d{6}$")
        self.assertIsNone(auth.create_reset_code("nobody@example.com"))
        auth.reset_password("ada@example.com", code, "new correct horse")
        self.assertIsNone(auth.user_for_token(old_token))
        with self.assertRaises(auth.AuthError):
            auth.login("ada@example.com", "correct horse")
        self.assertEqual(auth.login("ada@example.com", "new correct horse")["id"], user["id"])

    def test_reset_rejects_wrong_expired_and_missing_codes(self):
        auth.signup("ada@example.com", "correct horse")
        with self.assertRaises(auth.AuthError):
            auth.reset_password("ada@example.com", "000000", "another password")
        code = auth.create_reset_code("ada@example.com")
        wrong = "000000" if code != "000000" else "111111"
        with self.assertRaises(auth.AuthError):
            auth.reset_password("ada@example.com", wrong, "another password")
        connection = db.connect(self.db_path)
        try:
            connection.execute("UPDATE password_resets SET expires_at=? WHERE email=?", ("2000-01-01T00:00:00+00:00", "ada@example.com"))
            connection.commit()
        finally:
            connection.close()
        with self.assertRaises(auth.AuthError):
            auth.reset_password("ada@example.com", code, "another password")
        with self.assertRaises(auth.AuthError):
            auth.reset_password("ada@example.com", auth.create_reset_code("ada@example.com") or code, "short")

    def test_new_reset_code_replaces_old_one(self):
        auth.signup("ada@example.com", "correct horse")
        first = auth.create_reset_code("ada@example.com")
        second = auth.create_reset_code("ada@example.com")
        if first != second:
            with self.assertRaises(auth.AuthError):
                auth.reset_password("ada@example.com", first, "another password")
        auth.reset_password("ada@example.com", second, "another password")
        self.assertEqual(auth.login("ada@example.com", "another password")["email"], "ada@example.com")


if __name__ == "__main__":
    unittest.main()

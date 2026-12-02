from pathlib import Path
import tempfile
import unittest

from classroom_security import ClassroomSecurity
from storage import SaveError


class ClassroomSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.security = ClassroomSecurity(Path(self.temp.name) / "save.json")

    def test_hashes_and_one_time_recovery_survive_restart(self):
        self.assertFalse(self.security.configured())
        with self.assertRaises(ValueError):
            self.security.initialize(" " * 10, "123456")
        self.assertFalse(self.security.configured())
        recovery = self.security.initialize("a test teacher password", "123456")
        serialized = self.security.path.read_text(encoding="utf-8")
        for secret in ("a test teacher password", "123456", recovery):
            self.assertNotIn(secret, serialized)
        restored = ClassroomSecurity(Path(self.temp.name) / "save.json")
        self.assertTrue(restored.verify_teacher("a test teacher password"))
        self.assertFalse(restored.verify_teacher("wrong password"))
        self.assertTrue(restored.verify_pin("default", "123456"))
        self.assertFalse(restored.verify_pin("default", "123457"))
        self.assertFalse(restored.verify_pin("0" * 32, "123456"))
        with self.assertRaises(ValueError):
            restored.set_pin("default", "1234")
        restored.set_pin("default", "654321")
        self.assertFalse(restored.verify_pin("default", "123456"))
        self.assertTrue(restored.verify_pin("default", "654321"))
        replacement = restored.recover(recovery, "another test password")
        self.assertNotEqual(recovery, replacement)
        self.assertFalse(restored.verify_teacher("a test teacher password"))
        self.assertTrue(restored.verify_teacher("another test password"))
        with self.assertRaises(ValueError):
            restored.recover(recovery, "third test password")
        self.assertTrue(restored.verify_teacher("another test password"))
        rotated = restored.rotate_recovery()
        with self.assertRaises(ValueError):
            restored.recover(replacement, "third test password")
        restored.recover(rotated, "third test password")

    def test_corrupt_credentials_fail_closed_without_reinitializing(self):
        self.security.initialize("a test teacher password", "123456")
        self.security.path.write_text("{", encoding="utf-8")
        with self.assertRaises(SaveError):
            self.security.configured()
        with self.assertRaises(SaveError):
            self.security.verify_teacher("a test teacher password")
        with self.assertRaises(ValueError):
            self.security.initialize("another test password", "123456")
        self.assertEqual(self.security.path.read_text(encoding="utf-8"), "{")

    def test_password_minimum_is_consistent_for_setup_and_recovery(self):
        for password in ("abc123", " " * 7, "x" * 129):
            with self.assertRaises(ValueError):
                self.security.initialize(password, "123456")
        code = self.security.initialize("abc1234", "123456")
        self.assertTrue(self.security.verify_teacher("abc1234"))
        with self.assertRaises(ValueError):
            self.security.recover(code, "abc123")
        self.security.recover(code, "xyz5678")
        self.assertTrue(self.security.verify_teacher("xyz5678"))


if __name__ == "__main__":
    unittest.main()

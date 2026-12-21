import json
import tempfile
import unittest
from pathlib import Path

from glossary import load_glossary, protect_terms, restore_terms


class GlossaryTests(unittest.TestCase):
    def setUp(self):
        self.glossary = {
            "en-pt": {
                "firmware": "firmware",
                "embedded system": "sistema embarcado",
                "API": "API",
            }
        }

    def test_terms_are_protected_and_restored_in_preferred_form(self):
        protected, replacements = protect_terms(
            "Check the firmware of the embedded system API", "en", "pt", self.glossary
        )
        self.assertNotIn("embedded system", protected)
        restored = restore_terms(protected, replacements)
        self.assertEqual(
            restored, "Check the firmware of the sistema embarcado API"
        )

    def test_longer_terms_win_and_matching_ignores_case(self):
        protected, replacements = protect_terms(
            "The EMBEDDED SYSTEM works", "en", "pt", self.glossary
        )
        self.assertEqual(restore_terms(protected, replacements), "The sistema embarcado works")

    def test_unknown_pair_leaves_text_unchanged(self):
        protected, replacements = protect_terms("firmware", "en", "es", self.glossary)
        self.assertEqual(protected, "firmware")
        self.assertEqual(replacements, {})

    def test_load_glossary_ignores_comments_and_invalid_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "glossary.json"
            path.write_text(
                json.dumps({"_comment": "x", "en-pt": {"firmware": "firmware"}}),
                encoding="utf-8",
            )
            self.assertEqual(load_glossary(path), {"en-pt": {"firmware": "firmware"}})
            path.write_text("not json", encoding="utf-8")
            self.assertEqual(load_glossary(path), {})
            self.assertEqual(load_glossary(Path(directory) / "missing.json"), {})


if __name__ == "__main__":
    unittest.main()

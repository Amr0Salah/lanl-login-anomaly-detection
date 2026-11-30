"""Tests for the file checks. Changes are only made in temporary folders."""
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mlops import ROOT, checks  # noqa: E402


class TemporaryProject(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)


class ProtectedFileTests(TemporaryProject):
    def setUp(self):
        super().setUp()
        for name in [*checks.PROTECTED_RESULTS, *checks.FROZEN_FILES]:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, self.root / name)

    def test_unchanged_files_pass(self):
        self.assertEqual(checks.protected_files(self.root), [])

    def test_every_changed_or_missing_file_fails(self):
        for name in [*checks.PROTECTED_RESULTS, *checks.FROZEN_FILES]:
            path = self.root / name
            original = path.read_bytes()
            with self.subTest(name=name):
                path.write_bytes(original + b"\n")
                self.assertIn(f"{name}: missing or changed", checks.protected_files(self.root))
                path.unlink()
                self.assertIn(f"{name}: missing or changed", checks.protected_files(self.root))
            path.write_bytes(original)

    def test_changing_a_file_and_its_saved_checksum_fails(self):
        name = "src/attack_simulation.py"
        path, saved = self.root / name, self.root / checks.FROZEN_SETTINGS
        path.write_bytes(path.read_bytes() + b"# changed\n")
        config = json.loads(saved.read_text())
        config["code_sha256"][name] = checks.checksum(path)
        saved.write_text(json.dumps(config, indent=1) + "\n")
        self.assertEqual(checks.protected_files(self.root), [f"{checks.FROZEN_SETTINGS}: missing or changed"])


class ChampionTests(TemporaryProject):
    def setUp(self):
        super().setUp()
        self.folder = self.root / "models" / "champion"

    def add_champion(self, model=b"this is not a model", **details):
        self.folder.mkdir(parents=True)
        (self.folder / "model.joblib").write_bytes(model)
        details = {"model_sha256": hashlib.sha256(model).hexdigest(), **details}
        (self.folder / "model.json").write_text(json.dumps(details))

    def test_no_champion_passes(self):
        self.assertEqual(checks.champion(self.root), [])

    def test_matching_checksum_passes_without_loading_the_model(self):
        self.add_champion()  # this file would cause an error if it were loaded as a model
        self.assertEqual(checks.champion(self.root), [])

    def test_changed_model_fails(self):
        self.add_champion()
        (self.folder / "model.joblib").write_bytes(b"changed")
        self.assertIn("does not match", checks.champion(self.root)[0])

    def test_missing_checksum_fails(self):
        self.add_champion(model_sha256=None)
        self.assertIn("does not match", checks.champion(self.root)[0])

    def test_missing_and_extra_files_fail(self):
        self.add_champion()
        (self.folder / "other.joblib").write_bytes(b"")
        self.assertIn("expected", checks.champion(self.root)[0])
        (self.folder / "other.joblib").unlink()
        (self.folder / "model.json").unlink()
        self.assertIn("expected", checks.champion(self.root)[0])

    def test_unreadable_details_fail(self):
        self.add_champion()
        (self.folder / "model.json").write_text("{")
        self.assertIn("cannot be read", checks.champion(self.root)[0])

    def test_links_fail(self):
        self.add_champion()
        outside = self.root / "outside.joblib"
        (self.folder / "model.joblib").rename(outside)
        (self.folder / "model.joblib").symlink_to(outside)
        self.assertIn("normal files", checks.champion(self.root)[0])


if __name__ == "__main__":
    unittest.main()

"""Tests for the data download. Nothing is downloaded, and files are only written to temporary folders."""
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mlops import data  # noqa: E402
from mlops.settings import SettingsError  # noqa: E402

CONTENT = b"made-up data file"


def settings(content=CONTENT, **changes):
    return {"repository": "owner/repo", "release": "mlops-data-v1", "file": "pair_days.parquet",
            "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(), "days": [0, 69],
            "licence": "CC0-1.0", "source": "https://doi.org/10.11578/1160076", **changes}


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class DataTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.path = self.folder / "pair_days.parquet"
        self.requested = []

    def serve(self, content):
        def opener(address, timeout):
            self.requested.append(address)
            return FakeResponse(content)
        return opener

    def leftovers(self):
        return [p.name for p in self.folder.iterdir() if p.name != self.path.name]

    def test_approved_settings_are_valid(self):
        approved = data.load()
        self.assertEqual(approved["days"], [0, 69])
        self.assertEqual(approved["release"], "mlops-data-v1")

    def test_invalid_settings_fail(self):
        for change in ({"days": [0, 70]}, {"sha256": "abc"}, {"repository": "owner/repo/../x"},
                       {"file": "../pair_days.parquet"}, {"bytes": 0}, {"extra": 1}):
            with self.subTest(change=change):
                path = self.folder / "data.json"
                path.write_text(json.dumps(settings(**change)))
                with self.assertRaises(SettingsError):
                    data.load(path)

    def test_download_saves_a_matching_file(self):
        result = data.download(self.path, settings(), self.serve(CONTENT))
        self.assertEqual(result, "downloaded and checked")
        self.assertEqual(self.path.read_bytes(), CONTENT)
        self.assertEqual(self.requested, ["https://github.com/owner/repo/releases/download/mlops-data-v1/"
                                          "pair_days.parquet"])
        self.assertEqual(data.check(self.path, settings()), [])

    def test_a_matching_local_file_is_not_downloaded_again(self):
        self.path.write_bytes(CONTENT)
        self.assertEqual(data.download(self.path, settings(), self.serve(b"")), "already downloaded")
        self.assertEqual(self.requested, [])

    def test_a_different_download_is_rejected_and_not_saved(self):
        for content in (b"changed data file", b"short", CONTENT + b"extra"):
            with self.subTest(content=content), self.assertRaises(SettingsError):
                data.download(self.path, settings(), self.serve(content))
            self.assertFalse(self.path.exists())
            self.assertEqual(self.leftovers(), [])

    def test_a_different_local_file_is_never_replaced(self):
        self.path.write_bytes(b"local changes")
        with self.assertRaises(SettingsError):
            data.download(self.path, settings(), self.serve(CONTENT))
        self.assertEqual(self.path.read_bytes(), b"local changes")
        self.assertIn("does not match", data.check(self.path, settings())[0])

    def test_a_missing_file_fails_the_check(self):
        self.assertIn("missing", data.check(self.path, settings())[0])


if __name__ == "__main__":
    unittest.main()

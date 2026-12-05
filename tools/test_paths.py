import hashlib
import tempfile
import unittest
from pathlib import Path

from tools import paths


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PathsTests(unittest.TestCase):
    def test_json_file_list_has_no_duplicates_and_only_json(self):
        self.assertEqual(len(paths.JSON_FILES), len(set(paths.JSON_FILES)))
        self.assertTrue(all(name.endswith(".json") for name in paths.JSON_FILES))

    def test_data_path_uses_data_dir(self):
        self.assertEqual(paths.data_path("data.json"), paths.DATA_DIR / "data.json")
        self.assertEqual(paths.DATA_DIR.name, paths.DATA_DIR_NAME)
        self.assertEqual(paths.DATA_DIR.parent, paths.ROOT)

    def test_migration_moves_files_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data = Path(tmp), Path(tmp) / "data"
            (root / "data.json").write_bytes(b'{"a": 1}')
            (root / "citizens.json").write_bytes("{\"n\": \"\u0645\u063a\u0631\u0628\"}".encode("utf-8"))
            (root / "notes.json").write_text("{}")          # not a project file: must stay
            before = {n: _sha(root / n) for n in ("data.json", "citizens.json")}
            result = paths.migrate_legacy_json(root, data)
            self.assertEqual(sorted(result["moved"]), ["citizens.json", "data.json"])
            for name, digest in before.items():
                self.assertFalse((root / name).exists())
                self.assertEqual(_sha(data / name), digest)
            self.assertTrue((root / "notes.json").exists())

    def test_migration_never_overwrites_existing_data_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data = Path(tmp), Path(tmp) / "data"
            data.mkdir()
            (data / "config.json").write_text('{"new": true}')
            (root / "config.json").write_text('{"old": true}')
            result = paths.migrate_legacy_json(root, data)
            self.assertEqual(result, {"moved": [], "skipped_existing": ["config.json"]})
            self.assertEqual((data / "config.json").read_text(), '{"new": true}')
            self.assertEqual((root / "config.json").read_text(), '{"old": true}')

    def test_migration_is_idempotent_and_handles_empty_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data = Path(tmp), Path(tmp) / "data"
            self.assertEqual(paths.migrate_legacy_json(root, data), {"moved": [], "skipped_existing": []})
            (root / "map.json").write_text("{}")
            paths.migrate_legacy_json(root, data)
            self.assertEqual(paths.migrate_legacy_json(root, data), {"moved": [], "skipped_existing": []})
            self.assertTrue((data / "map.json").exists())


if __name__ == "__main__":
    unittest.main()

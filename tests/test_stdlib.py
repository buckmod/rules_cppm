"""Check standard module lookup independently of the host standard library."""

import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stdlib


class ModuleManifest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = self.root / "modules.json"
        self.source = self.root / "module sources/std.cc"
        self.source.parent.mkdir()
        self.source.touch()
        self.entry = {"logical-name": "std", "source-path": "module sources/std.cc"}

    def write(self, *entries):
        self.manifest.write_text(json.dumps({"version": 1, "modules": entries}))

    def test_local_includes(self):
        self.entry["local-arguments"] = {
            "system-include-directories": ["module sources"]
        }
        self.write(
            {"logical-name": "std.compat", "source-path": "other.cc"}, self.entry
        )
        self.assertEqual(
            stdlib.module_args(self.manifest, "std"),
            [
                "-isystem",
                str(self.source.parent),
                "-x",
                "c++-module",
                str(self.source),
            ],
        )

    def test_editor_query(self):
        self.write(self.entry)
        for kind, language in (("clang", "c++-module"), ("gcc", "c++")):
            with patch("stdlib.subprocess.run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = str(self.manifest)
                self.assertEqual(
                    stdlib.query_modules(kind, "cc", "-std=c++23"),
                    {"std": ["-x", language, str(self.source)]},
                )
                self.assertEqual(run.call_args.args[0][:2], ["cc", "-std=c++23"])
                run.return_value.returncode = 1
                self.assertEqual(stdlib.query_modules(kind, "cc"), {})

    def test_invalid_entries(self):
        self.write(self.entry)
        with self.assertRaisesRegex(ValueError, "std.compat"):
            stdlib.module_args(self.manifest, "std.compat")
        self.write(self.entry, self.entry)
        with self.assertRaisesRegex(ValueError, "Expected one entry"):
            stdlib.module_args(self.manifest, "std")
        self.write({"logical-name": "std", "source-path": "missing.cc"})
        with self.assertRaisesRegex(ValueError, "Missing module source"):
            stdlib.module_args(self.manifest, "std")

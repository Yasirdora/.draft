# SPDX-License-Identifier: Apache-2.0
"""The prepared registrations (docs/registrations/) agree with the specification and the files."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from draftformat import MEDIA_TYPE

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "docs" / "registrations"
MAGIC = FOLDER / "draft.magic"
DRAFTS = sorted((ROOT / "examples").glob("*.draft"))
OTHERS = [
    ROOT / "python" / "tests" / "fixtures" / "storm-cellar.fdx",
    ROOT / "conformance" / "read" / "not-a-zip.draft",
    ROOT / "conformance" / "read" / "mimetype-missing.draft",
]


class MagicRule(unittest.TestCase):
    def test_offsets_match_the_files(self) -> None:
        """The bytes the rule tests are where a conforming writer puts them (§4.4, §18)."""
        self.assertTrue(DRAFTS)
        for path in DRAFTS:
            data = path.read_bytes()
            self.assertEqual(data[:4], b"PK\x03\x04")
            self.assertEqual(data[26:50], b"\x08\x00\x00\x00mimetypeapplication/")
            self.assertEqual(data[38:70], MEDIA_TYPE)
            self.assertEqual(data[50:70], b"vnd.edraft.draft+zip")

    def test_rule_text(self) -> None:
        rules = [line for line in MAGIC.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
        self.assertEqual(rules, [
            "0\tstring\tPK\\003\\004",
            ">26\tstring\t\\x8\\0\\0\\0mimetypeapplication/",
            ">>50\tstring\tvnd.edraft.draft+zip\tDraft Screenplay Format",
            "!:mime\tapplication/vnd.edraft.draft+zip",
            "!:ext\tdraft",
        ])
        patch = (FOLDER / "libmagic.md").read_text(encoding="utf-8")
        for line in rules[2:]:
            self.assertIn(line, patch)

    @unittest.skipIf(shutil.which("file") is None, "file(1) is not installed")
    def test_file_names_the_format(self) -> None:
        def name(path: Path) -> str:
            # GNU file takes -m; the file of macOS reads the MAGIC environment variable.
            environment = {**os.environ, "MAGIC": str(MAGIC)}
            done = subprocess.run(["file", "-b", "--mime-type", "-m", str(MAGIC), str(path)],
                                  capture_output=True, text=True, env=environment, check=True)
            return done.stdout.strip()

        for path in DRAFTS:
            self.assertEqual(name(path), MEDIA_TYPE.decode())
        for path in OTHERS:
            self.assertNotEqual(name(path), MEDIA_TYPE.decode())


class MediaType(unittest.TestCase):
    def test_template_matches_the_specification(self) -> None:
        spec = (ROOT / "spec" / "draft-1.1.md").read_text(encoding="utf-8")
        template = (FOLDER / "iana-media-type.md").read_text(encoding="utf-8")
        self.assertIn("| Subtype name | vnd.edraft.draft+zip |", spec)
        self.assertIn("**Subtype name:** vnd.edraft.draft+zip", template)
        self.assertIn("`application/vnd.edraft.draft+zip` at offset 38", template)
        self.assertIn("**Intended usage:** COMMON", template)
        self.assertNotRegex(template, r"[\w.+-]+@[\w-]+\.[\w.]+", "no email address is published")

    def test_limits_quoted_from_the_specification(self) -> None:
        spec = (ROOT / "spec" / "draft-1.1.md").read_text(encoding="utf-8")
        template = (FOLDER / "iana-media-type.md").read_text(encoding="utf-8")
        for limit in ("128 MiB", "512", "64 MiB", "200:1", "100,000", "1,000,000"):
            self.assertIn(limit, template)
        self.assertIn("| Compression ratio of a deflated entry | 200 : 1", spec)

    def test_no_email_in_any_draft(self) -> None:
        for path in FOLDER.glob("*.md"):
            self.assertIsNone(re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", path.read_text(encoding="utf-8")), path.name)


if __name__ == "__main__":
    unittest.main()

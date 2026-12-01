import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "build_image_manifest.py"
SPEC = importlib.util.spec_from_file_location("build_image_manifest", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def write_png(path: Path, width: int = 32, height: int = 16) -> None:
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", width, height)
        + b"\x08\x06\x00\x00\x00"
    )


class ManifestTests(unittest.TestCase):
    def test_occurrences_entities_lists_and_supported_syntax(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_png(root / "a.png")
            (root / "b.svg").write_text(
                '<svg viewBox="0 0 120 80" xmlns="http://www.w3.org/2000/svg"></svg>',
                encoding="utf-8",
            )
            markdown = root / "notes.md"
            markdown.write_text(
                """# A &amp; B

1. Parent item
   ![inline](a.png)

![duplicate](a.png)
![reference][diagram]
<img src="b.svg" alt="HTML image">
![remote](https://example.com/remote.png)

```markdown
![ignored](a.png)
```

[diagram]: <a.png>
""",
                encoding="utf-8",
            )

            manifest = MODULE.build_manifest(markdown, include_hashes=True)
            self.assertEqual(manifest["summary"]["occurrences"], 4)
            self.assertEqual(manifest["summary"]["unique_files"], 2)
            self.assertEqual(manifest["summary"]["invalid_local_images"], 0)
            self.assertEqual([item["syntax"] for item in manifest["occurrences"]], [
                "inline", "inline", "reference", "html"
            ])
            self.assertEqual(manifest["occurrences"][0]["heading_path"][-1]["text"], "A & B")
            self.assertEqual(manifest["occurrences"][0]["list_marker"], "1.")
            self.assertEqual(manifest["occurrences"][0]["list_item_line"], 3)
            self.assertEqual(manifest["occurrences"][3]["format"], "svg")
            duplicate_ids = next(iter(manifest["duplicate_paths"].values()))
            self.assertEqual(duplicate_ids, ["img-0001", "img-0002", "img-0003"])

    def test_missing_and_disguised_files_are_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "fake.png").write_text("not an image", encoding="utf-8")
            markdown = root / "notes.md"
            markdown.write_text(
                "![missing](missing.png)\n![fake](fake.png)\n",
                encoding="utf-8",
            )

            manifest = MODULE.build_manifest(markdown, include_hashes=False)
            self.assertEqual(manifest["summary"]["invalid_local_images"], 2)
            self.assertEqual(manifest["invalid_occurrence_ids"], ["img-0001", "img-0002"])

    def test_cli_is_deterministic_and_returns_nonzero_for_invalid_images(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            markdown = root / "notes.md"
            markdown.write_text("![missing](missing.png)\n", encoding="utf-8")
            first = root / "first.json"
            second = root / "second.json"

            first_run = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), str(markdown), "--output", str(first)],
                capture_output=True,
                text=True,
                check=False,
            )
            second_run = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), str(markdown), "--output", str(second)],
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(first_run.returncode, 2)
            self.assertEqual(second_run.returncode, 2)
            self.assertEqual(json.loads(first.read_text(encoding="utf-8")), json.loads(second.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()

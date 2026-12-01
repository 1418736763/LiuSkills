import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class SkillStructureTests(unittest.TestCase):
    def test_required_files_exist(self) -> None:
        for relative in (
            "SKILL.md",
            "agents/openai.yaml",
            "scripts/build_image_manifest.py",
        ):
            self.assertTrue((REPO_ROOT / relative).is_file(), relative)

    def test_frontmatter_is_complete(self) -> None:
        content = (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")
        match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
        self.assertIsNotNone(match)
        frontmatter = match.group(1)
        self.assertRegex(frontmatter, r"(?m)^name: wps-local-image-reupload$")
        self.assertRegex(frontmatter, r"(?m)^description: .+$")
        self.assertNotIn("[TODO:", content)

    def test_default_prompt_names_the_skill(self) -> None:
        metadata = (REPO_ROOT / "agents" / "openai.yaml").read_text(encoding="utf-8")
        self.assertIn("$wps-local-image-reupload", metadata)


if __name__ == "__main__":
    unittest.main()

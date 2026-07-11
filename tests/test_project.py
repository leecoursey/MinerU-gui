import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class ProjectSafetyTests(unittest.TestCase):
    def test_runtime_data_is_ignored(self):
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("data/", ignored)

    def test_default_port_is_localhost_only(self):
        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn('127.0.0.1:${GUI_PORT:-8090}:8080', compose)

    def test_gpu_is_an_optional_override(self):
        base = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        gpu = (ROOT / "compose.gpu.yaml").read_text(encoding="utf-8")
        self.assertNotIn("gpus: all", base)
        self.assertIn("gpus: all", gpu)

    def test_no_runtime_data_was_packaged(self):
        self.assertFalse((ROOT / "data").exists())

    def test_archival_scope_is_documented(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
        self.assertIn("archival scans", readme)
        self.assertIn("one document", readme)

    def test_roadmap_preserves_focused_scope(self):
        roadmap = (ROOT / "ROADMAP.md").read_text(encoding="utf-8").lower()
        self.assertIn("one archival document at a time", roadmap)
        self.assertIn("explicit non-goals", roadmap)
        self.assertIn("bulk document queue", roadmap)
        self.assertIn("llm systems", roadmap)


if __name__ == "__main__":
    unittest.main()

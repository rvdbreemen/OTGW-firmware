"""docs/api/openapi.yaml must parse as YAML (otgw-docs, 2026-12-19).

Why: line 199 once held a flow mapping with a colon inside an unquoted description, so yaml.safe_load failed on the whole
file and no test noticed, because the other tests only read the file as text.
RED run: OTGW_OPENAPI_FILE=<a copy with the old line> python -m pytest -q tests/test_openapi_yaml_parses.py
Run: python -m pytest -q tests/test_openapi_yaml_parses.py
"""
import os
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:   # PyYAML is not a declared dependency of this repo (no requirements file lists it): skip, never fail
    yaml = None

REPO = Path(__file__).resolve().parent.parent
SPEC = Path(os.environ.get("OTGW_OPENAPI_FILE", REPO / "docs" / "api" / "openapi.yaml"))


@unittest.skipIf(yaml is None, "PyYAML is not installed: python -m pip install pyyaml to run the openapi.yaml parse check")
class OpenApiYamlParses(unittest.TestCase):
    def test_file_parses_and_has_paths(self):
        doc = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
        self.assertIsInstance(doc, dict)
        self.assertTrue(str(doc.get("openapi", "")).startswith("3."))
        self.assertGreater(len(doc.get("paths", {})), 10)


if __name__ == "__main__":
    unittest.main()

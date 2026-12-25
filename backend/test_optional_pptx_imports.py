import json
import subprocess
import sys
import unittest
from pathlib import Path


class OptionalPptxImportTests(unittest.TestCase):
    def test_sidecar_skill_imports_and_reports_missing_pptx_packages(self):
        script = """
import builtins
import json

original_import = builtins.__import__
optional_modules = {
    "chart_generator",
    "matplotlib",
    "pptx",
    "pptx_generator",
    "pptx_skill",
    "seaborn",
}

def guarded_import(name, *args, **kwargs):
    if name.split(".", 1)[0] in optional_modules:
        raise ModuleNotFoundError(f"simulated missing dependency: {name}")
    return original_import(name, *args, **kwargs)

builtins.__import__ = guarded_import
import ai_skills

print(json.dumps(ai_skills.generate_pptx_skill("deck", [])))
"""
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).parent,
            check=True,
            capture_output=True,
            text=True,
        )
        response = json.loads(result.stdout)

        self.assertIs(response["success"], False)
        self.assertIn("PPTX generation requires additional Python packages", response["error"])
        self.assertIn("[PPTX] Optional dependency missing", result.stderr)


if __name__ == "__main__":
    unittest.main()

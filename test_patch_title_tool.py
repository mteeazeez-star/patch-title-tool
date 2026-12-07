import os
import subprocess
import sys
import unittest

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "patch_title_tool.py")


def run(*args):
    return subprocess.run(
        [sys.executable, TOOL, *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )


class CliTests(unittest.TestCase):
    def test_generate_with_patch_prefix(self):
        r = run("generate", "--subsystem", "net", "--summary", "fix skb leak",
                "--patch-prefix")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "[PATCH] net: fix skb leak")

    def test_lint_accepts_good_title(self):
        r = run("lint", "net: fix skb leak")
        self.assertEqual(r.returncode, 0)
        self.assertIn("No issues found", r.stdout)


if __name__ == "__main__":
    unittest.main()

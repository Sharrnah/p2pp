"""Regression tests for the installed entry point and the Flatpak bridge."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LinuxLauncherTest(unittest.TestCase):
    def test_cli_does_not_import_qt_even_if_no_display(self):
        env = os.environ.copy()
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)
        env["QT_QPA_PLATFORM"] = "invalid-platform-for-test"
        # Importing mcf in GUI mode would cause a fatal Qt startup error.
        result = subprocess.run(
            [sys.executable, "-c", "from p2pp import main; main()",
             "--cli", "/this/file/does/not/exist.gcode"],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=15
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("No such file or directory", result.stderr)
        self.assertNotIn("Qt platform plugin", result.stderr)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux bridge")
    def test_bridge_passes_final_path_and_does_not_copy_back_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake = root / "flatpak-spawn"
            fake.write_text(
                "#!/bin/sh\n"
                "test \"$1\" = --host || exit 99\n"
                "test \"$2\" = --env=SLIC3R_PP_HOST=File || exit 99\n"
                "test \"$3\" = \"--env=SLIC3R_PP_OUTPUT_NAME=$SLIC3R_PP_OUTPUT_NAME\" || exit 99\n"
                "test \"$5\" = --cli || exit 99\n"
                "printf processed > \"$6\"\n"
                "exit ${MOCK_FAIL:-0}\n"
            )
            fake.chmod(0o755)
            source = root / "input with spaces.pp"
            source.write_bytes(b"original")
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"],
                       XDG_CACHE_HOME=str(root / "cache"),
                       SLIC3R_PP_OUTPUT_NAME=str(root / "final name.bgcode"),
                       SLIC3R_PP_HOST="File")
            bridge = ROOT / "scripts" / "prusaslicer-flatpak-p2pp"
            failed = subprocess.run(["sh", bridge, source],
                                    env=dict(env, MOCK_FAIL="1"))
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(source.read_bytes(), b"original")
            subprocess.run(["sh", bridge, source], env=env, check=True)
            self.assertEqual(source.read_bytes(), b"processed")
            self.assertEqual(list((root / "cache/p2pp").iterdir()), [])


if __name__ == "__main__":
    unittest.main()

"""Optional end-to-end equivalence test using a matching, unprocessed slicer pair.

Set P2PP_TEST_ASCII and P2PP_TEST_BINARY to real exports of the same job.
The user print files are intentionally not committed to this repository.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def commands(path):
    return [command for line in path.read_text(encoding="utf-8").splitlines()
            if (command := line.split(";", 1)[0].strip())]


class BGCodeEndToEnd(unittest.TestCase):
    def test_matching_slicer_exports(self):
        ascii_source = os.environ.get("P2PP_TEST_ASCII")
        binary_source = os.environ.get("P2PP_TEST_BINARY")
        converter = shutil.which(os.environ.get("P2PP_BGCODE", "bgcode"))
        if not ascii_source or not binary_source or not converter:
            self.skipTest("requires matching P2PP_TEST_ASCII, P2PP_TEST_BINARY and bgcode")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # Same basename in separate folders ensures identical MAF task name
            # while exercising the private temporary filename used by the slicer.
            ascii_dir, binary_dir = root / "text", root / "binary"
            for folder in (ascii_dir, binary_dir):
                folder.mkdir()
            ascii_temp, binary_temp = ascii_dir / "input.pp", binary_dir / "input.pp"
            shutil.copyfile(ascii_source, ascii_temp)
            shutil.copyfile(binary_source, binary_temp)
            logs = []
            for temporary, output in (
                (ascii_temp, ascii_dir / "print.gcode"),
                (binary_temp, binary_dir / "print.bgcode")
            ):
                env = dict(os.environ, SLIC3R_PP_HOST="File",
                           SLIC3R_PP_OUTPUT_NAME=str(output))
                result = subprocess.run(
                    [sys.executable, str(ROOT / "P2PP.py"), "--cli", str(temporary)],
                    env=env, cwd=ROOT, capture_output=True, text=True, timeout=180
                )
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                self.assertTrue(output.with_suffix(".maf").is_file())
                logs.append(result.stdout)
            self.assertEqual((ascii_dir / "print.maf").read_bytes(),
                             (binary_dir / "print.maf").read_bytes())
            encoded = binary_dir / "print.bgcode"
            shutil.copyfile(binary_temp, encoded)
            subprocess.run([converter, str(encoded)], check=True,
                           capture_output=True, timeout=180)
            self.assertEqual(commands(ascii_temp), commands(binary_dir / "print.gcode"))
            summary = lambda log: [line for line in log.splitlines()
                                   if line.startswith(("Number of splices:", "Number of pings:",
                                                       "Total print length"))]
            self.assertEqual(summary(logs[0]), summary(logs[1]))


if __name__ == "__main__":
    unittest.main()

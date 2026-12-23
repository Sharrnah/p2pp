"""Run: P2PP_TEST_GCODE=/path/to/print.gcode python -m unittest -v

Uses the real bgcode executable (or P2PP_BGCODE). Does not modify the fixture.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from p2pp.bgcode_io import is_bgcode, read_gcode_lines, output_stream


def commands(lines):
    return [line.split(";", 1)[0].strip() for line in lines
            if line.split(";", 1)[0].strip()]


def markers(lines):
    prefixes = (";P2PP", ";LAYER", ";TYPE:", "; CP", ";PING",
                ";AFTER_LAYER_CHANGE", "; EXTRA_CONFIG_VARIABLES",
                "; wipe_tower", "; prusaslicer_config")
    return [line.strip() for line in lines
            if line.strip().startswith(prefixes)]


class BinaryIOTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.converter = shutil.which(os.environ.get("P2PP_BGCODE", "bgcode"))
        self.fixture = os.environ.get("P2PP_TEST_GCODE")
        if not self.converter or not self.fixture:
            self.skipTest("requires bgcode executable and P2PP_TEST_GCODE")
        self.ascii = self.root / "source.gcode"
        shutil.copyfile(self.fixture, self.ascii)
        self.original = self.ascii.read_bytes()

    def convert_input(self, mode):
        subprocess.run([self.converter, str(self.ascii),
                        f"--gcode_encoding={mode}",
                        "--gcode_compression=3",
                        "--slicer_metadata_compression=1"],
                       check=True, capture_output=True)
        return self.ascii.with_suffix(".bgcode")

    def test_roundtrip_comment_preserving_input(self):
        binary = self.convert_input(2)
        misleading = self.root / "temporary.gcode.pp"
        binary.rename(misleading)
        original_binary = misleading.read_bytes()
        self.assertTrue(is_bgcode(misleading))
        actual = read_gcode_lines(misleading)
        expected = read_gcode_lines(self.ascii)
        self.assertEqual(commands(expected), commands(actual))
        # Metadata can travel between blocks, so compare marker groups.
        self.assertEqual(markers(expected), markers(actual))
        self.assertEqual(misleading.read_bytes(), original_binary)

    def test_mode_zero_output(self):
        binary = self.root / "output.bgcode.pp"
        with output_stream(binary, binary=True) as stream:
            stream.write(self.original)
        original = read_gcode_lines(self.ascii)
        actual = read_gcode_lines(binary)
        self.assertEqual(commands(original), commands(actual))
        self.assertEqual(markers(original), markers(actual))
        inline = lambda lines: [line.strip() for line in lines if ";" in line
                                and not line.lstrip().startswith(";")]
        self.assertEqual(inline(original), inline(actual))

    def test_reject_comment_stripped(self):
        binary = self.convert_input(1)
        with self.assertRaisesRegex(RuntimeError, "missing ;LAYERHEIGHT"):
            read_gcode_lines(binary)

    def test_missing_converter_preserves_existing_destination(self):
        binary = self.root / "existing.bgcode"
        binary.write_bytes(b"old destination")
        with patch.dict(os.environ, {"P2PP_BGCODE": "/no/such/bgcode"}):
            with self.assertRaisesRegex(RuntimeError, "requires Prusa"):
                with output_stream(binary, binary=True) as stream:
                    stream.write(self.original)
        self.assertEqual(binary.read_bytes(), b"old destination")

    def test_failed_processing_preserves_existing_destination(self):
        binary = self.root / "existing.bgcode"
        binary.write_bytes(b"old destination")
        with self.assertRaisesRegex(ValueError, "processing failed"):
            with output_stream(binary, binary=True) as stream:
                stream.write(self.original)
                raise ValueError("processing failed")
        self.assertEqual(binary.read_bytes(), b"old destination")

    def test_ascii_unchanged(self):
        out = self.root / "output.gcode"
        with patch.dict(os.environ, {"P2PP_BGCODE": "/no/such/bgcode"}):
            actual = read_gcode_lines(self.ascii)
            with output_stream(out, binary=False) as stream:
                stream.write(self.original)
        self.assertEqual(out.read_bytes(), self.original)
        self.assertEqual(commands(actual), commands(read_gcode_lines(out)))




class BinaryIOUnitTest(unittest.TestCase):
    """Run without an external converter or a printer fixture."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "slicer temporary.gcode.pp"
        self.source.write_bytes(b"GCDEtest")

    def test_magic_not_extension(self):
        self.assertTrue(is_bgcode(self.source))
        self.source.write_bytes(b"G28\n")
        self.assertFalse(is_bgcode(self.source))

    def test_ascii_requires_no_converter(self):
        self.source.write_bytes(b"G28\n")
        with patch.dict(os.environ, {"P2PP_BGCODE": "/no/such/bgcode"}):
            self.assertEqual(read_gcode_lines(self.source), ["G28\n"])

    def test_binary_missing_converter_preserves_source(self):
        original = self.source.read_bytes()
        with patch.dict(os.environ, {"P2PP_BGCODE": "/no/such/bgcode"}):
            with self.assertRaisesRegex(RuntimeError, "requires Prusa"):
                read_gcode_lines(self.source)
        self.assertEqual(self.source.read_bytes(), original)

    def test_binary_output_atomic_on_failure(self):
        original = self.source.read_bytes()
        with patch.dict(os.environ, {"P2PP_BGCODE": "/no/such/bgcode"}):
            with self.assertRaisesRegex(RuntimeError, "requires Prusa"):
                with output_stream(self.source, binary=True) as stream:
                    stream.write(b"G28\n")
        self.assertEqual(self.source.read_bytes(), original)

    def test_binary_input_must_have_markers(self):
        def fake_convert(source, destination, *, encode):
            self.assertFalse(encode)
            Path(destination).write_text("G28\n;TYPE:Perimeter\n", encoding="utf-8")
        with patch("p2pp.bgcode_io._convert", side_effect=fake_convert):
            with self.assertRaisesRegex(RuntimeError, "missing ;LAYERHEIGHT"):
                read_gcode_lines(self.source)


if __name__ == "__main__":
    unittest.main()

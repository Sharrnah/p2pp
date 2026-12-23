"""Experimental, optional BGCode I/O for P2PP's Palette 2 accessory mode.

Uses Prusa's bgcode CLI, not a second implementation of its file format.
The existing P2PP processing pipeline always sees ordinary text G-code.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

MAGIC = b"GCDE"


def is_bgcode(path):
    """PrusaSlicer can use temporary names such as .bgcode.pp."""
    with open(path, "rb") as source:
        return source.read(len(MAGIC)) == MAGIC


def _converter():
    name = os.environ.get("P2PP_BGCODE", "bgcode")
    executable = shutil.which(name)
    if not executable:
        raise RuntimeError(
            "Binary G-code requires Prusa's bgcode executable. "
            "Install libbgcode's CLI or set P2PP_BGCODE to its path. "
            "Alternatively disable binary G-code in the slicer."
        )
    return executable


def _convert(source, destination, *, encode):
    """The official CLI writes its output next to the named input."""
    with tempfile.TemporaryDirectory(prefix="p2pp-bgcode-") as directory:
        root = Path(directory)
        staged = root / ("input.gcode" if encode else "input.bgcode")
        converted = staged.with_suffix(".bgcode" if encode else ".gcode")
        shutil.copyfile(source, staged)
        command = [_converter(), str(staged)]
        if encode:
            # Compression alone preserves inline comments as well.
            command.extend((
                "--gcode_encoding=0",
                "--gcode_compression=3",
                "--slicer_metadata_compression=1",
            ))
        try:
            subprocess.run(command, check=True, capture_output=True,
                           encoding="utf-8", errors="replace")
        except subprocess.CalledProcessError as error:
            detail = (error.stderr or error.stdout or str(error)).strip()
            raise RuntimeError(f"BGCode conversion failed: {detail}") from error
        if not converted.is_file() or converted.stat().st_size == 0:
            raise RuntimeError("BGCode converter produced no output")
        if is_bgcode(converted) != encode:
            raise RuntimeError("BGCode converter produced the wrong format")
        shutil.copyfile(converted, destination)


def read_gcode_lines(path, binary=None):
    """Decode before parsing; reject files missing required P2PP markers."""
    if binary is None:
        binary = is_bgcode(path)
    if not binary:
        with open(path, encoding="utf-8") as source:
            return source.readlines()
    with tempfile.TemporaryDirectory(prefix="p2pp-bgcode-read-") as directory:
        decoded = Path(directory) / "decoded.gcode"
        _convert(path, decoded, encode=False)
        lines = decoded.read_text(encoding="utf-8").splitlines(keepends=True)
    # This first implementation supports PrusaSlicer with the documented
    # P2PP layer-height configuration. A comment-stripped file is unsafe.
    if not any(line.lstrip().startswith(";LAYERHEIGHT ") for line in lines):
        raise RuntimeError(
            "Binary G-code is missing ;LAYERHEIGHT comments. "
            "Use the documented P2PP layer-change G-code and an encoding "
            "that preserves comments, or export ASCII G-code."
        )
    if not any(line.lstrip().startswith(";TYPE:") for line in lines):
        raise RuntimeError(
            "Binary G-code is missing ;TYPE: comments. "
            "Export with comments enabled, or use ASCII G-code."
        )
    return lines


@contextmanager
def output_stream(path, binary=False):
    """Write binary output only after successful conversion.

    If encoding or P2PP fails, neither a previously existing destination
    nor the in-place slicer input is replaced. Plain G-code behaves as
    before.
    """
    if not binary:
        with open(path, "wb") as stream:
            yield stream
        return
    target = Path(path).absolute()
    with tempfile.TemporaryDirectory(prefix=".p2pp-", dir=target.parent) as directory:
        ascii_path = Path(directory) / "output.gcode"
        binary_path = Path(directory) / "output.bgcode"
        with ascii_path.open("wb") as stream:
            yield stream
        _convert(ascii_path, binary_path, encode=True)
        if target.exists():
            shutil.copymode(target, binary_path)
        os.replace(binary_path, target)

"""Check the glibc requirements of a PyInstaller Linux onefile executable."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PyInstaller.archive.readers import CArchiveReader

BASELINE = (2, 31)


def check_elf(path: Path, label: str) -> list[str]:
    with path.open("rb") as stream:
        if stream.read(4) != b"\x7fELF":
            return []
    result = subprocess.run(
        ["readelf", "--version-info", "--wide", str(path)],
        check=True, capture_output=True, text=True,
    )
    needs = result.stdout.partition("Version needs section")[2]
    failures = []
    for name in sorted(set(re.findall(r"\bName:\s+(GLIBC_[^\s]+)", needs))):
        version = re.fullmatch(r"GLIBC_(\d+(?:\.\d+)+)", name)
        if not version or tuple(map(int, version.group(1).split("."))) > BASELINE:
            failures.append(f"{label}: {name}")
    return failures


def main() -> int:
    binary = Path(sys.argv[1])
    failures = check_elf(binary, binary.name)
    archive = CArchiveReader(str(binary))
    with tempfile.TemporaryDirectory() as temp_dir:
        extracted = Path(temp_dir) / "library"
        for name, entry in archive.toc.items():
            if entry[-1] != "b":
                continue
            data = archive.extract(name)
            if not data.startswith(b"\x7fELF"):
                continue
            extracted.write_bytes(data)
            failures.extend(check_elf(extracted, name))
    if failures:
        print("glibc requirements exceed 2.31 or use unrecognized symbols:", *failures, sep="\n", file=sys.stderr)
        return 1
    print("glibc requirements OK (<= 2.31)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

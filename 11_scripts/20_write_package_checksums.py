#!/usr/bin/env python3
"""Write a complete SHA-256 list for the final package contents."""
from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "PACKAGE_SHA256SUMS.txt"
SUBMISSION_OUT = ROOT / "14_submission_package/SHA256SUMS.txt"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    submission_root = ROOT / "14_submission_package"
    submission_files = [
        path for path in submission_root.rglob("*")
        if path.is_file() and path != SUBMISSION_OUT
    ]
    submission_lines = [
        f"{sha256(path)}  ./{path.relative_to(submission_root).as_posix()}"
        for path in sorted(submission_files)
    ]
    SUBMISSION_OUT.write_text("\n".join(submission_lines) + "\n", encoding="utf-8")
    print(f"Wrote {SUBMISSION_OUT.relative_to(ROOT)} with {len(submission_lines)} checksums")

    def is_runtime_artifact(path):
        parts = path.relative_to(ROOT).parts
        return (
            any(part.startswith(".venv") for part in parts)
            or ".matplotlib_cache" in parts
            or "__pycache__" in parts
            or parts[:2] == ("13_report", "logs")
        )

    files = [
        path for path in ROOT.rglob("*")
        if path.is_file()
        and path != OUT
        and not is_runtime_artifact(path)
    ]
    lines = [f"{sha256(path)}  ./{path.relative_to(ROOT).as_posix()}" for path in sorted(files)]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.name} with {len(lines)} checksums")


if __name__ == "__main__":
    main()

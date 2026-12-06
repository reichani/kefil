# SPDX-License-Identifier: Apache-2.0
"""Regenerate data/SHA256SUMS, the checksum manifest of every published table.

Run this only in a pull request that intentionally adds or changes a CSV under
data/ or benchmarks/, and say why in the pull request:

    python scripts/make_manifest.py

The file uses the format of `sha256sum`, with paths relative to the repository
root, so anyone can check a copy with `sha256sum -c data/SHA256SUMS`.
tests/test_data_integrity.py fails if a published table changes, appears or
disappears without the manifest being updated. Standard library only.
"""
from __future__ import annotations

import hashlib
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MANIFEST = os.path.join(ROOT, "data", "SHA256SUMS")
COVERED_DIRS = ("data", "benchmarks")


def published_tables() -> list[str]:
    """Repository-relative paths of every CSV under the covered folders."""
    found = []
    for top in COVERED_DIRS:
        for dirpath, _dirs, files in os.walk(os.path.join(ROOT, top)):
            for name in files:
                if name.lower().endswith(".csv"):
                    rel = os.path.relpath(os.path.join(dirpath, name), ROOT)
                    found.append(rel.replace(os.sep, "/"))
    return sorted(found)


def sha256(rel_path: str) -> str:
    h = hashlib.sha256()
    with open(os.path.join(ROOT, rel_path), "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    lines = [f"{sha256(p)}  {p}\n" for p in published_tables()]
    with open(MANIFEST, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(lines)
    print(f"wrote {os.path.relpath(MANIFEST, ROOT)} ({len(lines)} files)")


if __name__ == "__main__":
    main()

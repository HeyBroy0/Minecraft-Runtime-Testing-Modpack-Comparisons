#!/usr/bin/env python3
"""Stable content hash for a local server-pack directory."""
import hashlib
from pathlib import Path


def sha256_directory(root):
    """Hash relative directory/file names and file contents; reject symlinks."""
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError(f"Pack source is not a directory: {root}")
    digest = hashlib.sha256()
    entries = list(root.rglob("*"))
    for path in entries:
        if path.is_symlink():
            raise ValueError(f"Server pack may not contain symlinks: {path}")
    for path in sorted(entries, key=lambda item: item.relative_to(root).as_posix()):
        relative = path.relative_to(root).as_posix().encode("utf-8")
        digest.update(b"D" if path.is_dir() else b"F")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        if path.is_file():
            with path.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
    return digest.hexdigest()

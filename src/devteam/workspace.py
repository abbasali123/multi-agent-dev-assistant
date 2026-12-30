"""Validation of agent-generated files. Generated code is untrusted: paths, sizes and counts
are checked before anything touches the disk (sandbox, zip export, GitHub publish)."""

from __future__ import annotations

import posixpath
import re
from pathlib import Path

from devteam.config import Settings
from devteam.schemas import CodeBundle

ALLOWED_SUFFIXES = {".py", ".md", ".txt", ".toml", ".json", ".yml", ".yaml", ".cfg", ".ini"}
ALLOWED_DOTFILES = {".gitignore"}
RESERVED = {"pytest.ini", "conftest.py"}  # owned by the sandbox, not the model
_SAFE = re.compile(r"^[A-Za-z0-9_.\-/]+$")


def clean_path(raw: str) -> str:
    """Return a normalised relative POSIX path, or raise ValueError with the reason."""
    path = raw.strip().replace("\\", "/")
    if not path or len(path) > 200:
        raise ValueError("empty or too long")
    if path.startswith("/") or re.match(r"^[A-Za-z]:", path):
        raise ValueError("absolute path")
    norm = posixpath.normpath(path)
    if norm.startswith("..") or "/../" in f"/{norm}/" or norm == ".":
        raise ValueError("path traversal")
    if not _SAFE.match(norm):
        raise ValueError("unsupported characters")
    parts = norm.split("/")
    if any(p.startswith(".") and p not in ALLOWED_DOTFILES for p in parts):
        raise ValueError("hidden file")
    name = parts[-1]
    if name in RESERVED and len(parts) == 1:
        raise ValueError("reserved file name")
    if name not in ALLOWED_DOTFILES and Path(name).suffix not in ALLOWED_SUFFIXES:
        raise ValueError(f"file type '{Path(name).suffix or name}' not allowed")
    return norm


def merge_bundle(
    existing: dict[str, str], bundle: CodeBundle, settings: Settings
) -> tuple[dict[str, str], list[str], list[str]]:
    """Apply a bundle to the file map. Returns (new_files, written_paths, rejected_messages)."""
    files = dict(existing)
    written: list[str] = []
    rejected: list[str] = []
    for f in bundle.files:
        try:
            path = clean_path(f.path)
        except ValueError as exc:
            rejected.append(f"{f.path!r}: {exc}")
            continue
        if len(f.content.encode()) > settings.max_file_kb * 1024:
            rejected.append(f"{path}: larger than {settings.max_file_kb} KB")
            continue
        if path not in files and len(files) >= settings.max_files:
            rejected.append(f"{path}: file limit ({settings.max_files}) reached")
            continue
        files[path] = f.content
        written.append(path)
    return files, written, rejected


def write_tree(dest: Path, files: dict[str, str]) -> None:
    root = dest.resolve()
    for rel, content in files.items():
        target = (root / clean_path(rel)).resolve()
        if root not in target.parents:  # belt and braces against symlink/odd paths
            raise ValueError(f"refusing to write outside the workspace: {rel}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

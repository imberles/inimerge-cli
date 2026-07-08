"""Merge layered INI files so later layers override earlier keys."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

ROOT_SECTION = ""


class MergeError(Exception):
    """Raised when a layer cannot be parsed or written."""


@dataclass
class Document:
    """A single parsed INI layer."""

    path: Path
    sections: dict[str, dict[str, str]] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)


def _split_pair(path: Path, number: int, line: str) -> tuple[str, str]:
    cut = -1
    for mark in ("=", ":"):
        index = line.find(mark)
        if index != -1 and (cut == -1 or index < cut):
            cut = index
    if cut == -1:
        raise MergeError(f"{path}:{number}: expected key = value")
    key = line[:cut].strip()
    value = line[cut + 1 :].strip()
    if not key:
        raise MergeError(f"{path}:{number}: empty key")
    return key, value


def parse_document(path: Path) -> Document:
    """Parse one INI layer, keeping section and key order."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise MergeError(f"{path}: {exc.strerror or exc}") from exc
    document = Document(path=path)
    section = ROOT_SECTION
    document.sections[section] = {}
    document.order.append(section)
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line[0] in "#;":
            continue
        if line.startswith("["):
            if not line.endswith("]"):
                raise MergeError(f"{path}:{number}: unterminated section header")
            name = line[1:-1].strip()
            if not name:
                raise MergeError(f"{path}:{number}: empty section name")
            section = name
            document.sections.setdefault(name, {})
            if name not in document.order:
                document.order.append(name)
            continue
        key, value = _split_pair(path, number, line)
        document.sections[section][key] = value
    return document

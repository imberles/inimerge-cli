"""Merge layered INI files so later layers override earlier keys."""

from __future__ import annotations

import csv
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


@dataclass
class MergeResult:
    """The merged view plus provenance for every key."""

    sections: dict[str, dict[str, str]] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)
    origins: dict[tuple[str, str], Path] = field(default_factory=dict)
    overrides: list[str] = field(default_factory=list)

    def key_count(self) -> int:
        return sum(len(values) for values in self.sections.values())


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


def merge_documents(documents: list[Document]) -> MergeResult:
    """Merge layers left to right; the last writer of a key wins."""
    result = MergeResult()
    for document in documents:
        for section in document.order:
            target = result.sections.get(section)
            if target is None:
                target = {}
                result.sections[section] = target
                result.order.append(section)
            for key, value in document.sections[section].items():
                label = f"{section}.{key}" if section else key
                previous = result.origins.get((section, key))
                if previous is not None and target.get(key) != value:
                    result.overrides.append(label)
                target[key] = value
                result.origins[(section, key)] = document.path
    return result


def render(result: MergeResult) -> str:
    """Render the merged view with one key per line."""
    lines: list[str] = []
    for section in result.order:
        values = result.sections[section]
        if section == ROOT_SECTION:
            for key, value in values.items():
                lines.append(f"{key} = {value}")
            continue
        if lines:
            lines.append("")
        lines.append(f"[{section}]")
        for key, value in values.items():
            lines.append(f"{key} = {value}")
    return "\n".join(lines) + "\n"


def write_output(path: Path, text: str) -> None:
    try:
        path.write_text(text, encoding="utf-8")
    except OSError as exc:
        raise MergeError(f"{path}: {exc.strerror or exc}") from exc


def write_report(path: Path, result: MergeResult) -> int:
    """Write a CSV provenance report and return the number of rows."""
    rows = 0
    try:
        handle = path.open("w", encoding="utf-8", newline="")
    except OSError as exc:
        raise MergeError(f"{path}: {exc.strerror or exc}") from exc
    with handle:
        writer = csv.writer(handle)
        writer.writerow(["section", "key", "value", "source"])
        for section in result.order:
            for key, value in result.sections[section].items():
                writer.writerow([section, key, value, str(result.origins[(section, key)])])
                rows += 1
    return rows

"""Tests that imports between the parts of the application only go one way."""

import ast
from pathlib import Path

import factory

ROOT = Path(factory.__file__).parent

# What each folder may import from the package, besides itself. Top-level modules such as
# contracts.py are shared: every folder may use them, and they use no folder.
MAY_IMPORT: dict[str, set[str]] = {
    "sites": set(),
    "agents": {"sites"},
    "activities": {"agents", "sites"},
    "workflows": {"agents", "activities", "sites"},
}
ENTRY_POINTS = {"worker.py", "cli.py"}


def imported_parts(path: Path) -> set[str]:
    """Return the first name below `factory` of every import in a file."""
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path}: use absolute imports"
            names += [f"{node.module}.{alias.name}" for alias in node.names]
    return {name.split(".")[1] for name in names if name.startswith("factory.")}


def test_every_folder_has_a_rule() -> None:
    folders = {p.parent.name for p in ROOT.glob("*/__init__.py")}
    assert folders <= MAY_IMPORT.keys()


def test_imports_go_one_way() -> None:
    for path in ROOT.rglob("*.py"):
        part = path.relative_to(ROOT).parts[0]
        if part in ENTRY_POINTS:
            continue
        forbidden = MAY_IMPORT.keys() - MAY_IMPORT.get(part, set()) - {part}
        assert not imported_parts(path) & forbidden, f"{path} imports from a layer above it"

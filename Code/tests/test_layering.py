"""Enforce the stage layering in the study protocol.

The ablation study needs each pipeline stage to be swappable without touching another,
so imports between mef subpackages are restricted to the edges declared in ALLOWED.
Adding a subpackage means declaring its edges here first.
"""

import ast
import importlib
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[2] / "Code" / "mef"

# stage -> other stages it may import
ALLOWED: dict[str, frozenset[str]] = {
    "data": frozenset(),
    "fusion": frozenset(),
    "align": frozenset({"data"}),
    "metrics": frozenset({"data"}),
    "experiments": frozenset({"data", "align", "fusion", "metrics"}),
}

# The two methods under comparison share no code with each other.
METHOD_MODULES = ("mef.fusion.mertens", "mef.fusion.spd_mef")

STAGES = {p.name for p in PACKAGE.iterdir() if (p / "__init__.py").is_file()}
SOURCES = sorted(PACKAGE.rglob("*.py"))


def module_name(path: Path) -> str:
    parts = list(path.relative_to(PACKAGE.parent).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def imported_mef_modules(path: Path) -> set[str]:
    """Absolute names of every mef module or attribute imported by `path`."""
    module = module_name(path)
    package = module if path.name == "__init__.py" else module.rpartition(".")[0]
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")[: len(package.split(".")) - (node.level - 1)]
                target = ".".join(base + ([node.module] if node.module else []))
            else:
                target = node.module or ""
            found.add(target)
            found.update(f"{target}.{alias.name}" for alias in node.names)
    return {name for name in found if name == "mef" or name.startswith("mef.")}


def test_every_stage_is_declared():
    assert STAGES == set(ALLOWED), "declare the new stage's allowed imports in ALLOWED"


@pytest.mark.parametrize("stage", sorted(ALLOWED))
def test_stage_imports_cleanly(stage):
    importlib.import_module(f"mef.{stage}")


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: p.relative_to(PACKAGE).as_posix())
def test_imports_respect_layering(path):
    module = module_name(path)
    parts = module.split(".")
    own = parts[1] if len(parts) > 1 and parts[1] in STAGES else None
    allowed = ALLOWED[own] if own else frozenset()
    for imported in imported_mef_modules(path):
        target = imported.split(".")[1] if "." in imported else None
        if target in STAGES and target != own:
            assert target in allowed, (
                f"{module} imports {imported}, but {own or 'mef'} may only import "
                f"{sorted(allowed) or 'no other stage'}"
            )
        for method, other in (METHOD_MODULES, METHOD_MODULES[::-1]):
            if module.startswith(method):
                assert not imported.startswith(other), f"{module} imports {imported}"

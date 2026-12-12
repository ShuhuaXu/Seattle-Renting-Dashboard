"""Tests that keep source documentation complete and readable."""

import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "src" / "seattle_renting_dashboard"
TESTS = Path(__file__).resolve().parent
PYTHON_FOLDERS = (SOURCE, TESTS)


def documented_nodes(tree):
    """Return modules, classes, and functions that need docstrings."""
    yield tree
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node


def test_every_module_class_and_function_has_a_docstring():
    """Every Python module, class, and function should explain its purpose."""
    missing = []
    for folder in PYTHON_FOLDERS:
        for path in sorted(folder.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in documented_nodes(tree):
                if not ast.get_docstring(node):
                    missing.append(f"{path.name}:{getattr(node, 'lineno', 1)}")
    assert missing == []


def test_every_docstring_starts_with_a_short_plain_sentence():
    """The first docstring line should be short and easy to scan."""
    problems = []
    for folder in PYTHON_FOLDERS:
        for path in sorted(folder.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in documented_nodes(tree):
                first_line = ast.get_docstring(node).splitlines()[0]
                if len(first_line) > 88 or not first_line.endswith((".", "!", "?")):
                    problems.append(
                        f"{path.name}:{getattr(node, 'lineno', 1)}: {first_line}"
                    )
    assert problems == []

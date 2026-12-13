"""Tests that keep source documentation complete and readable."""

import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "src" / "seattle_renting_dashboard"
TESTS = Path(__file__).resolve().parent
PYTHON_FOLDERS = (SOURCE, TESTS)


def documented_nodes(tree, path):
    """Yield classes, functions, and modules other than package initializers."""
    if path.name != "__init__.py":
        yield tree
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node


def test_required_nodes_have_docstrings():
    """Required modules, classes, and functions explain their purpose."""
    missing = []
    for folder in PYTHON_FOLDERS:
        for path in sorted(folder.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in documented_nodes(tree, path):
                if not ast.get_docstring(node):
                    missing.append(f"{path.name}:{getattr(node, 'lineno', 1)}")
    assert missing == []


def test_every_docstring_starts_with_a_short_plain_sentence():
    """The first docstring line should be short and easy to scan."""
    problems = []
    for folder in PYTHON_FOLDERS:
        for path in sorted(folder.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in documented_nodes(tree, path):
                docstring = ast.get_docstring(node)
                if not docstring:
                    continue
                first_line = docstring.splitlines()[0]
                if len(first_line) > 88 or not first_line.endswith((".", "!", "?")):
                    problems.append(
                        f"{path.name}:{getattr(node, 'lineno', 1)}: {first_line}"
                    )
    assert problems == []

"""Strictly read-only inspector for Zoe sibling packages in zoe-monorepo."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

from .constants import SIBLING_TARGETS

_IGNORED_DIRS = frozenset(
    {
        "__pycache__",
        ".pytest_cache",
        ".venv",
        "venv",
        ".git",
        "node_modules",
    }
)
_CPP_SYMBOL_RE = re.compile(r"\b(?:struct|class)\s+([A-Za-z_][A-Za-z0-9_]*)")
_JS_CONST_RE = re.compile(
    r"\b(?:const|let|var|function|class)\s+([A-Za-z_][A-Za-z0-9_]*)"
)


def default_repo_root() -> Path:
    """Resolve zoe-monorepo root relative to this module."""
    return Path(__file__).resolve().parents[3]


def _safe_ast_value(node: ast.AST, *, depth: int = 0) -> Any:
    """Safely extract literal/simple numeric/MappingProxyType AST constants without eval."""
    if depth > 8:
        raise ValueError("AST nesting limit exceeded")
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (str, int, float, bool)) or node.value is None:
            return node.value
        raise ValueError("Unsupported constant type")
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        operand = _safe_ast_value(node.operand, depth=depth + 1)
        if isinstance(operand, (int, float)) and not isinstance(operand, bool):
            return +operand if isinstance(node.op, ast.UAdd) else -operand
        raise ValueError("Unary op requires numeric operand")
    if isinstance(node, ast.BinOp) and isinstance(
        node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)
    ):
        left = _safe_ast_value(node.left, depth=depth + 1)
        right = _safe_ast_value(node.right, depth=depth + 1)
        if (
            isinstance(left, (int, float))
            and not isinstance(left, bool)
            and isinstance(right, (int, float))
            and not isinstance(right, bool)
        ):
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if right != 0:
                return left / right
        raise ValueError("Binary op requires non-zero numeric operands")
    if isinstance(node, ast.Tuple):
        return [_safe_ast_value(elt, depth=depth + 1) for elt in node.elts]
    if isinstance(node, ast.List):
        return [_safe_ast_value(elt, depth=depth + 1) for elt in node.elts]
    if isinstance(node, ast.Dict):
        out: dict[str, Any] = {}
        for k_node, v_node in zip(node.keys, node.values):
            if k_node is None:
                raise ValueError("Dict unpacking not supported")
            key = _safe_ast_value(k_node, depth=depth + 1)
            out[str(key)] = _safe_ast_value(v_node, depth=depth + 1)
        return out
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id == "MappingProxyType" and len(node.args) == 1 and not node.keywords:
            return _safe_ast_value(node.args[0], depth=depth + 1)
        if node.func.id in {"frozenset", "set", "tuple", "list"} and len(node.args) == 1:
            return _safe_ast_value(node.args[0], depth=depth + 1)
    raise ValueError(f"Unsupported AST node: {type(node).__name__}")


def _inspect_python_file(
    py_path: Path, rel_path: str
) -> tuple[list[str], dict[str, Any]]:
    symbols: list[str] = []
    constants: dict[str, Any] = {}
    try:
        source = py_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=rel_path)
    except (OSError, SyntaxError):
        return symbols, constants

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not node.name.startswith("_"):
                symbols.append(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and not target.id.startswith("_"):
                    symbols.append(target.id)
                    if target.id.isupper():
                        try:
                            constants[target.id] = _safe_ast_value(node.value)
                        except ValueError:
                            pass
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            name = node.target.id
            if not name.startswith("_"):
                symbols.append(name)
                if name.isupper() and node.value is not None:
                    try:
                        constants[name] = _safe_ast_value(node.value)
                    except ValueError:
                        pass
    return symbols, constants


def inspect_sibling_package(
    target_rel: str,
    repo_root: str | Path | None = None,
) -> dict[str, Any]:
    """Inspect a single sibling package directory strictly read-only."""
    root = default_repo_root() if repo_root is None else Path(repo_root)
    target_dir = root / target_rel

    if not target_dir.exists() or not target_dir.is_dir():
        return {
            "target": target_rel,
            "path": str(target_dir),
            "present": False,
            "status": "not_present_in_repo",
            "read_only": True,
            "files_scanned": [],
            "python_files": [],
            "data_files": [],
            "symbols": [],
            "constants": {},
            "json_summaries": {},
            "notes": (
                "Target directory not present on disk; emit adapter contract "
                "without creating sibling files."
            ),
        }

    files_scanned: list[str] = []
    python_files: list[str] = []
    data_files: list[str] = []
    symbols: set[str] = set()
    constants: dict[str, Any] = {}
    json_summaries: dict[str, Any] = {}

    for path in sorted(target_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(target_dir).as_posix()
        parts = set(Path(rel).parts)
        if parts & _IGNORED_DIRS:
            continue
        files_scanned.append(rel)

        suffix = path.suffix.lower()
        if suffix == ".py" and not path.name.startswith("test_"):
            python_files.append(rel)
            file_syms, file_consts = _inspect_python_file(path, rel)
            symbols.update(file_syms)
            for k, v in file_consts.items():
                constants.setdefault(k, v)
        elif suffix == ".json":
            data_files.append(rel)
            try:
                parsed = json.loads(path.read_text(encoding="utf-8", errors="replace"))
                if isinstance(parsed, dict):
                    json_summaries[rel] = sorted(str(k) for k in parsed.keys())
            except Exception:
                pass
        elif suffix in {".hpp", ".h", ".cpp"}:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
                symbols.update(_CPP_SYMBOL_RE.findall(text))
            except OSError:
                pass
        elif suffix == ".js":
            data_files.append(rel)
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
                symbols.update(_JS_CONST_RE.findall(text))
            except OSError:
                pass
        elif suffix in {".obj", ".glb", ".stl"}:
            data_files.append(rel)

    return {
        "target": target_rel,
        "path": str(target_dir),
        "present": True,
        "status": "present",
        "read_only": True,
        "files_scanned": files_scanned,
        "python_files": python_files,
        "data_files": data_files,
        "symbols": sorted(symbols),
        "constants": constants,
        "json_summaries": json_summaries,
        "notes": "Inspected read-only via Path.exists(), ast.parse, and JSON/text scanning.",
    }


def inspect_all_siblings(
    repo_root: str | Path | None = None,
    *,
    targets: tuple[str, ...] = SIBLING_TARGETS,
) -> dict[str, dict[str, Any]]:
    """Inspect all configured Zoe sibling packages strictly read-only."""
    root = default_repo_root() if repo_root is None else Path(repo_root)
    return {
        target: inspect_sibling_package(target, repo_root=root)
        for target in targets
    }

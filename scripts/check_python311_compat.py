"""P70 — local guard against syntax that Python 3.11 (the CI interpreter) rejects.

The development machine runs Python 3.12 while GitHub Actions runs Python
3.11, so a construct that only 3.12 accepts compiles locally and breaks the
CI job. PEP 701 (f-string rework) is the observed case: a backslash or the
outer quote inside an f-string expression is a ``SyntaxError`` on 3.11.

The checker is **read-only**: it never touches a source file, it only writes
the report it was asked for.

What it reports
---------------
* ``fstring-backslash``      — a backslash inside an f-string expression
* ``fstring-quote-nesting``  — the outer quote reused inside the expression
* ``fstring-nested``         — an f-string nested in an f-string expression
* ``pep695-type-alias``      — ``type X = ...`` (3.12+)
* ``pep695-type-params``     — ``def f[T]()`` / ``class C[T]:`` (3.12+)
* ``syntax-error``           — the file does not even parse

Exit codes: ``0`` clean · ``1`` findings · ``2`` usage/IO error.
"""

from __future__ import annotations

import argparse
import ast
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATHS = ("scripts", "backend/tests", "backend/app")
DEFAULT_OUT = ROOT / "data" / "exports" / "analysis" / "python311_compat.json"

TYPE_ALIAS_RE = re.compile(r"^\s*type\s+[A-Za-z_]\w*\s*(?::[^=]+)?=")
TYPE_PARAM_DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s+[A-Za-z_]\w*\s*\[")
TYPE_PARAM_CLASS_RE = re.compile(r"^\s*class\s+[A-Za-z_]\w*\s*\[")

QUOTE_CHARS = ("'", '"')


def _string_token_parts(token_text: str) -> tuple[bool, str, bool, str]:
    """Split a STRING token into (is_fstring, quote, is_triple, content)."""
    prefix_end = 0
    while prefix_end < len(token_text) and token_text[prefix_end] not in QUOTE_CHARS:
        prefix_end += 1
    prefix = token_text[:prefix_end].lower()
    body = token_text[prefix_end:]
    if not body:
        return False, "", False, ""
    quote = body[0]
    triple = body.startswith(quote * 3)
    content = body[3:] if triple else body[1:]
    return "f" in prefix, quote, triple, content


def _scan_expression(
    content: str, start: int, quote: str, triple: bool
) -> tuple[list[str], int]:
    """Inspect one f-string expression; return (findings, end index)."""
    findings: list[str] = []
    index = start
    length = len(content)
    while index < length:
        char = content[index]
        if char == "\\":
            findings.append("fstring-backslash")
            index += 1
            continue
        if char in QUOTE_CHARS:
            # a string literal inside the expression (its prefix sits before the quote)
            literal_quote = char
            prefix_start = index
            while prefix_start > 0 and content[prefix_start - 1] in "rRbBuUfF":
                prefix_start -= 1
            prefix_is_literal = prefix_start == 0 or not (
                content[prefix_start - 1].isalnum() or content[prefix_start - 1] == "_"
            )
            nested_prefix = content[prefix_start:index].lower() if prefix_is_literal else ""
            index += 1
            while index < length:
                if content[index] == "\\":
                    findings.append("fstring-backslash")
                    index += 2
                    continue
                if content[index] == literal_quote:
                    index += 1
                    break
                index += 1
            if "f" in nested_prefix and literal_quote == quote and not triple:
                # a nested f-string that reuses the outer quote (3.12 only)
                findings.append("fstring-nested")
            if literal_quote == quote and not triple:
                findings.append("fstring-quote-nesting")
            continue
        if char == "{":
            # nested expression (dict, set, comprehension): scan it as well
            inner, end = _scan_expression(content, index + 1, quote, triple)
            findings.extend(inner)
            index = end
            continue
        if char == "}":
            return findings, index
        index += 1
    return findings, index


def scan_fstring(content: str, quote: str, triple: bool, start_line: int) -> list[dict[str, Any]]:
    """Return the findings of one f-string token."""
    findings: list[dict[str, Any]] = []
    index = 0
    length = len(content)
    while index < length:
        char = content[index]
        if char == "{" and index + 1 < length and content[index + 1] == "{":
            index += 2
            continue
        if char == "}" and index + 1 < length and content[index + 1] == "}":
            index += 2
            continue
        if char == "{":
            expression_start = index + 1
            found, end = _scan_expression(content, expression_start, quote, triple)
            if found:
                line = start_line + content.count("\n", 0, expression_start)
                for kind in dict.fromkeys(found):
                    findings.append({"kind": kind, "line": line})
            index = end + 1
            continue
        index += 1
    return findings


def scan_source(source: str, path: Path) -> list[dict[str, Any]]:
    """Return every 3.11-incompatible finding of one source file.

    The f-string scan goes through the AST (``ast.JoinedStr``) because Python
    3.12 tokenizes an f-string into ``FSTRING_*`` tokens instead of one
    ``STRING`` token (PEP 701) — a tokenizer-only scan would silently find
    nothing on the development interpreter.
    """
    findings: list[dict[str, Any]] = []
    # Python accepts a UTF-8 BOM in a source file (the tokenizer detects
    # utf-8-sig), but ast.parse on a str does not — strip it before parsing.
    if source.startswith("\ufeff"):
        source = source[1:]
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        return [{"kind": "syntax-error", "line": exc.lineno or 1, "message": exc.msg}]

    for number, line in enumerate(source.splitlines(), start=1):
        if TYPE_ALIAS_RE.match(line):
            findings.append({"kind": "pep695-type-alias", "line": number})
        elif TYPE_PARAM_DEF_RE.match(line) or TYPE_PARAM_CLASS_RE.match(line):
            findings.append({"kind": "pep695-type-params", "line": number})

    for node in ast.walk(tree):
        if not isinstance(node, ast.JoinedStr):
            continue
        segment = ast.get_source_segment(source, node)
        if not segment:
            continue
        _is_fstring, quote, triple, content = _string_token_parts(segment)
        for finding in scan_fstring(content, quote, triple, node.lineno):
            findings.append(
                {
                    "kind": finding["kind"],
                    "line": finding["line"],
                    "message": f"f-string at line {node.lineno}",
                }
            )

    unique: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    for finding in findings:
        key = (finding["kind"], finding["line"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(finding)
    return unique


def iter_python_files(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            files.extend(sorted(path.rglob("*.py")))
        elif path.is_file():
            files.append(path)
    return sorted(set(files))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paths", nargs="*", default=list(DEFAULT_PATHS))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args(argv)

    targets = [Path(item) if Path(item).is_absolute() else ROOT / item for item in args.paths]
    missing = [str(path) for path in targets if not path.exists()]
    if missing:
        print(f"ERROR: path not found: {', '.join(missing)}", file=sys.stderr)
        return 2

    files = iter_python_files(targets)
    report: dict[str, Any] = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "python": sys.version.split()[0],
        "paths": [str(path) for path in targets],
        "scanned_files": len(files),
        "findings": [],
    }
    for path in files:
        source = path.read_text(encoding="utf-8", errors="replace")
        for finding in scan_source(source, path):
            report["findings"].append(
                {
                    "file": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                    **finding,
                }
            )

    report["clean"] = not report["findings"]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({"scanned_files": report["scanned_files"], "findings": len(report["findings"])}))
    for finding in report["findings"]:
        print(f"  {finding['file']}:{finding['line']}: {finding['kind']} {finding.get('message', '')}".rstrip())
    print("PY311 COMPAT PASS" if report["clean"] else "PY311 COMPAT FAIL")
    return 0 if report["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

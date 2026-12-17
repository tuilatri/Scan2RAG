"""P70 — unit tests for the Python 3.11 compatibility guard."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_python311_compat as checker  # noqa: E402

CLEAN_SOURCE = '''
def add(a: int, b: int) -> int:
    """A clean helper."""
    return a + b


MESSAGE = f"sum = {add(1, 2)}"
TRIPLE = f"""multi
line {add(3, 4)}"""
'''


def _findings(source: str) -> list[dict]:
    return checker.scan_source(source, Path("sample.py"))


def test_clean_source_has_no_findings():
    assert _findings(CLEAN_SOURCE) == []


def test_backslash_in_fstring_expression_is_reported():
    # a real backslash inside the expression part (3.11 forbids it)
    source = 'VALUE = f"{name.replace(chr(124), ' + repr(chr(92)) + ')}"' + "\n"
    findings = _findings(source)
    assert "fstring-backslash" in {finding["kind"] for finding in findings}


def test_backslash_inside_expression_is_found():
    source = 'VALUE = f"{path.replace(' + repr("/") + ', ' + repr(chr(92)) + ')}"' + "\n"
    findings = _findings(source)
    assert "fstring-backslash" in {finding["kind"] for finding in findings}


def test_same_quote_nesting_is_reported():
    findings = _findings('VALUE = f"{data["key"]}"\n')
    assert "fstring-quote-nesting" in {finding["kind"] for finding in findings}


def test_triple_quoted_fstring_may_reuse_the_quote():
    source = 'VALUE = f"""{data["key"]}"""\n'
    kinds = {finding["kind"] for finding in _findings(source)}
    assert "fstring-quote-nesting" not in kinds


def test_nested_fstring_with_the_same_quote_is_reported():
    findings = _findings('VALUE = f"{f"' + "{inner}" + '"}"' + "\n")
    kinds = {finding["kind"] for finding in findings}
    assert "fstring-nested" in kinds
    assert "fstring-quote-nesting" in kinds


def test_nested_fstring_with_another_quote_is_allowed():
    # Python 3.11 accepts a nested f-string that does not reuse the outer quote
    source = "VALUE = f\"{f'{inner}'}\"\n"
    kinds = {finding["kind"] for finding in _findings(source)}
    assert "fstring-nested" not in kinds
    assert "fstring-quote-nesting" not in kinds


def test_pep695_type_alias_is_reported():
    findings = _findings("type Alias = int\n")
    assert "pep695-type-alias" in {finding["kind"] for finding in findings}


def test_pep695_type_parameters_are_reported():
    assert "pep695-type-params" in {f["kind"] for f in _findings("def pick[T](value: T) -> T:\n    return value\n")}
    assert "pep695-type-params" in {f["kind"] for f in _findings("class Box[T]:\n    pass\n")}


def test_plain_assignment_named_type_is_not_a_type_alias():
    assert _findings("type = 5\n") == []


def test_syntax_error_is_reported():
    findings = _findings("def broken(:\n")
    assert findings and findings[0]["kind"] == "syntax-error"


def test_main_reports_findings_and_writes_the_report(tmp_path):
    source = tmp_path / "bad.py"
    source.write_text('VALUE = f"{data["key"]}"\n', encoding="utf-8")
    out = tmp_path / "report.json"
    exit_code = checker.main(["--paths", str(source), "--out", str(out)])
    assert exit_code == 1
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["clean"] is False
    assert report["findings"]


def test_main_passes_on_a_clean_file(tmp_path):
    source = tmp_path / "ok.py"
    source.write_text("VALUE = 1\n", encoding="utf-8")
    out = tmp_path / "report.json"
    assert checker.main(["--paths", str(source), "--out", str(out)]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["clean"] is True
    assert report["scanned_files"] == 1


def test_missing_path_is_a_usage_error(tmp_path):
    out = tmp_path / "report.json"
    assert checker.main(["--paths", str(tmp_path / "nope"), "--out", str(out)]) == 2


def test_repository_scripts_and_tests_are_python311_compatible():
    files = checker.iter_python_files(
        [REPO_ROOT / "scripts", REPO_ROOT / "backend" / "tests", REPO_ROOT / "backend" / "app"]
    )
    assert files, "no python file found to scan"
    offenders: list[str] = []
    for path in files:
        source = path.read_text(encoding="utf-8", errors="replace")
        for finding in checker.scan_source(source, path):
            offenders.append(f"{path.relative_to(REPO_ROOT)}:{finding['line']}: {finding['kind']}")
    assert offenders == []

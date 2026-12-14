"""Read-only fidelity audit of the TT105 appendix (PDF pages 23-49).

For every appendix page the audit compares three things:

1. the runtime corpus (``data/processed/thông_tư_105.json``) — how many
   logical tables the page really holds and which score cells it carries;
2. the PaddleOCR-VL reference text kept in ``data/_backup/p29_vl_texts/`` —
   the score cells that should be there;
3. the consolidated Thông tư 88 corpus — whether the same numbered rows
   already exist there (tier A, owner verified), so the owner can rule on
   version precedence instead of the agent guessing.

The audit never writes to the corpus.  Exit code is 0 in report mode;
``--strict`` fails only on a real regression (an approved manifest entry whose
content sha256 no longer matches, or a page that lost its ADOPTED status
against a previous report).

Usage:
    backend/.venv/Scripts/python.exe scripts/audit_appendix_fidelity.py
    backend/.venv/Scripts/python.exe scripts/audit_appendix_fidelity.py --strict
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(ROOT / "scripts"))

from appendix_fidelity_core import (  # noqa: E402
    block_coverage,
    blocks_missing_separator,
    blocks_without_score_header,
    compare_scored_rows,
    is_score_value,
    normalize_name,
    parse_scored_rows,
    score_column_index_in_block,
    score_drift,
    sha256_text,
    split_table_blocks,
    table_runs,
)

RUNTIME = ROOT / "data/processed/thông_tư_105.json"
CONSOLIDATED = ROOT / "data/processed/thông_tư_88.json"
VL_DIR = ROOT / "data/_backup/p29_vl_texts"
MANIFEST = ROOT / "docs/quality/appendix_table_adoption.json"
DEFAULT_OUT = ROOT / "data/exports/analysis/appendix_fidelity_report.json"
PAGES = range(23, 50)
EMPTY_MARKERS = {"", "E", "—", "-"}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def page_nodes(nodes: list[dict], page: int) -> list[dict]:
    return [node for node in nodes if int(node.get("page_number") or 0) == page]


def table_nodes(nodes: list[dict], page: int) -> list[dict]:
    return [node for node in page_nodes(nodes, page) if str(node.get("level")) == "TABLE"]


def fragment_nodes(nodes: list[dict], page: int) -> list[dict]:
    return [node for node in page_nodes(nodes, page) if str(node.get("level")) != "TABLE"]


def vl_text_for(page: int) -> tuple[str | None, str | None]:
    path = VL_DIR / f"p{page}.txt"
    if not path.is_file():
        return None, None
    return path.read_text(encoding="utf-8").strip(), str(path.relative_to(ROOT)).replace("\\", "/")


def adopted_node_ids(tables: list[dict], vl_text: str | None, blocks: list[str]) -> list[dict]:
    """Table nodes whose content equals the whole VL text or one of its blocks."""
    if not vl_text:
        return []
    candidates = {vl_text.strip()} | {block.strip() for block in blocks}
    found: list[dict] = []
    for node in tables:
        content = str(node.get("content") or "").strip()
        if content in candidates:
            found.append(
                {"id": str(node.get("id")), "content_sha256": sha256_text(content)}
            )
    return found


def adopted_block_count(runs: list[dict], adopted: list[dict], tables: list[dict]) -> int:
    """How many score-bearing VL blocks an adopted corpus node already carries.

    A node is "adopted" when its content equals the whole VL page text or one
    of the VL blocks; a VL block is covered when such a node contains it.  The
    count is the adoption invariant of the page: a page is only `ADOPTED` when
    **every** score-bearing VL block is covered — adopting one block of a
    two-block page is not an adoption of the page.

    Instances are counted: two identical score-bearing blocks need two
    occurrences in adopted contents, so one node carrying a duplicated block
    cannot cover both copies.
    """
    adopted_ids = {item["id"] for item in adopted}
    adopted_contents = [
        str(node.get("content") or "").strip()
        for node in tables
        if str(node.get("id")) in adopted_ids
    ]
    needed = Counter(
        run["block"].strip()
        for run in runs
        if score_column_index_in_block(run["block"]) is not None
    )
    covered = 0
    for block_text, count in needed.items():
        supply = sum(content.count(block_text) for content in adopted_contents)
        covered += min(count, supply)
    return covered


def consolidated_row_index(nodes: list[dict]) -> dict[str, list[dict[str, Any]]]:
    """Map a numbered row to every TT88 table row carrying that number.

    The raw cells and the continuation rows are kept: the TT88 appendix mixes
    several layouts (the number sits on its own row on p53, sub-items carry
    their own score on p54), so the report shows the raw evidence instead of
    pretending the row was mapped exactly.
    """
    index: dict[str, list[dict[str, Any]]] = {}
    for node in nodes:
        if str(node.get("level")) != "TABLE":
            continue
        metadata = node.get("metadata") or {}
        content = str(node.get("content") or "")
        for row in parse_scored_rows(content):
            index.setdefault(row["tt"], []).append(
                {
                    "node_id": str(node.get("id")),
                    "page": node.get("page_number"),
                    "tier": metadata.get("source_tier"),
                    "verification_status": metadata.get("verification_status"),
                    "name": row["name"],
                    "score": row["score"],
                    "continuations": row["continuations"],
                }
            )
    return index


def _tt88_score_candidates(match: dict[str, Any]) -> list[str]:
    """Scores attached to a TT88 row (its own score plus its continuations)."""
    values = [match.get("score", "")]
    values += [item.get("score", "") for item in match.get("continuations", [])]
    return [value for value in values if is_score_value(value)]


def _tt88_name_hit(match: dict[str, Any], name: str) -> bool:
    """True when the disease name appears in the TT88 row or its continuations."""
    wanted = normalize_name(name)
    if not wanted:
        return False
    cells = [match.get("name", "")]
    cells += [item.get("name", "") for item in match.get("continuations", [])]
    return any(wanted in normalize_name(cell) or normalize_name(cell) in wanted for cell in cells if cell)


def consolidated_coverage(vl_text: str | None, index: dict[str, list[dict[str, Any]]]) -> dict:
    """How many VL rows already exist in the consolidated TT88 tables."""
    if not vl_text:
        return {
            "rows": 0,
            "rows_found": 0,
            "rows_with_name_match": 0,
            "rows_with_score": 0,
            "rows_with_matching_score": 0,
            "unmapped_rows": [],
        }
    rows = parse_scored_rows(vl_text)
    found = 0
    name_matches = 0
    with_score = 0
    matching_score = 0
    unmapped: list[dict[str, str]] = []
    for row in rows:
        matches = index.get(row["tt"], [])
        if not matches:
            unmapped.append({"tt": row["tt"], "name": row["name"]})
            continue
        found += 1
        if any(_tt88_name_hit(match, row["name"]) for match in matches):
            name_matches += 1
        candidates = {value for match in matches for value in _tt88_score_candidates(match)}
        if candidates:
            with_score += 1
        if is_score_value(row["score"]) and row["score"] in candidates:
            matching_score += 1
    return {
        "rows": len(rows),
        "rows_found": found,
        "rows_with_name_match": name_matches,
        "rows_with_score": with_score,
        "rows_with_matching_score": matching_score,
        "unmapped_rows": unmapped,
    }


def audit_page(nodes: list[dict], page: int, index: dict[str, list[dict[str, Any]]]) -> dict:
    """Audit one appendix page."""
    tables = table_nodes(nodes, page)
    fragments = fragment_nodes(nodes, page)
    vl_text, vl_source = vl_text_for(page)
    # Every table run of the VL reference, including the ones whose header is
    # directly followed by the data rows (no separator): a table the parser
    # cannot see has no point value in any metric.
    runs = table_runs(vl_text) if vl_text else []
    blocks = [run["block"] for run in runs]
    separator_blocks = split_table_blocks(vl_text) if vl_text else []
    # A blank line between two nodes keeps their boundary: two tables of the
    # same page must stay two runs, otherwise the parser merges them into one
    # table and the diagnostics of the second table disappear.
    corpus_text = "\n\n".join(str(node.get("content") or "") for node in tables)
    drift = score_drift(vl_text, corpus_text) if vl_text else None
    rows = compare_scored_rows(vl_text, corpus_text) if vl_text else None
    coverage = block_coverage([str(node.get("content") or "") for node in tables], blocks)
    adopted = adopted_node_ids(tables, vl_text, separator_blocks)
    logical_tables = len(tables) + (1 if fragments else 0)
    vl_skipped_blocks = blocks_without_score_header(vl_text) if vl_text else []
    corpus_skipped_blocks = blocks_without_score_header(corpus_text) if corpus_text else []
    vl_missing_separator = blocks_missing_separator(vl_text) if vl_text else []
    corpus_missing_separator = blocks_missing_separator(corpus_text) if corpus_text else []
    scored_blocks = sum(
        1 for run in runs if score_column_index_in_block(run["block"]) is not None
    )
    adopted_blocks = adopted_block_count(runs, adopted, tables)
    # The adoption invariant of the page: every score-bearing VL block is
    # carried by an adopted node.
    fully_adopted = bool(scored_blocks) and adopted_blocks == scored_blocks
    # A page is only ADOPTED when the corpus carries the reference completely:
    # no missing point value, no missing / mismatched / ambiguous row and no
    # point value the reference does not have.
    no_drift = bool(
        drift
        and rows
        and not drift["missing_point_values"]
        and not drift["extra_point_values"]
        and not rows["missing_rows_count"]
        and not rows["mismatched_rows_count"]
        and not rows["ambiguous_rows_count"]
        and not rows["extra_occurrences_count"]
    )

    if not tables:
        status = "OCR_ONLY"
    elif fully_adopted and no_drift:
        status = "ADOPTED"
    elif (drift and drift["missing_point_values"]) or (
        rows
        and (
            rows["missing_rows_count"]
            or rows["mismatched_rows_count"]
            or rows["ambiguous_rows_count"]
        )
    ):
        status = "PARTIAL"
    else:
        status = "SCORES_PRESENT"

    return {
        "page": page,
        "status": status,
        "multi_table": logical_tables > 1 or len(runs) > 1,
        "logical_tables": logical_tables,
        "corpus": {
            "table_nodes": [str(node.get("id")) for node in tables],
            "fragment_nodes": len(fragments),
        },
        "vl": {
            "source": vl_source,
            "blocks": len(runs),
            "scored_blocks": scored_blocks,
            "adopted_blocks": adopted_blocks,
            "score_cells": drift["vl_score_cells"] if drift else 0,
            "point_values": drift["vl_point_values"] if drift else 0,
        },
        "coverage": coverage,
        "header_diagnostics": {
            "vl_blocks_without_score_header": vl_skipped_blocks,
            "corpus_blocks_without_score_header": corpus_skipped_blocks,
            "vl_blocks_missing_separator": vl_missing_separator,
            "corpus_blocks_missing_separator": corpus_missing_separator,
        },
        "drift": drift,
        "rows": rows,
        "adopted_nodes": adopted,
        "tt88": consolidated_coverage(vl_text, index),
    }


def manifest_failures(manifest_path: Path) -> list[str]:
    """Approved manifest entries whose corpus content no longer matches."""
    if not manifest_path.is_file():
        return []
    manifest = load_json(manifest_path)
    runtime_nodes = load_json(RUNTIME)["nodes"]
    by_id = {str(node.get("id")): node for node in runtime_nodes}
    failures: list[str] = []
    for entry in manifest.get("entries", []):
        if str(entry.get("status")) != "approved":
            continue
        node_id = str(entry.get("target_node_id") or "")
        node = by_id.get(node_id)
        if node is None:
            failures.append(f"{entry.get('id')}: approved node {node_id} missing from corpus")
            continue
        expected = str(entry.get("content_sha256") or "")
        actual = sha256_text(str(node.get("content") or "").strip())
        if actual != expected:
            failures.append(f"{entry.get('id')}: {node_id} sha256 {actual[:12]} != {expected[:12]}")
    return failures


def write_baseline(report_pages: list[dict], baseline_path: Path) -> str:
    """Write the measured appendix state as the signed baseline.

    The baseline is a deliberate artifact: it is written by an explicit
    command (never by a gate run), reviewed in the diff and pinned by its
    digest in ``kit.config.json``.  Writing it is the first half of a corpus
    change; the owner signs the other half.
    """
    pages = []
    for page in report_pages:
        entry = {
            "page": int(page["page"]),
            "status": str(page["status"]),
            "adopted_nodes": [
                {
                    "id": str(node.get("id")),
                    "content_sha256": str(node.get("content_sha256") or ""),
                }
                for node in page.get("adopted_nodes", [])
            ],
        }
        if entry["status"] == "ADOPTED":
            # The adoption invariant of the page: every score-bearing VL block
            # must be carried by an adopted node.
            entry["vl_scored_blocks"] = int(page["vl"]["scored_blocks"])
            entry["adopted_blocks"] = int(page["vl"]["adopted_blocks"])
        pages.append(entry)
    payload = {
        "version": 3,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "scripts/audit_appendix_fidelity.py",
        "note": (
            "Baseline có ký của trạng thái appendix TT105 (trang 23-49). Mỗi trang ghi trạng thái "
            "đo được; mỗi node đã adopt ghi sha256 nội dung; mỗi trang ADOPTED ghi thêm **bất biến "
            "adopt** (số bảng VL có cột điểm và số bảng đã được adopt — phải bằng nhau). Gate "
            "`appendix-fidelity` chạy `--strict` với file này và với digest của file được ghim trong "
            "`kit.config.json` (`--baseline-sha256`): một trang ADOPTED mất trạng thái, một node đã "
            "adopt đổi nội dung, một trang bị xoá khỏi baseline, một trang giả được thêm vào, hay "
            "baseline bị làm yếu (hạ trạng thái, xoá node) là fail. Cập nhật file này là một hành "
            "động có chủ đích (sau khi owner ký thay đổi corpus), không tự động — và phải cập nhật "
            "digest trong `kit.config.json` cùng lúc."
        ),
        "pages": pages,
    }
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    baseline_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return hashlib.sha256(baseline_path.read_bytes()).hexdigest()


def baseline_failures(
    report_pages: list[dict],
    baseline_path: Path | None,
    expected_sha256: str | None = None,
) -> list[str]:
    """Pages that were ADOPTED in the signed baseline and are no longer.

    The baseline is a committed artifact (``docs/quality/appendix_fidelity_baseline.json``):
    it records the status of every appendix page and the sha256 of every
    adopted node, so a silent content change under an adopted page fails the
    gate instead of passing unnoticed.

    The baseline is also checked against the digest pinned in the gate
    configuration (``--baseline-sha256``) and for completeness: the baseline
    must list **exactly** the measured pages (a page removed, a page added or
    a status downgraded must not be able to silence the gate), and every
    ADOPTED page must keep its adoption invariant (every score-bearing VL
    block covered by an adopted node).
    """
    if baseline_path is None or not baseline_path.is_file():
        if expected_sha256:
            return [f"baseline {baseline_path} is missing but its digest is pinned"]
        return []
    failures: list[str] = []
    if expected_sha256:
        actual_digest = hashlib.sha256(baseline_path.read_bytes()).hexdigest()
        if actual_digest != expected_sha256:
            failures.append(
                f"baseline {baseline_path.name} digest {actual_digest[:12]} != "
                f"pinned {expected_sha256[:12]}"
            )
    try:
        baseline = load_json(baseline_path)
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as error:
        # A corrupt baseline is a gate failure with a message, not a traceback:
        # the strict gate must stay readable (and exit 1) on any bad input.
        failures.append(f"baseline {baseline_path.name} cannot be read as JSON: {error}")
        return failures
    if not isinstance(baseline, dict) or not isinstance(baseline.get("pages"), list):
        failures.append(f"baseline {baseline_path.name} has no 'pages' list")
        return failures
    pages = baseline.get("pages", [])
    previous: dict[int, dict] = {}
    for entry in pages:
        raw_page = entry.get("page") if isinstance(entry, dict) else None
        try:
            number = int(raw_page)
        except (TypeError, ValueError):
            failures.append(f"baseline lists a page without a numeric 'page': {entry!r}")
            continue
        if number in previous:
            failures.append(f"baseline lists page {number} twice")
            continue
        previous[number] = entry
        status = str(entry.get("status") or "")
        if status not in {"ADOPTED", "PARTIAL", "SCORES_PRESENT", "OCR_ONLY"}:
            failures.append(f"baseline page {number} has an unknown status {status!r}")
        nodes = entry.get("adopted_nodes", [])
        if status == "ADOPTED":
            if not nodes:
                failures.append(f"baseline page {number} is ADOPTED without an adopted node")
            scored_blocks = entry.get("vl_scored_blocks")
            adopted_blocks = entry.get("adopted_blocks")
            if scored_blocks is None or adopted_blocks is None:
                failures.append(
                    f"baseline page {number} is ADOPTED without the adoption invariant "
                    "(vl_scored_blocks / adopted_blocks)"
                )
            elif int(adopted_blocks) != int(scored_blocks):
                failures.append(
                    f"baseline page {number} is ADOPTED with {adopted_blocks} adopted of "
                    f"{scored_blocks} score-bearing VL blocks"
                )
        for node in nodes:
            digest = str(node.get("content_sha256") or "")
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                failures.append(
                    f"baseline page {number} node {node.get('id')} has an invalid sha256"
                )

    measured = {int(page["page"]) for page in report_pages}
    for number in sorted(measured - set(previous)):
        failures.append(f"page {number} is measured but the baseline does not list it")
    for number in sorted(set(previous) - measured):
        failures.append(f"baseline lists page {number} which is not measured")

    for page in report_pages:
        number = int(page["page"])
        before = previous.get(number)
        if page.get("status") == "ADOPTED":
            if before is None:
                failures.append(f"page {number} is ADOPTED but the baseline does not list it")
            elif str(before.get("status")) != "ADOPTED":
                failures.append(
                    f"page {number} is ADOPTED but the baseline says {before.get('status')}"
                )
            elif not before.get("adopted_nodes"):
                failures.append(
                    f"page {number} is ADOPTED but the baseline lists no adopted node"
                )
            else:
                # The adoption invariant must hold on both sides: the measured
                # page covers every score-bearing VL block, and the baseline
                # records the same two numbers.
                measured_scored = int(page.get("vl", {}).get("scored_blocks") or 0)
                measured_adopted = int(page.get("vl", {}).get("adopted_blocks") or 0)
                if measured_adopted != measured_scored:
                    failures.append(
                        f"page {number} is ADOPTED but covers {measured_adopted} of "
                        f"{measured_scored} score-bearing VL blocks"
                    )
                if (
                    before.get("vl_scored_blocks") is None
                    or int(before.get("vl_scored_blocks") or 0) != measured_scored
                    or int(before.get("adopted_blocks") or 0) != measured_adopted
                ):
                    failures.append(
                        f"page {number} adoption invariant changed "
                        f"({before.get('adopted_blocks')}/{before.get('vl_scored_blocks')} "
                        f"!= {measured_adopted}/{measured_scored})"
                    )
        if not before:
            continue
        if before.get("status") == "ADOPTED" and page.get("status") != "ADOPTED":
            failures.append(f"page {number}: ADOPTED -> {page.get('status')}")
        expected_nodes = {
            str(node.get("id")): str(node.get("content_sha256") or "")
            for node in before.get("adopted_nodes", [])
        }
        current_nodes = {
            str(node.get("id")): str(node.get("content_sha256") or "")
            for node in page.get("adopted_nodes", [])
        }
        for node_id, expected_sha in expected_nodes.items():
            actual_sha = current_nodes.get(node_id)
            if actual_sha is None:
                failures.append(f"page {number}: adopted node {node_id} is gone")
            elif expected_sha and actual_sha != expected_sha:
                failures.append(
                    f"page {number}: adopted node {node_id} content changed "
                    f"({actual_sha[:12]} != {expected_sha[:12]})"
                )
    return failures


def build_report(pages: list[int]) -> dict:
    """Build the full audit report for the requested pages."""
    runtime_nodes = load_json(RUNTIME)["nodes"]
    consolidated_nodes = load_json(CONSOLIDATED)["nodes"]
    index = consolidated_row_index(consolidated_nodes)
    report_pages = [audit_page(runtime_nodes, page, index) for page in pages]

    statuses: dict[str, int] = {}
    for page in report_pages:
        statuses[page["status"]] = statuses.get(page["status"], 0) + 1
    missing_values = sum(
        page["drift"]["missing_point_values"] for page in report_pages if page["drift"]
    )
    extra_values = sum(
        page["drift"]["extra_point_values"] for page in report_pages if page["drift"]
    )
    blocks_total = sum(page["coverage"]["blocks"] for page in report_pages)
    blocks_covered = sum(page["coverage"]["covered"] for page in report_pages)
    missing_rows = sum(page["rows"]["missing_tt_groups"] for page in report_pages if page["rows"])
    mismatched_rows = sum(page["rows"]["mismatched_tt_groups"] for page in report_pages if page["rows"])
    ambiguous_rows = sum(page["rows"]["ambiguous_tt_groups"] for page in report_pages if page["rows"])
    matched_rows = sum(page["rows"]["matched_tt_groups"] for page in report_pages if page["rows"])
    extra_rows = sum(page["rows"]["extra_tt_groups"] for page in report_pages if page["rows"])

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "documents": {
            "runtime": str(RUNTIME.relative_to(ROOT)).replace("\\", "/"),
            "consolidated": str(CONSOLIDATED.relative_to(ROOT)).replace("\\", "/"),
            "vl_reference_dir": str(VL_DIR.relative_to(ROOT)).replace("\\", "/"),
        },
        "metric_semantics": {
            "status": (
                "**ADOPTED** only when every score-bearing VL block of the page is carried by a "
                "corpus node whose content equals that block (or the whole VL page text) **and** "
                "the drift is empty on both sides (no missing/extra point value, no "
                "missing/mismatched/ambiguous/extra scored row).  A page where only one of "
                "several blocks was adopted is **never** ADOPTED — it is PARTIAL while point "
                "values are missing.  SCORES_PRESENT means the corpus carries point values "
                "but they do not match the reference fully (or the adoption invariant is not "
                "met); OCR_ONLY means the page has no corpus table node at all.  Corpus-only "
                "scored rows (extra_tt_groups) are reported and block ADOPTED, but by "
                "themselves they do not make a page PARTIAL (PARTIAL follows the VL -> corpus "
                "direction: missing point values / missing, mismatched or ambiguous rows)."
            ),
            "vl_scored_rows": (
                "score-bearing row entries of the VL reference: every numbered row that "
                "carries its own point value **plus** every sub-item (continuation row) that "
                "carries its own point value.  Measured on TT105 p23-49: 747 = 56 numbered "
                "rows with their own point value + 691 scored sub-items, over 198 numbered "
                "rows that carry at least one point value (their own or a sub-item's).  It "
                "is not a count of numbered TT rows."
            ),
            "score_cells": (
                "non-empty cells of the score column (the empty-cell marker `E` and the "
                "explanatory text included)"
            ),
            "point_values": (
                "score-column cells that carry a point value (is_score_value): a one- or "
                "two-digit number, an optional `T` suffix and an optional `4-5-6` range.  The "
                "June-2026 VL reference only contains values 0-6, but a value outside that "
                "range (e.g. `12`) is still a point value by the regex — the metric does not "
                "hard-code the 1-6 range of the appendix."
            ),
            "missing_point_values": (
                "point values present in the VL reference and absent from the corpus, "
                "compared on the canonical value (normalize_score_value): `6.` = `6`, "
                "`4 - 5 - 6` = `4-5-6`"
            ),
            "matched_tt_groups": "TT groups whose score chain is identical on both sides",
            "missing_tt_groups": "TT groups of the VL reference absent from the corpus",
            "mismatched_tt_groups": "TT groups whose score chain differs (real drift)",
            "ambiguous_tt_groups": (
                "TT groups with several rows where the scores moved between rows: the "
                "overall multiset is identical, so the evidence cannot say which row changed"
            ),
            "extra_tt_groups": (
                "TT groups whose corpus carries a scored row the VL reference does not have; "
                "reported and blocks ADOPTED (ADOPTED requires an empty drift on both "
                "sides), but by itself it does not make a page PARTIAL (PARTIAL follows the "
                "VL -> corpus direction)"
            ),
            "vl_table_blocks": (
                "table runs of the VL reference, including the ones whose header is directly "
                "followed by the data rows (no separator).  A separator-less run whose first "
                "cell is a number is a continuation of the previous table, not a table, and "
                "is never counted here."
            ),
            "adopted_blocks": (
                "score-bearing VL blocks of the page that an adopted corpus node already "
                "carries (a node whose content equals the VL block or the whole VL page "
                "text).  ADOPTED requires adopted_blocks == vl_scored_blocks."
            ),
            "blocks_missing_separator": (
                "table runs without the markdown separator row: measured, but never adopted "
                "as they are (the adoption contract needs one header + one separator).  The "
                "score column of such a run is selected with the pipeline rule (every line "
                "of the block is scanned), so a separator-less table with a recognisable "
                "score column is measured."
            ),
            "score_column_selection": (
                "the score column is the one the ingestion pipeline selects "
                "(app.ingestion.table_structure.extract_score_rows): scanning every table "
                "line of the block, the first cell whose folded form contains a header hint.  "
                "The audit's score_column_index_in_block is that rule; a test pins it on real "
                "blocks."
            ),
            "corpus_table_boundary": (
                "corpus fragments are joined with a blank line between table nodes, so two "
                "tables of one page stay two runs.  Joining them without the blank line would "
                "merge the second table into the first one."
            ),
            "tt88.rows_with_score": (
                "VL rows whose TT88 counterpart group carries at least one point value "
                "(any row or continuation of that TT)"
            ),
            "tt88.rows_with_matching_score": (
                "VL rows whose own score value appears among the point values of the TT88 group"
            ),
        },
        "summary": {
            "pages": len(report_pages),
            "statuses": statuses,
            "multi_table_pages": [page["page"] for page in report_pages if page["multi_table"]],
            "vl_score_cells": sum(page["vl"]["score_cells"] for page in report_pages),
            "corpus_score_cells": sum(
                page["drift"]["corpus_score_cells"] for page in report_pages if page["drift"]
            ),
            "vl_point_values": sum(page["vl"]["point_values"] for page in report_pages),
            "corpus_point_values": sum(
                page["drift"]["corpus_point_values"] for page in report_pages if page["drift"]
            ),
            "missing_point_values": missing_values,
            "extra_point_values": extra_values,
            "vl_table_blocks": blocks_total,
            "covered_table_blocks": blocks_covered,
            "vl_scored_blocks": sum(page["vl"]["scored_blocks"] for page in report_pages),
            "vl_blocks_without_score_header": sum(
                len(page["header_diagnostics"]["vl_blocks_without_score_header"])
                for page in report_pages
            ),
            "corpus_blocks_without_score_header": sum(
                len(page["header_diagnostics"]["corpus_blocks_without_score_header"])
                for page in report_pages
            ),
            "vl_blocks_missing_separator": sum(
                len(page["header_diagnostics"]["vl_blocks_missing_separator"])
                for page in report_pages
            ),
            "corpus_blocks_missing_separator": sum(
                len(page["header_diagnostics"]["corpus_blocks_missing_separator"])
                for page in report_pages
            ),
            "vl_scored_rows": sum(page["rows"]["vl_scored_rows"] for page in report_pages if page["rows"]),
            "matched_tt_groups": matched_rows,
            "missing_tt_groups": missing_rows,
            "mismatched_tt_groups": mismatched_rows,
            "ambiguous_tt_groups": ambiguous_rows,
            "extra_tt_groups": extra_rows,
        },
        "pages": report_pages,
    }


def print_summary(report: dict) -> None:
    """Print the human-readable audit table."""
    summary = report["summary"]
    print(f"appendix fidelity: {summary['pages']} pages (TT105 p23-p49)")
    print(f"  statuses: {summary['statuses']}")
    print(
        f"  score column: VL {summary['vl_score_cells']} cells / {summary['vl_point_values']} points "
        f"| corpus {summary['corpus_score_cells']} cells / {summary['corpus_point_values']} points "
        f"| missing {summary['missing_point_values']} | extra {summary['extra_point_values']}"
    )
    print(
        f"  scored rows: VL {summary['vl_scored_rows']} | TT groups matched {summary['matched_tt_groups']} "
        f"| missing {summary['missing_tt_groups']} | mismatched {summary['mismatched_tt_groups']} "
        f"| ambiguous {summary['ambiguous_tt_groups']} | extra {summary['extra_tt_groups']}"
    )
    print(
        f"  VL table blocks: {summary['vl_table_blocks']} (scored {summary['vl_scored_blocks']}) "
        f"| covered by corpus {summary['covered_table_blocks']}"
    )
    print(
        f"  blocks without a score header: VL {summary['vl_blocks_without_score_header']} "
        f"| corpus {summary['corpus_blocks_without_score_header']}"
    )
    print(
        f"  blocks without a separator: VL {summary['vl_blocks_missing_separator']} "
        f"| corpus {summary['corpus_blocks_missing_separator']}"
    )
    print(f"  multi-table pages: {summary['multi_table_pages']}")
    print("  page  status      tables  blocks  covered  cells  rows!  rows<>  ambig  tt88 found/name")
    for page in report["pages"]:
        drift = page["drift"] or {}
        rows = page["rows"] or {}
        tt88 = page["tt88"]
        print(
            f"  {page['page']:>4}  {page['status']:<9}  {page['logical_tables']:>6}  "
            f"{page['coverage']['blocks']:>6}  {page['coverage']['covered']:>7}  "
            f"{drift.get('missing_point_values', 0):>5}  {rows.get('missing_rows_count', 0):>6}  "
            f"{rows.get('mismatched_rows_count', 0):>6}  {rows.get('ambiguous_rows_count', 0):>5}  "
            f"{tt88['rows_found']}/{tt88['rows']} {tt88['rows_with_name_match']}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", default=None, help="comma-separated pages (default: 23-49)")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="report path (JSON)")
    parser.add_argument("--strict", action="store_true", help="fail on a real regression only")
    parser.add_argument("--baseline", default=None, help="previous report to compare ADOPTED pages with")
    parser.add_argument(
        "--baseline-sha256",
        default=None,
        help="digest the baseline file must have (pinned in the gate configuration)",
    )
    parser.add_argument(
        "--write-baseline",
        default=None,
        help="write the measured state as the baseline and print its digest (deliberate action)",
    )
    parser.add_argument("--manifest", default=str(MANIFEST), help="adoption manifest to verify")
    args = parser.parse_args()

    pages = (
        [int(part) for part in str(args.pages).split(",") if part.strip()]
        if args.pages
        else list(PAGES)
    )
    report = build_report(pages)
    print_summary(report)

    if args.write_baseline:
        digest = write_baseline(report["pages"], Path(args.write_baseline))
        print(f"baseline written: {args.write_baseline}")
        print(f"baseline sha256: {digest}")
        print("pin this digest in kit.config.json (--baseline-sha256) in the same commit")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"report: {out_path}")

    if not args.strict:
        return 0

    failures = manifest_failures(Path(args.manifest))
    failures += baseline_failures(
        report["pages"],
        Path(args.baseline) if args.baseline else None,
        str(args.baseline_sha256).strip().lower() if args.baseline_sha256 else None,
    )
    if failures:
        print("APPENDIX FIDELITY FAILED:")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print("APPENDIX FIDELITY PASS: no regression on adopted pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

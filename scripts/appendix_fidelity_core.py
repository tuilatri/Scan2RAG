"""Pure helpers for appendix table fidelity checks (TT105 / TT88 appendix).

No file I/O in this module: every function takes text and returns plain data
so unit tests can run without the gitignored corpus.

The parsing rules mirror ``app.evaluation.ocr_vision_auditor`` (score column
detected from the header term) because the same tables must satisfy the
``score-review`` gate: one header + one separator per table node and a
uniform cell count on every row.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter
from typing import Any

# Score-column header detection.
#
# The hint set and the folding algorithm are the ones of
# ``app.ingestion.table_structure`` — the ingestion pipeline — so the audit
# and the pipeline agree on which column carries the score.  An exact match on
# "điểm" alone skips the OCR variants the pipeline can read ("Điêm", "Diêm",
# "Dié", "Diểm") and hides real rows from the comparison.  The audit must not
# recognise a score column the pipeline ignores either: that would create a
# drift the pipeline never sees.
HEADER_HINTS = ("diem", "điem", "iem", "dim", "đim", "die", "ieam")
EMPTY_MARKERS = {"", "E", "—", "-"}
_SEPARATOR_CELL = re.compile(r"^:?-{2,}:?$")
# Same rule as audit_processed_data.extract_numbers: the T suffix and the
# percent sign belong to the token, so "4T" never equals "4".
_NUMBER_TOKEN = re.compile(r"\b\d+(?:\.\d+)?(?:[Tt]|%)?")


def sha256_text(text: str) -> str:
    """Byte-exact sha256 of the UTF-8 text (no normalisation)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def split_cells(line: str) -> list[str]:
    """Split a markdown table row into stripped cells."""
    stripped = line.strip()
    if not stripped.startswith("|"):
        return [stripped]
    return [cell.strip() for cell in stripped.strip("|").split("|")]


def is_table_line(line: str) -> bool:
    """True when the line looks like a markdown table row."""
    stripped = line.strip()
    return stripped.startswith("|") and stripped.endswith("|") and stripped.count("|") >= 2


def is_separator_line(line: str) -> bool:
    """True when every cell of the row is a markdown separator cell."""
    if not is_table_line(line):
        return False
    cells = split_cells(line)
    return bool(cells) and all(_SEPARATOR_CELL.match(cell) for cell in cells)


def split_table_runs(text: str) -> list[dict[str, Any]]:
    """Every table run of a text, in reading order.

    A run is a header line plus the rows that follow it.  Two shapes exist:

    * ``has_separator`` — the run has the markdown separator row
      (``| --- | --- |``).  This is the shape the corpus tables and the
      adoption manifest use.
    * separator-less — the header is directly followed by the data rows.  The
      VL reference of TT105 p25 has such a run (header ``TT | Bệnh tật |
      Điểm`` at line 9, **34 data rows** — lines 10-43 — carrying **25 point
      values** (the page total is 26, including one point of the run before
      it), **no separator**): a parser that only starts a block at a
      separator sees **no table at all** and silently drops those 25 point
      values from every metric.

    Both shapes are reported so the audit can measure what it read and flag
    what it could not read.  A separator-less run whose first cell is a
    number is **not** a table but the continuation of the previous one (the
    numbered row and its sub-items): it is reported as such and never counted
    as a table block.
    """
    lines = text.splitlines()
    runs: list[dict[str, Any]] = []
    covered: set[int] = set()
    index = 0
    while index < len(lines):
        if not is_separator_line(lines[index]):
            index += 1
            continue
        block_lines: list[str] = []
        start = index
        if index > 0 and is_table_line(lines[index - 1]):
            block_lines.append(lines[index - 1])
            start = index - 1
        block_lines.append(lines[index])
        cursor = index + 1
        while cursor < len(lines) and is_table_line(lines[cursor]):
            block_lines.append(lines[cursor])
            cursor += 1
        runs.append(
            {
                "block": "\n".join(block_lines),
                "headers": split_cells(block_lines[0]),
                "has_separator": True,
                "kind": "table",
                "start_line": start + 1,
                "rows": len(block_lines) - 2,
            }
        )
        covered.update(range(start, cursor))
        index = cursor

    index = 0
    while index < len(lines):
        if not is_table_line(lines[index]) or index in covered:
            index += 1
            continue
        start = index
        cursor = index
        while cursor < len(lines) and is_table_line(lines[cursor]) and cursor not in covered:
            cursor += 1
        block_lines = lines[start:cursor]
        headers = split_cells(block_lines[0])
        first_cell = headers[0].strip() if headers else ""
        runs.append(
            {
                "block": "\n".join(block_lines),
                "headers": headers,
                "has_separator": False,
                "kind": "continuation" if first_cell.isdigit() else "table",
                "start_line": start + 1,
                "rows": len(block_lines) - 1,
            }
        )
        covered.update(range(start, cursor))
        index = cursor

    runs.sort(key=lambda run: run["start_line"])
    return runs


def table_runs(text: str) -> list[dict[str, Any]]:
    """The runs that are real tables (not the continuation of the previous one)."""
    return [run for run in split_table_runs(text) if run["kind"] == "table"]


def split_table_blocks(text: str) -> list[str]:
    """Split markdown table text into blocks (header + separator + data rows).

    Blocks are delimited by the separator rows, not by blank lines: a PDF page
    can carry several logical tables and each one must be audited separately.

    Only the separator-shaped runs are returned: the adoption manifest indexes
    them by position and the adoption contract requires one header + one
    separator per node (gate ``score-review``).
    """
    return [run["block"] for run in split_table_runs(text) if run["has_separator"]]


def normalize_header(text: str) -> str:
    """Fold a header cell to its accent-free alphanumeric form.

    Same algorithm as ``app.ingestion.table_structure.normalize``; the unit
    test ``test_header_detection_matches_the_ingestion_pipeline`` pins the two
    implementations together.
    """
    decomposed = unicodedata.normalize("NFKD", str(text or "").lower())
    return "".join(
        char for char in decomposed if not unicodedata.combining(char) and char.isalnum()
    )


def is_score_header(text: str) -> bool:
    """True when a header cell declares the score column.

    Same rule as the ingestion pipeline: the header is folded to its
    accent-free alphanumeric form and one of the pipeline hints must appear
    in it.
    """
    folded = normalize_header(text)
    if not folded:
        return False
    return any(hint in folded for hint in HEADER_HINTS)


def score_column_index(headers: list[str]) -> int | None:
    """Index of the score column declared by a header row."""
    for index, header in enumerate(headers):
        if is_score_header(header):
            return index
    return None


def score_column_index_in_block(block: str) -> int | None:
    """The score column the ingestion pipeline would pick for this block.

    The pipeline scans **every** table line of the block and stops at the
    first cell that contains a header hint — not only the header row.  A
    table whose header line was lost by the OCR is still read by the
    pipeline, so the audit must select the same column: selecting another
    one would report a drift the pipeline never sees (and would report a
    "missing score header" for a table the pipeline reads).

    Same algorithm as ``app.ingestion.table_structure.extract_score_rows``;
    the unit test ``test_score_column_selection_matches_the_ingestion_pipeline``
    pins the two together on real blocks.
    """
    for line in block.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        for index, cell in enumerate(cells):
            if is_score_header(cell):
                return index
    return None


def blocks_without_score_header(text: str) -> list[dict[str, Any]]:
    """Table runs whose score column could not be recognised.

    A run that is skipped here is invisible to every score metric, so the
    audit reports it instead of quietly counting it as "no drift".
    """
    skipped: list[dict[str, Any]] = []
    for run in table_runs(text):
        if score_column_index_in_block(run["block"]) is None:
            skipped.append(
                {
                    "start_line": run["start_line"],
                    "headers": run["headers"],
                    "has_separator": run["has_separator"],
                }
            )
    return skipped


def blocks_missing_separator(text: str) -> list[dict[str, Any]]:
    """Table runs whose header is directly followed by the data rows.

    The adoption contract needs one header + one separator per node, so such
    a run is never adopted as it is; the audit still measures it and reports
    it, otherwise its points would vanish from every metric.
    """
    missing: list[dict[str, Any]] = []
    for run in table_runs(text):
        if not run["has_separator"]:
            missing.append(
                {
                    "start_line": run["start_line"],
                    "headers": run["headers"],
                    "rows": run["rows"],
                    "score_header": score_column_index_in_block(run["block"]) is not None,
                }
            )
    return missing


def parse_block(block: str) -> dict[str, Any]:
    """Return ``{"headers": [...], "rows": [[cell, ...], ...]}`` for one block."""
    lines = [line for line in block.splitlines() if is_table_line(line)]
    if not lines:
        return {"headers": [], "rows": []}
    headers = split_cells(lines[0])
    rows = [split_cells(line) for line in lines[1:] if not is_separator_line(line)]
    return {"headers": headers, "rows": rows}


def block_cell_counts(block: str) -> list[int]:
    """Cell count of every row of a block (header included)."""
    return [len(split_cells(line)) for line in block.splitlines() if is_table_line(line)]


def is_single_table_block(block: str) -> bool:
    """True when the block has exactly one separator and a uniform cell count."""
    separators = sum(1 for line in block.splitlines() if is_separator_line(line))
    counts = block_cell_counts(block)
    if separators != 1 or not counts:
        return False
    return len(set(counts)) == 1


def extract_score_cells(text: str) -> list[str]:
    """Score cells of every table run whose block declares a score column."""
    scores: list[str] = []
    for run in table_runs(text):
        column = score_column_index_in_block(run["block"])
        if column is None:
            continue
        for row in parse_block(run["block"])["rows"]:
            if column < len(row):
                scores.append(row[column])
    return scores


def parse_rows(text: str) -> list[dict[str, str]]:
    """Rows of every score block as ``{"tt", "name", "score"}`` (numbered rows only)."""
    rows: list[dict[str, str]] = []
    for run in table_runs(text):
        column = score_column_index_in_block(run["block"])
        if column is None:
            continue
        for row in parse_block(run["block"])["rows"]:
            tt = row[0] if row else ""
            if not tt.isdigit():
                continue
            rows.append(
                {
                    "tt": tt,
                    "name": row[1].strip() if len(row) > 1 else "",
                    "score": row[column].strip() if column < len(row) else "",
                }
            )
    return rows


def normalize_name(text: str) -> str:
    """Fold a disease name so two spellings of the same name can be compared."""
    folded = unicodedata.normalize("NFC", text or "").strip().lower()
    folded = re.sub(r"\s+", " ", folded)
    return folded.strip(" .,:;-–—")


SCORE_VALUE_PATTERN = re.compile(
    r"^-?\d{1,2}\s*(?:[Tt])?\.?(?:\s*-\s*-?\d{1,2}\s*(?:[Tt])?\.?)*$"
)


def is_score_value(cell: str) -> bool:
    """True when a cell carries a point value.

    A point value is a one or two digit number, optionally suffixed with
    ``T`` (``4T``, ``-5T``), optionally a trailing dot (``6.``), optionally a
    range of such values (``4-5-6``, ``4 - 5 - 6``).

    The score column of an appendix table also holds explanatory text
    ("Tính điểm theo mục 137", "Cho điểm theo mục 1.1") and, on the two-column
    tables, the disease name of the numbered row.  Those cells are not point
    values and must not be compared as if they were.
    """
    value = (cell or "").strip()
    if not value or value in EMPTY_MARKERS:
        return False
    return bool(SCORE_VALUE_PATTERN.match(value))


def normalize_score_value(value: str) -> str:
    """Fold the OCR variants of one point value ("4 T" → "4T", "6." → "6")."""
    text = re.sub(r"\s+", " ", (value or "").strip()).replace(" ", "")
    if text.endswith("."):
        text = text[:-1]
    return text


def name_column_index(headers: list[str]) -> int | None:
    """Index of the disease-name column declared by the table header."""
    for index, header in enumerate(headers):
        folded = header.strip().lower()
        if "bệnh" in folded or "tên bệnh" in folded:
            return index
    return None


def parse_scored_rows(text: str) -> list[dict[str, Any]]:
    """Numbered rows of every score block, with their continuation rows.

    A row whose first cell is a number starts a new numbered row; the rows
    below it that carry a sub-item name (``- Vô kinh``) belong to that row.
    The TT number is the identity of a row — the disease name is an attribute
    and the score is the value, so a swapped score is visible.

    The TT number alone is not unique: the same TT can appear twice in one
    appendix (two diseases under the same number).  Every row therefore also
    carries the ordinal of its occurrence inside its TT, which is the
    composite identity used by :func:`compare_scored_rows`.
    """
    rows: list[dict[str, Any]] = []
    occurrences: Counter[str] = Counter()
    for block_index, run in enumerate(table_runs(text)):
        parsed = parse_block(run["block"])
        score_column = score_column_index_in_block(run["block"])
        if score_column is None:
            continue
        name_column = name_column_index(parsed["headers"])
        current: dict[str, Any] | None = None
        for cells in parsed["rows"]:
            # A one-column row carries no disease name: its digits are a value,
            # not a TT number (a "| Điểm |" table is not a numbered row).
            if len(cells) < 2:
                continue
            score = cells[score_column].strip() if score_column < len(cells) else ""
            if cells[0].isdigit():
                name = ""
                if name_column is not None and name_column != 0 and name_column < len(cells):
                    name = cells[name_column].strip()
                elif len(cells) > 1 and cells[1].strip():
                    name = cells[1].strip()
                tt = cells[0].strip()
                current = {
                    "tt": tt,
                    "occurrence": occurrences[tt],
                    "block_index": block_index,
                    "name": name,
                    "score": score,
                    "continuations": [],
                }
                occurrences[tt] += 1
                rows.append(current)
            elif current is not None:
                current["continuations"].append(
                    {"name": cells[0].strip(), "score": score}
                )
    return rows


def row_index(text: str) -> dict[str, list[dict[str, Any]]]:
    """Map a TT number to every row carrying it."""
    index: dict[str, list[dict[str, Any]]] = {}
    for row in parse_scored_rows(text):
        index.setdefault(row["tt"], []).append(row)
    return index


def score_groups(text: str) -> dict[str, dict[str, Any]]:
    """Group the scores of a text by the TT number they belong to.

    The TT number is the identity of a numbered row; the sub-items below it
    (``- Vô kinh, thiếu kinh``) carry their own score but belong to the same
    TT.  Grouping by TT keeps the comparison independent from the OCR spelling
    of the disease name and still detects a score that was moved to another
    row.

    A TT can appear several times in one appendix, so every group keeps the
    occurrences of that TT (in reading order) with their own score chain.
    """
    groups: dict[str, dict[str, Any]] = {}
    for row in parse_scored_rows(text):
        group = groups.setdefault(
            row["tt"],
            {"tt": row["tt"], "rows": [], "scores": Counter(), "score_values": [], "occurrences": []},
        )
        occurrence_index = row["occurrence"]
        while len(group["occurrences"]) <= occurrence_index:
            group["occurrences"].append(
                {
                    "occurrence": len(group["occurrences"]),
                    "name": row["name"],
                    "rows": [],
                    "scores": Counter(),
                    "score_values": [],
                }
            )
        occurrence = group["occurrences"][occurrence_index]
        if is_score_value(row["score"]):
            entry = {"name": row["name"], "score": row["score"], "kind": "row"}
            group["rows"].append(entry)
            occurrence["rows"].append(entry)
            group["scores"][normalize_score_value(row["score"])] += 1
            occurrence["scores"][normalize_score_value(row["score"])] += 1
            group["score_values"].append(row["score"])
            occurrence["score_values"].append(row["score"])
        for item in row["continuations"]:
            if not is_score_value(item["score"]):
                continue
            entry = {"name": item["name"], "score": item["score"], "kind": "sub_item"}
            group["rows"].append(entry)
            occurrence["rows"].append(entry)
            group["scores"][normalize_score_value(item["score"])] += 1
            occurrence["scores"][normalize_score_value(item["score"])] += 1
            group["score_values"].append(item["score"])
            occurrence["score_values"].append(item["score"])
    return groups


def _score_candidates(row: dict[str, Any]) -> list[str]:
    """Every score attached to a row (its own score plus its continuations)."""
    values = [row.get("score", "")]
    values += [item.get("score", "") for item in row.get("continuations", [])]
    return [value for value in values if value and value not in EMPTY_MARKERS]


def compare_scored_rows(vl_text: str, corpus_text: str) -> dict[str, Any]:
    """Compare the VL reference and the corpus row by row.

    The comparison is keyed by the composite identity ``(TT, occurrence)``:
    the TT number alone is not unique (the same TT can carry two diseases),
    so a swap between two rows of the same TT would cancel out and look
    green.  A group whose per-occurrence chains differ but whose overall
    score multiset is identical is reported as ``duplicate_tt_ambiguous``:
    the score moved, but the evidence cannot say which row it moved to.
    """
    vl_groups = score_groups(vl_text)
    corpus_groups = score_groups(corpus_text)
    matched: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    mismatched: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []
    extra_occurrences: list[dict[str, Any]] = []
    vl_scored_groups = [group for group in vl_groups.values() if group["scores"]]
    for tt, group in vl_groups.items():
        vl_scores = group["scores"]
        if not vl_scores:
            continue
        corpus_group = corpus_groups.get(tt)
        if corpus_group is None:
            missing.append(
                {
                    "tt": tt,
                    "name": group["rows"][0]["name"] if group["rows"] else "",
                    "vl_score": ", ".join(str(value) for value in group["score_values"]),
                    "corpus_score": None,
                    "reason": "row_missing",
                }
            )
            continue
        corpus_scores = corpus_group["scores"]
        if not corpus_scores:
            missing.append(
                {
                    "tt": tt,
                    "name": group["rows"][0]["name"] if group["rows"] else "",
                    "vl_score": ", ".join(str(value) for value in group["score_values"]),
                    "corpus_score": None,
                    "reason": "score_missing",
                }
            )
            continue

        vl_occurrences = {
            item["occurrence"]: item for item in group["occurrences"] if item["scores"]
        }
        corpus_occurrences = {
            item["occurrence"]: item
            for item in corpus_group["occurrences"]
            if item["scores"]
        }
        duplicated = len(vl_occurrences) > 1 or len(corpus_occurrences) > 1

        # Occurrences the corpus does not carry at all.
        for ordinal in sorted(set(vl_occurrences) - set(corpus_occurrences)):
            occurrence = vl_occurrences[ordinal]
            missing.append(
                {
                    "tt": tt,
                    "occurrence": ordinal,
                    "name": occurrence["name"],
                    "vl_score": ", ".join(str(value) for value in occurrence["score_values"]),
                    "corpus_score": None,
                    "reason": "occurrence_missing",
                }
            )
        extra_occurrences.extend(
            {
                "tt": tt,
                "occurrence": ordinal,
                "name": occurrence["name"],
                "corpus_score": ", ".join(str(value) for value in occurrence["score_values"]),
                "reason": "occurrence_extra",
            }
            for ordinal in sorted(set(corpus_occurrences) - set(vl_occurrences))
            for occurrence in [corpus_occurrences[ordinal]]
        )

        chain_mismatch = False
        for ordinal in sorted(set(vl_occurrences) & set(corpus_occurrences)):
            occurrence = vl_occurrences[ordinal]
            corpus_occurrence = corpus_occurrences[ordinal]
            if occurrence["scores"] == corpus_occurrence["scores"]:
                continue
            chain_mismatch = True
            if duplicated and corpus_scores == vl_scores:
                # Same scores, different rows: the score moved inside the
                # group — the evidence cannot attribute it.
                ambiguous.append(
                    {
                        "tt": tt,
                        "occurrence": ordinal,
                        "name": occurrence["name"],
                        "vl_score": ", ".join(str(value) for value in occurrence["score_values"]),
                        "corpus_score": ", ".join(
                            str(value) for value in corpus_occurrence["score_values"]
                        ),
                        "reason": "duplicate_tt_ambiguous",
                    }
                )
                continue
            mismatched.append(
                {
                    "tt": tt,
                    "occurrence": ordinal,
                    "name": occurrence["name"],
                    "vl_score": ", ".join(str(value) for value in occurrence["score_values"]),
                    "corpus_score": ", ".join(
                        str(value) for value in corpus_occurrence["score_values"]
                    ),
                    "reason": "score_mismatch",
                }
            )

        if chain_mismatch:
            continue

        if set(vl_occurrences) != set(corpus_occurrences):
            continue

        matched.append(
            {
                "tt": tt,
                "name": group["rows"][0]["name"] if group["rows"] else "",
                "vl_score": ", ".join(str(value) for value in group["score_values"]),
                "corpus_score": ", ".join(str(value) for value in corpus_group["score_values"]),
                "name_match": normalize_name(group["rows"][0]["name"] if group["rows"] else "")
                == normalize_name(corpus_group["rows"][0]["name"] if corpus_group["rows"] else ""),
            }
        )
    # TT groups the corpus has and the VL reference does not: reported, so a
    # row the reference lost stays visible instead of silently ignored.
    for tt, group in corpus_groups.items():
        if tt in vl_groups or not group["scores"]:
            continue
        for occurrence in group["occurrences"]:
            if not occurrence["scores"]:
                continue
            extra_occurrences.append(
                {
                    "tt": tt,
                    "occurrence": occurrence["occurrence"],
                    "name": occurrence["name"],
                    "corpus_score": ", ".join(str(value) for value in occurrence["score_values"]),
                    "reason": "tt_not_in_reference",
                }
            )

    return {
        "vl_scored_rows": sum(len(group["rows"]) for group in vl_scored_groups),
        "vl_scored_tt_groups": len(vl_scored_groups),
        "matched_tt_groups": len({row["tt"] for row in matched}),
        "missing_tt_groups": len({row["tt"] for row in missing}),
        "mismatched_tt_groups": len({row["tt"] for row in mismatched}),
        "ambiguous_tt_groups": len({row["tt"] for row in ambiguous}),
        "extra_tt_groups": len({row["tt"] for row in extra_occurrences}),
        "missing_scored_rows": missing,
        "mismatched_rows": mismatched,
        "ambiguous_rows": ambiguous,
        "extra_occurrences": extra_occurrences,
        "missing_rows_count": len(missing),
        "mismatched_rows_count": len(mismatched),
        "ambiguous_rows_count": len(ambiguous),
        "extra_occurrences_count": len(extra_occurrences),
        "name_mismatch_rows": [row for row in matched if not row["name_match"]],
    }


def score_drift(vl_text: str, corpus_text: str) -> dict[str, Any]:
    """Difference of the score column between a VL reference and the corpus.

    Two different populations are counted and reported apart:

    * ``*_score_cells`` — every non-empty cell of the score column, including
      the explanatory text the OCR leaves in it ("Tính điểm theo mục 137")
      and the empty-cell marker (``E``);
    * ``*_point_values`` — the cells that really carry a point value
      (:func:`is_score_value`).

    Only the point values are compared as a multiset; the raw cells are kept
    as a diagnostic so a report can no longer call an explanatory sentence a
    "missing point".  The point values are canonicalised before the comparison
    (:func:`normalize_score_value`), so the OCR spellings of one value
    ("6." = "6", "4 - 5 - 6" = "4-5-6") do not show up as a missing value and
    an extra one at the same time.
    """
    vl_cells = [cell for cell in extract_score_cells(vl_text) if cell.strip()]
    corpus_cells = [cell for cell in extract_score_cells(corpus_text) if cell.strip()]
    vl_values = Counter(
        normalize_score_value(cell) for cell in vl_cells if is_score_value(cell)
    )
    corpus_values = Counter(
        normalize_score_value(cell) for cell in corpus_cells if is_score_value(cell)
    )
    missing = vl_values - corpus_values
    extra = corpus_values - vl_values
    return {
        "vl_score_cells": len(vl_cells),
        "corpus_score_cells": len(corpus_cells),
        "vl_point_values": sum(vl_values.values()),
        "corpus_point_values": sum(corpus_values.values()),
        "vl_raw_non_score_cells": len(vl_cells) - sum(vl_values.values()),
        "corpus_raw_non_score_cells": len(corpus_cells) - sum(corpus_values.values()),
        "matched_point_values": sum((vl_values & corpus_values).values()),
        "missing_point_values": sum(missing.values()),
        "extra_point_values": sum(extra.values()),
        "missing_point_value_multiset": dict(sorted(missing.items())),
        "extra_point_value_multiset": dict(sorted(extra.items())),
    }


def block_coverage(table_texts: list[str], blocks: list[str]) -> dict[str, Any]:
    """How many VL table blocks the corpus tables already carry.

    Instances are counted, not distinct texts: two identical VL blocks need
    two corpus occurrences, so one node carrying a duplicated block cannot
    cover both copies.  A corpus text equal to the block counts as one exact
    occurrence; every occurrence of the block inside a corpus text counts
    towards the covered total.
    """
    normalised = [text.strip() for text in table_texts]
    needed = Counter(block.strip() for block in blocks)
    exact = 0
    covered = 0
    for candidate, count in needed.items():
        exact_supply = sum(1 for text in normalised if text == candidate)
        exact += min(count, exact_supply)
        occurrence_supply = (
            sum(text.count(candidate) for text in normalised) if candidate else 0
        )
        covered += min(count, occurrence_supply)
    contained = covered - exact
    return {
        "blocks": len(blocks),
        "covered_exact": exact,
        "covered_contained": contained,
        "covered": covered,
        "uncovered": len(blocks) - covered,
    }


def number_delta(old_text: str, new_text: str) -> dict[str, Any]:
    """Numeric tokens present before/after a content change (informational)."""
    old_numbers = Counter(_NUMBER_TOKEN.findall(old_text))
    new_numbers = Counter(_NUMBER_TOKEN.findall(new_text))
    return {
        "added": dict(sorted((new_numbers - old_numbers).items())),
        "removed": dict(sorted((old_numbers - new_numbers).items())),
    }


def extract_numbers(text: str) -> list[str]:
    """Numeric tokens of a text (same rule as ``audit_processed_data``)."""
    return _NUMBER_TOKEN.findall(text)


def numbers_equal(left: str, right: str) -> bool:
    """True when both texts carry the same multiset of numeric tokens."""
    return Counter(extract_numbers(left)) == Counter(extract_numbers(right))

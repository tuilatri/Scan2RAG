"""P71.X2 - READ-ONLY measurement of what a sentence-level repair could unlock.

The P71.1 lot builder resolved garbles **token by token** and required a
neighbour-word context gate (``_context_matches`` in ``audit_garble_scope.py``:
a neighbour word of the node must appear within +/-2 words of the candidate on
the clean page).  When one node carries several consecutive garbles the runtime
word sequence diverges from the clean transcription, that gate fails, every
finding becomes ``unaligned`` and the whole node is blocked - which is why 923
confirmed nodes were deferred even though the clean PaddleOCR-VL-1.8 text for
their page exists.

This script measures the alternative: align each runtime *sentence* with the
best-matching sentence of the same clean page and take the clean sentence
verbatim when three locks hold

* **number-lock** - the multiset of numbers in both sentences is identical;
* **marker-lock** - the clean sentence contains no known garble marker;
* **similarity** - folded similarity above ``--min-similarity`` (default 0.55),
  so an unrelated sentence is never borrowed.

Tier D nodes (medical point tables) are reported but **never** eligible, and
nothing is written to the corpus, the index or the manifest.

Usage:
    python scripts/analyze_p71_x2_sentence_repair.py
        --audit data/exports/analysis/p71_x2_scope_detail.json
        --out-summary data/exports/analysis/p71_x2_sentence_repair.json
        --out-md data/exports/analysis/p71_x2_sentence_repair.md
        [--min-similarity 0.55] [--samples 8]
"""

from __future__ import annotations

import argparse
import collections
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import audit_garble_scope as audit  # noqa: E402
import patch_p69_text_nodes as patcher  # noqa: E402

EVIDENCE_ROOT = audit.EVIDENCE_ROOT
MARKERS = tuple(audit.GARBLE_MARKERS)
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.;:])\s+|\n+")


def _numbers(text: str) -> list[str]:
    return sorted(NUMBER_RE.findall(str(text)))


def _has_marker(text: str) -> bool:
    """True when a known garble marker survives in the text.

    Compared in both the raw and the folded form: the corpus mixes mojibake
    (``th\\u1ec1E``) with clean text, so folding only one side never matches.
    """
    raw = str(text).lower()
    folded = audit.fold(str(text)).lower()
    for marker in MARKERS:
        lowered = str(marker).lower()
        if lowered in raw or audit.fold(str(marker)).lower() in folded:
            return True
    return False


SENTENCE_ENDINGS = (".", ";", ":")
# A runtime node that is a *fragment* of a sentence (the corpus stores
# mid-sentence cuts, e.g. "đ khám, kt lun v tì…") must never receive a whole
# clean sentence: the same clean sentence already belongs to the neighbouring
# node, so the text would be duplicated across chunks. Measured on the first
# run of this analysis (node thông_tư_105_text_102).
MAX_GROWTH_RATIO = 1.5
MAX_GROWTH_CHARS = 24


def _sentences(text: str) -> list[str]:
    parts = [part.strip() for part in SENTENCE_SPLIT_RE.split(str(text)) if part and part.strip()]
    return parts or ([str(text).strip()] if str(text).strip() else [])


def _is_complete(sentence: str) -> bool:
    return str(sentence).rstrip().endswith(SENTENCE_ENDINGS)


def _page_file(document_id: str, page: Any) -> Path | None:
    folder = EVIDENCE_ROOT / str(document_id)
    if not folder.is_dir():
        return None
    try:
        number = int(str(page))
    except (TypeError, ValueError):
        return None
    for path in sorted(folder.glob("p*.md")):
        try:
            if int(path.stem.lstrip("p")) == number:
                return path
        except ValueError:
            continue
    return None


def _fold(text: str) -> str:
    return " ".join(audit.fold_word(word) for word in str(text).split())


def classify_sentence(
    runtime_sentence: str,
    page_sentences: list[str],
    min_similarity: float,
) -> dict[str, Any]:
    """Best clean sentence for one runtime sentence, plus why it was refused."""
    best: dict[str, Any] | None = None
    for candidate in page_sentences:
        ratio = difflib.SequenceMatcher(None, _fold(runtime_sentence), _fold(candidate)).ratio()
        if best is None or ratio > best["similarity"]:
            best = {"sentence": candidate, "similarity": round(ratio, 4)}
    if best is None:
        return {"status": "no_clean_sentence", "similarity": 0.0, "sentence": ""}
    if _numbers(runtime_sentence) != _numbers(best["sentence"]):
        return {**best, "status": "number_mismatch"}
    if _has_marker(best["sentence"]):
        return {**best, "status": "marker_in_clean_text"}
    if best["similarity"] < min_similarity:
        return {**best, "status": "low_similarity"}
    grown = len(best["sentence"]) - len(runtime_sentence)
    if grown > MAX_GROWTH_CHARS and len(best["sentence"]) > MAX_GROWTH_RATIO * max(1, len(runtime_sentence)):
        # The clean sentence is much longer: the runtime node is a fragment of
        # it, so borrowing it would duplicate the neighbouring node's text.
        return {**best, "status": "fragment_would_duplicate"}
    return {**best, "status": "aligned"}


def _validator_checks(old_content: str, new_content: str, vl_path: Path) -> dict[str, bool]:
    """Re-run the gates ``patch_p69_text_nodes.validate_lot`` would apply.

    The provenance gate is the decisive one: ``new_content`` must be a literal
    substring of the clean page, otherwise the patcher refuses the lot. It is
    never relaxed here - a node that fails it stays unpatched.
    """
    vl_text = vl_path.read_text(encoding="utf-8") if vl_path.is_file() else ""
    return {
        "no_marker": not patcher.garble_hits(new_content),
        "number_lock": patcher.number_multiset(new_content) == patcher.number_multiset(old_content),
        "literal_in_vl": bool(vl_text)
        and patcher.squeeze(patcher.fold(new_content)) in patcher.squeeze(patcher.fold(vl_text)),
    }


def analyse(audit_path: Path, min_similarity: float) -> dict[str, Any]:
    payload = json.loads(audit_path.read_text(encoding="utf-8"))
    records = payload.get("records") or []
    indices: dict[str, audit.DocumentIndex] = {}
    page_cache: dict[tuple[str, int], list[str]] = {}

    node_rows: list[dict[str, Any]] = []
    for record in records:
        document_id = str(record.get("document_id") or "")
        page = record.get("page")
        tier = str(record.get("tier") or "")
        content = str(record.get("old_content") or "")
        findings = record.get("findings") or []
        tokens = {
            audit.fold_word(str(finding.get("token") or ""))
            for finding in findings
            if finding.get("token")
        }

        index = indices.get(document_id)
        if index is None:
            index = audit.DocumentIndex(document_id)
            indices[document_id] = index

        page_number: int | None = None
        try:
            page_number = int(str(page))
        except (TypeError, ValueError):
            page_number = None

        row: dict[str, Any] = {
            "node_id": record.get("node_id"),
            "document_id": document_id,
            "page": page,
            "tier": tier,
            "findings": len(findings),
        }

        if tier.upper() == "D":
            row["status"] = "excluded_tier_d"
            node_rows.append(row)
            continue
        if page_number is None:
            row["status"] = "no_page_number"
            node_rows.append(row)
            continue

        path = _page_file(document_id, page_number)
        if path is None:
            row["status"] = "no_vl_page"
            node_rows.append(row)
            continue

        sentences = _sentences(content)
        if not sentences:
            row["status"] = "empty_content"
            node_rows.append(row)
            continue

        cache_key = (document_id, page_number)
        if cache_key not in page_cache:
            page_cache[cache_key] = _sentences(path.read_text(encoding="utf-8"))
        page_sentences = page_cache[cache_key]

        statuses: list[str] = []
        proposal: list[str] = []
        for position, sentence in enumerate(sentences):
            folded = _fold(sentence)
            if tokens and not any(token and token in folded for token in tokens):
                proposal.append(sentence)  # sentence has no garble: keep as is
                continue
            if not _is_complete(sentence) and position != len(sentences) - 1:
                # Mid-node fragment: leave it to the LLM path untouched.
                statuses.append("fragment")
                proposal.append(sentence)
                continue
            result = classify_sentence(sentence, page_sentences, min_similarity)
            statuses.append(result["status"])
            proposal.append(
                result["sentence"] if result["status"] == "aligned" else sentence
            )

        if not statuses:
            row["status"] = "no_garbled_sentence"
            row["sentence_statuses"] = []
            node_rows.append(row)
            continue

        counts = collections.Counter(statuses)
        if counts["aligned"] == len(statuses):
            row["status"] = "repairable_all_sentences"
        elif counts["aligned"]:
            row["status"] = "repairable_partial"
        else:
            row["status"] = "blocked"
        row["sentence_statuses"] = statuses
        row["counts"] = dict(counts)
        new_content = " ".join(proposal)
        row["new_content"] = new_content
        row["proposal_preview"] = new_content[:400]
        row["validator"] = _validator_checks(content, new_content, path)
        node_rows.append(row)

    eligible = [
        row
        for row in node_rows
        if row["status"] == "repairable_all_sentences"
        and all((row.get("validator") or {}).values())
    ]
    validator_failures: collections.Counter = collections.Counter()
    for row in node_rows:
        if row["status"] != "repairable_all_sentences":
            continue
        for check, passed in (row.get("validator") or {}).items():
            if not passed:
                validator_failures[check] += 1

    status_counts = collections.Counter(row["status"] for row in node_rows)
    by_doc: dict[str, collections.Counter] = {}
    for row in node_rows:
        by_doc.setdefault(row["document_id"], collections.Counter())[row["status"]] += 1

    sentence_status_counts: collections.Counter = collections.Counter()
    for row in node_rows:
        sentence_status_counts.update(row.get("sentence_statuses") or [])

    return {
        "min_similarity": min_similarity,
        "records": len(records),
        "node_status_counts": dict(status_counts),
        "sentence_status_counts": dict(sentence_status_counts),
        "by_document": {doc: dict(counter) for doc, counter in sorted(by_doc.items())},
        "eligible_after_validator": len(eligible),
        "validator_failures": dict(validator_failures),
        "eligible_by_document": dict(
            collections.Counter(row["document_id"] for row in eligible)
        ),
        "eligible_node_ids": [str(row["node_id"]) for row in eligible],
        "nodes": node_rows,
    }


def build_markdown(result: dict[str, Any], samples: int) -> str:
    lines = [
        "# P71.X2 - sentence-level repair feasibility (READ-ONLY)",
        "",
        f"- records analysed: **{result['records']}**",
        f"- min similarity: **{result['min_similarity']}**",
        "",
        "## Node status",
        "",
        "| status | nodes |",
        "|---|---|",
    ]
    for status, count in sorted(result["node_status_counts"].items(), key=lambda kv: -kv[1]):
        lines.append(f"| `{status}` | {count} |")
    lines += ["", "## Sentence status", "", "| status | sentences |", "|---|---|"]
    for status, count in sorted(result["sentence_status_counts"].items(), key=lambda kv: -kv[1]):
        lines.append(f"| `{status}` | {count} |")

    lines += [
        "",
        "## After re-running the patcher's own gates",
        "",
        f"- nodes eligible for `patch_p69_text_nodes.py` (all validator locks pass): "
        f"**{result.get('eligible_after_validator', 0)}**",
        f"- validator failures among sentence-repairable nodes: "
        f"{result.get('validator_failures')}",
        f"- eligible by document: {result.get('eligible_by_document')}",
        "",
    ]
    eligible = [
        n
        for n in result["nodes"]
        if n["status"] == "repairable_all_sentences" and all((n.get("validator") or {}).values())
    ]
    lines += [
        "",
        f"## Sample of {min(samples, len(eligible))} repairable nodes",
        "",
        "> Proposed text is the clean sentence from the same page; numbers and",
        "> markers are locked. Tier D nodes are never eligible.",
        "",
    ]
    for node in eligible[:samples]:
        lines += [
            f"### `{node['node_id']}` ({node['document_id']} p{node['page']}, tier {node['tier']})",
            "",
            f"- findings: {node['findings']} | sentence statuses: {node.get('sentence_statuses')}",
            "",
            "```",
            str(node.get("proposal_preview", ""))[:400],
            "```",
            "",
        ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", required=True, type=Path, help="audit detail json")
    parser.add_argument("--out-summary", required=True, type=Path)
    parser.add_argument("--out-md", required=True, type=Path)
    parser.add_argument("--min-similarity", type=float, default=0.55)
    parser.add_argument("--samples", type=int, default=8)
    args = parser.parse_args(argv)

    result = analyse(args.audit, args.min_similarity)
    args.out_summary.parent.mkdir(parents=True, exist_ok=True)
    args.out_summary.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(build_markdown(result, args.samples), encoding="utf-8")
    print(
        json.dumps(
            {
                "records": result["records"],
                "node_status_counts": result["node_status_counts"],
                "sentence_status_counts": result["sentence_status_counts"],
                "out_summary": str(args.out_summary),
                "out_md": str(args.out_md),
            },
            ensure_ascii=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

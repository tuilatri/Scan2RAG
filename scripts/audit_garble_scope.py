"""P70 — read-only measurement of the real OCR-garble scope.

The P63 marker set finds 167 nodes, but a marker set only sees the garbles it
was written for. The owner requires the OCR text to be clean **in full**, so
the milestone needs the *real* number of nodes whose text differs from the
clean PaddleOCR-VL-1.8 transcription before 66 lots are signed.

Detection layers (every finding compares a runtime node against the VL page of
the same document and page — no external dictionary, no guessing):

* **A — marker set** — the known P63 markers (cross-checked against the P69
  manifest, which must stay at 167 nodes).
* **B — diacritics**
  * **B1 wrong diacritics** — same letters, different marks (``BĘNH`` vs
    ``BỆNH``).
  * **B2 missing diacritics** — the marks are gone (``từng`` → ``tung``) or
    the whole letter is gone (``từng`` → ``tng``).
* **C — structure** — merged words (``thềElực`` vs ``thị lực``) and letters
  outside the Vietnamese alphabet.

Two gates keep the measurement honest (both were learned the hard way — see
``docs/ai-context/KNOWN_TRAPS.md``):

1. **Document vocabulary** — a word whose exact spelling (case-insensitive)
   occurs anywhere in the clean transcription of the same document is a real
   word, not a garble. Without this gate, folding collapses legitimate
   Vietnamese words onto each other (``NAM``/``năm``, ``chung``/``chứng``,
   ``dung``/``dụng``) and the audit reports thousands of false positives.
2. **Case-insensitive comparison** — ``CỤC`` vs ``Cục`` is typography, not a
   garble.

The script never writes to the corpus, the index or the P69 manifest: it only
writes the three reports it was asked for.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from patch_p69_text_nodes import (  # noqa: E402
    GARBLE_MARKERS,
    fold,
    garble_hits,
    number_multiset,
)

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = ROOT / "data" / "processed"
EVIDENCE_ROOT = ROOT / "data" / "vl18_evidence"
MANIFEST = ROOT / "docs" / "quality" / "p69_text_patch_manifest.json"
DETAIL_OUT = ROOT / "data" / "exports" / "analysis" / "p70_garble_scope.json"
SUMMARY_OUT = ROOT / "docs" / "quality" / "p70_garble_scope.json"
MARKDOWN_OUT = ROOT / "drafts" / "plans" / "121726_50_draft" / "garble_scope.md"

WORD_RE = re.compile(r"[^\s]+")
TRIM_CHARS = ".,;:!?()[]{}\"'`«»…“”‘’–—•"

# The marks Vietnamese uses (verified with unicodedata.name). Anything else
# (caron, macron, …) is an OCR artefact and is reported as a stray character.
VIETNAMESE_MARKS = frozenset(
    {
        "\u0300",  # COMBINING GRAVE ACCENT
        "\u0301",  # COMBINING ACUTE ACCENT
        "\u0302",  # COMBINING CIRCUMFLEX ACCENT
        "\u0303",  # COMBINING TILDE
        "\u0306",  # COMBINING BREVE
        "\u0308",  # COMBINING DIAERESIS (Vietnamese double acute)
        "\u0309",  # COMBINING HOOK ABOVE
        "\u031b",  # COMBINING HORN (ư, ơ)
        "\u0323",  # COMBINING DOT BELOW (ị, ọ, ụ)
    }
)


def has_marks(text: str) -> bool:
    """True when the text carries a combining diacritic mark."""
    for char in str(text):
        for part in unicodedata.normalize("NFD", char):
            if unicodedata.combining(part):
                return True
    return False


def has_diacritics(text: str) -> bool:
    """True when the text carries a Vietnamese diacritic (or the letter đ)."""
    if any(char in "đĐ" for char in str(text)):
        return True
    return has_marks(text)


def fold_word(text: str) -> str:
    """Lower-case, drop the diacritic marks, keep the letters and digits."""
    folded: list[str] = []
    for char in str(text or ""):
        decomposed = unicodedata.normalize("NFD", char.lower())
        for part in decomposed:
            if unicodedata.combining(part):
                continue
            for piece in part:
                if piece == "đ":
                    folded.append("d")
                elif piece.isalnum():
                    folded.append(piece)
    return "".join(folded)


def is_vietnamese_letter(char: str) -> bool:
    """True when the character belongs to the Vietnamese alphabet."""
    if not char.isalpha():
        return True
    if char in "đĐ":
        return True
    decomposed = unicodedata.normalize("NFD", char)
    base = "".join(part for part in decomposed if not unicodedata.combining(part))
    marks = {part for part in decomposed if unicodedata.combining(part)}
    if len(base) != 1 or base.lower() not in "abcdefghijklmnopqrstuvwxyz":
        return False
    return marks <= VIETNAMESE_MARKS


def stray_characters(text: str) -> list[str]:
    """Letters outside the Vietnamese alphabet (OCR artefacts)."""
    strays = [char for char in str(text or "") if char.isalpha() and not is_vietnamese_letter(char)]
    return sorted(set(strays))


def words_of(text: str) -> list[str]:
    """Split a text into comparable words (markdown/punctuation trimmed)."""
    result: list[str] = []
    for token in WORD_RE.findall(str(text or "")):
        cleaned = token.strip(TRIM_CHARS).strip("*#>|+-")
        if not cleaned or not any(char.isalpha() for char in cleaned):
            continue
        result.append(cleaned)
    return result


class PageIndex:
    """Index of one VL-1.8 page: the words it contains and how they can be lost."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.words = words_of(text)
        self.raw_words = set(self.words)
        # The VL transcription is not perfect either: a page that still carries
        # a garble marker is not a reliable reference, so its words are kept
        # out of the candidate lists.
        self.unreliable = bool(garble_hits(text))
        # same letters, marks and case ignored
        self.same_letters: dict[str, list[str]] = defaultdict(list)
        # where every word sits, so a candidate can be checked in context
        self.positions: dict[str, list[int]] = defaultdict(list)
        # the VL word without one diacritic-bearing letter, when nothing is
        # left of the marks ("từng" → "tng")
        self.dropped_letter: dict[str, list[str]] = defaultdict(list)
        for position, word in enumerate(self.words):
            key = fold_word(word)
            if not key:
                continue
            reliable = not (self.unreliable and garble_hits(word))
            if reliable and word not in self.same_letters[key]:
                self.same_letters[key].append(word)
            if reliable:
                self.positions[key].append(position)
            if not reliable or not has_diacritics(word):
                continue
            for index, char in enumerate(word):
                if not has_diacritics(char):
                    continue
                variant = word[:index] + word[index + 1 :]
                if has_marks(variant):
                    # marks are still there: this is not a dropped letter
                    continue
                variant_key = fold_word(variant)
                if variant_key and word not in self.dropped_letter[variant_key]:
                    self.dropped_letter[variant_key].append(word)
        # adjacent word pairs, so a merged node word is a dictionary lookup
        self.pairs: dict[str, tuple[str, str]] = {}
        for position in range(len(self.words) - 1):
            first = fold_word(self.words[position])
            second = fold_word(self.words[position + 1])
            if not first or not second:
                continue
            self.pairs.setdefault(first + second, (self.words[position], self.words[position + 1]))

    def occurrences(self, word: str) -> int:
        """How often the word occurs on the page."""
        return len(self.positions.get(fold_word(word), []))

class DocumentIndex:
    """Every VL page of one document plus the vocabulary of the clean text."""

    def __init__(self, document_id: str) -> None:
        self.document_id = document_id
        self.pages: dict[int, PageIndex] = {}
        folder = EVIDENCE_ROOT / document_id
        if folder.is_dir():
            for path in sorted(folder.glob("p*.md")):
                try:
                    number = int(path.stem.lstrip("p"))
                except ValueError:
                    continue
                self.pages[number] = PageIndex(path.read_text(encoding="utf-8"))
        self.vocabulary: set[str] = set()
        for page in self.pages.values():
            for word in page.words:
                self.vocabulary.add(word.lower())
        self.unreliable_pages = sum(1 for page in self.pages.values() if page.unreliable)

    def page(self, number: Any) -> PageIndex | None:
        return self.pages.get(number) if isinstance(number, int) else None


def _context_matches(
    node_words: list[str],
    node_index: int,
    page: PageIndex,
    candidate_index: int,
) -> bool:
    """True when a neighbour word of the node also appears next to the candidate.

    The window is two words wide on each side: the runtime node may skip a
    word that the full page keeps, but the surrounding text still has to line
    up — otherwise the candidate is only a coincidental letter match.
    """
    node_prev = fold_word(node_words[node_index - 1]) if node_index > 0 else None
    node_next = (
        fold_word(node_words[node_index + 1]) if node_index + 1 < len(node_words) else None
    )
    if not node_prev and not node_next:
        return False
    start = max(0, candidate_index - 2)
    stop = min(len(page.words), candidate_index + 3)
    neighbourhood = [fold_word(word) for word in page.words[start:stop] if word]
    neighbourhood.remove(fold_word(page.words[candidate_index]))
    if node_prev and node_prev in neighbourhood:
        return True
    if node_next and node_next in neighbourhood:
        return True
    return False


def _resolve_candidates(
    token: str,
    candidates: list[str],
    node_words: list[str],
    node_index: int,
    page: PageIndex,
) -> dict[str, Any]:
    """Turn a candidate list into a finding with a confidence level.

    * ``confirmed`` — the context picks exactly one candidate out.
    * ``ambiguous`` — several candidates and the context cannot decide.
    * ``unaligned`` — the node text has no counterpart on the page (the word
      only matches by its letters, e.g. ``CỘNG`` vs the unrelated ``công``).
    """
    unique = sorted({candidate for candidate in candidates if candidate.lower() != token.lower()})
    if not unique:
        return {}
    matching: list[str] = []
    for candidate in unique:
        for index in page.positions.get(fold_word(candidate), []):
            if _context_matches(node_words, node_index, page, index):
                matching.append(candidate)
                break
    matching = sorted(set(matching))
    if len(matching) == 1:
        return {"suggestion": matching[0], "confidence": "confirmed"}
    if len(matching) > 1:
        return {"candidates": matching, "confidence": "ambiguous"}
    return {"candidates": unique, "confidence": "unaligned"}


def classify_node(content: str, page: PageIndex | None, vocabulary: set[str]) -> list[dict[str, Any]]:
    """Return the findings of one node against its VL page.

    ``vocabulary`` is the word list of the whole clean document: a word that
    occurs verbatim in the clean transcription is a real word, never a garble.
    """
    findings: list[dict[str, Any]] = []
    text = str(content or "")

    for marker, hits in garble_hits(text).items():
        findings.append({"layer": "A-marker", "kind": marker, "hits": hits, "confidence": "confirmed"})

    if page is None:
        return findings

    node_words = words_of(text)
    for index, word in enumerate(node_words):
        if word.lower() in vocabulary:
            # the clean transcription contains this spelling: not a garble
            continue

        strays = stray_characters(word)
        if strays:
            findings.append(
                {
                    "layer": "C-structure",
                    "kind": "stray-character",
                    "token": word,
                    "stray": "".join(strays),
                    "confidence": "confirmed",
                }
            )
            continue

        key = fold_word(word)
        if not key:
            continue

        same_letters = page.same_letters.get(key, [])
        if same_letters:
            layer = "B1-wrong-diacritics" if has_marks(word) else "B2-missing-diacritics"
            resolved = _resolve_candidates(word, same_letters, node_words, index, page)
            if resolved:
                findings.append({"layer": layer, "kind": "diacritic-mismatch", "token": word, **resolved})
            continue

        dropped = page.dropped_letter.get(key, [])
        if dropped and not has_marks(word):
            resolved = _resolve_candidates(word, dropped, node_words, index, page)
            if resolved:
                findings.append({"layer": "B2-missing-diacritics", "kind": "diacritic-missing", "token": word, **resolved})
            continue

        pair = page.pairs.get(key)
        if pair and word.lower() != f"{pair[0]} {pair[1]}".lower():
            findings.append(
                {
                    "layer": "C-structure",
                    "kind": "merged-word",
                    "token": word,
                    "suggestion": f"{pair[0]} {pair[1]}",
                    "confidence": "confirmed",
                }
            )

    return findings


def manifest_node_ids() -> set[str]:
    """The node ids the owner can sign in the P69 manifest.

    P71.2 regenerated the proposals of the repairable marker-set nodes and
    moved the ones that cannot be repaired safely into ``deferred_entries`` /
    ``deferred_lots``. Those nodes are still **covered** by the manifest (the
    owner knows about them and can decide later), so they count as covered.
    """
    if not MANIFEST.is_file():
        return set()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ids: set[str] = set()
    for lot in manifest.get("lots", []):
        for entry in lot.get("entries", []):
            node_id = str(entry.get("node_id") or "")
            if node_id:
                ids.add(node_id)
    for entry in manifest.get("deferred_entries", []):
        node_id = str(entry.get("node_id") or "")
        if node_id:
            ids.add(node_id)
    for lot in manifest.get("deferred_lots", []):
        for entry in lot.get("entries", []):
            node_id = str(entry.get("node_id") or "")
            if node_id:
                ids.add(node_id)
    return ids


def _count_layers(records: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for record in records:
        for layer in {finding["layer"] for finding in record["findings"]}:
            counts[layer] += 1
    return dict(counts)


def _confirmed(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The records that carry at least one confirmed finding."""
    return [
        record
        for record in records
        if any(finding.get("confidence") == "confirmed" for finding in record["findings"])
    ]


def _confidence_counts(records: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for record in records:
        for confidence in {finding.get("confidence", "confirmed") for finding in record["findings"]}:
            counts[confidence] += 1
    return dict(counts)


def run_audit() -> dict[str, Any]:
    """Measure every runtime node against the clean VL transcription."""
    document_reports: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    total_nodes = 0
    nodes_without_page = 0

    for path in sorted(RUNTIME_DIR.glob("*.json")):
        document_id = path.stem
        data = json.loads(path.read_text(encoding="utf-8"))
        nodes = data.get("nodes", [])
        total_nodes += len(nodes)
        document = DocumentIndex(document_id)
        document_records: list[dict[str, Any]] = []
        document_nodes_without_page = 0
        for node in nodes:
            content = str(node.get("content") or "")
            page_number = node.get("page_number")
            page = document.page(page_number)
            if page is None:
                nodes_without_page += 1
                document_nodes_without_page += 1
            findings = classify_node(content, page, document.vocabulary)
            if not findings:
                continue
            metadata = node.get("metadata") or {}
            record = {
                "node_id": node.get("id"),
                "document_id": document_id,
                "page": page_number,
                "tier": metadata.get("source_tier"),
                "verification_status": metadata.get("verification_status"),
                "old_content": content,
                "numbers": sorted(number_multiset(content)),
                "findings": findings,
            }
            document_records.append(record)
            records.append(record)
        document_reports.append(
            {
                "document_id": document_id,
                "nodes": len(nodes),
                "pages_with_evidence": len(document.pages),
                "vl_pages_unreliable": document.unreliable_pages,
                "nodes_without_vl_page": document_nodes_without_page,
                "nodes_with_findings": len(_confirmed(document_records)),
                "nodes_with_any_finding": len(document_records),
                "findings_by_layer": _count_layers(_confirmed(document_records)),
            }
        )

    marker_nodes = {
        record["node_id"] for record in records if any(f["layer"] == "A-marker" for f in record["findings"])
    }
    manifest_ids = manifest_node_ids()
    confirmed_records = _confirmed(records)
    layer_nodes: dict[str, list[str]] = defaultdict(list)
    for record in confirmed_records:
        for layer in {
            finding["layer"]
            for finding in record["findings"]
            if finding.get("confidence") == "confirmed"
        }:
            layer_nodes[layer].append(str(record["node_id"]))
    confirmed_ids = {str(record["node_id"]) for record in confirmed_records}

    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "runtime_nodes": total_nodes,
        "nodes_without_vl_page": nodes_without_page,
        "vl_pages_unreliable": sum(document["vl_pages_unreliable"] for document in document_reports),
        "documents": document_reports,
        "layer_counts": dict(_count_layers(confirmed_records)),
        "layer_node_counts": {layer: len(ids) for layer, ids in sorted(layer_nodes.items())},
        "confidence_node_counts": _confidence_counts(records),
        "nodes_with_findings": len(confirmed_records),
        "nodes_with_any_finding": len(records),
        "clean_nodes": total_nodes - len(confirmed_records),
        "marker_nodes": len(marker_nodes),
        "manifest_nodes": len(manifest_ids),
        "manifest_matches_marker_layer": sorted(marker_nodes) == sorted(manifest_ids),
        "nodes_outside_manifest": sorted(confirmed_ids - manifest_ids),
        "records": records,
    }


def build_summary(audit: dict[str, Any]) -> dict[str, Any]:
    """The tracked summary (counts and node ids, no full text)."""
    layer_nodes: dict[str, list[str]] = defaultdict(list)
    for record in audit["records"]:
        for layer in {
            finding["layer"]
            for finding in record["findings"]
            if finding.get("confidence") == "confirmed"
        }:
            layer_nodes[layer].append(str(record["node_id"]))
    return {
        "version": 1,
        "generated_at": audit["generated_at"],
        "note": (
            "Read-only measurement of the OCR garble scope (P70.1). The agent never "
            "patches anything from this file: every patch still needs an owner ruling "
            "in docs/quality/p69_text_patch_manifest.json."
        ),
        "runtime_nodes": audit["runtime_nodes"],
        "nodes_with_findings": audit["nodes_with_findings"],
        "nodes_with_any_finding": audit["nodes_with_any_finding"],
        "clean_nodes": audit["clean_nodes"],
        "nodes_without_vl_page": audit["nodes_without_vl_page"],
        "vl_pages_unreliable": audit["vl_pages_unreliable"],
        "layer_node_counts": audit["layer_node_counts"],
        "confidence_node_counts": audit["confidence_node_counts"],
        "marker_nodes": audit["marker_nodes"],
        "manifest_nodes": audit["manifest_nodes"],
        "manifest_matches_marker_layer": audit["manifest_matches_marker_layer"],
        "documents": audit["documents"],
        "node_ids_by_layer": {layer: sorted(ids) for layer, ids in sorted(layer_nodes.items())},
        "nodes_outside_manifest": audit["nodes_outside_manifest"],
    }


LAYER_MEANING = {
    "A-marker": "marker set P63 (đã nằm trong 66 lô của P69)",
    "B1-wrong-diacritics": "sai dấu (cùng chữ cái, khác dấu)",
    "B2-missing-diacritics": "thiếu dấu (mất dấu hoặc rơi cả chữ mang dấu)",
    "C-structure": "dính chữ / ký tự ngoài bảng chữ Việt",
}


def build_markdown(audit: dict[str, Any], summary: dict[str, Any]) -> str:
    """The owner-facing report."""
    confidence = summary["confidence_node_counts"]
    lines = [
        "# P70.1 — Phạm vi lỗi chữ thật (read-only)",
        "",
        f"- **Sinh lúc:** {audit['generated_at']}",
        f"- **Node runtime:** {audit['runtime_nodes']} · **node có lỗi chữ (xác nhận):** **{audit['nodes_with_findings']}** · **node sạch:** {audit['clean_nodes']}",
        f"- **Mức tin cậy:** confirmed {confidence.get('confirmed', 0)} node · ambiguous {confidence.get('ambiguous', 0)} node · unaligned {confidence.get('unaligned', 0)} node",
        f"- **Marker set (P63):** {audit['marker_nodes']} node · **manifest P69:** {audit['manifest_nodes']} node · **khớp:** {audit['manifest_matches_marker_layer']}",
        f"- **Node không có trang VL-1.8:** {audit['nodes_without_vl_page']} (bỏ qua, không kết luận được)",
        f"- **Trang VL-1.8 còn dấu vết marker P63 (không dùng làm ứng viên):** {audit['vl_pages_unreliable']} trang",
        "",
        "> `confirmed` = ứng viên duy nhất trên trang VL và khớp ngữ cảnh (đề xuất vá đáng tin).",
        "> `ambiguous` = nhiều ứng viên cùng chữ cái, ngữ cảnh không phân giải được (cần owner xem).",
        "> `unaligned` = chữ của node không có trong bản chép VL, chỉ trùng chữ cái (ví dụ `CỘNG` vs `công` — không tự vá).",
        "",
        "> **Caveat:** audit đo *sự khác biệt* giữa node runtime và bản chép VL-1.8, không tự phán quyết bên nào đúng.",
        "> Bản chép VL-1.8 được đo là không còn dấu vết marker P63; mọi vá vẫn cần owner ký trong manifest P69.",
        "> **Đọc số bằng file, không đọc bằng console:** PowerShell méo dấu tiếng Việt (trap §56).",
        "",
        "## Lớp lỗi (số node đã xác nhận)",
        "",
        "| Lớp | Node | Ý nghĩa |",
        "|---|---|---|",
    ]
    for layer, count in sorted(summary["layer_node_counts"].items()):
        lines.append(f"| `{layer}` | {count} | {LAYER_MEANING.get(layer, '')} |")
    lines += [
        "",
        "## Theo văn bản",
        "",
        "| Văn bản | Node | Xác nhận | A-marker | B1 | B2 | C |",
        "|---|---|---|---|---|---|---|",
    ]
    for document in audit["documents"]:
        counts = document["findings_by_layer"]
        lines.append(
            f"| {document['document_id']} | {document['nodes']} | {document['nodes_with_findings']} | "
            f"{counts.get('A-marker', 0)} | {counts.get('B1-wrong-diacritics', 0)} | "
            f"{counts.get('B2-missing-diacritics', 0)} | {counts.get('C-structure', 0)} |"
        )
    outside = summary["nodes_outside_manifest"]
    lines += [
        "",
        "## Node nằm **ngoài** 66 lô đã ký trong manifest P69",
        "",
        f"**{len(outside)} node** (đã xác nhận) — đây là phần phạm vi mà marker set P63 không thấy.",
        "",
    ]
    if outside:
        by_id = {str(record["node_id"]): record for record in audit["records"]}
        lines += ["| node_id | lớp | trang | tier |", "|---|---|---|---|"]
        for node_id in outside:
            record = by_id.get(node_id, {})
            layers = ", ".join(
                sorted(
                    {
                        finding["layer"]
                        for finding in record.get("findings", [])
                        if finding.get("confidence") == "confirmed"
                    }
                )
            )
            lines.append(f"| `{node_id}` | {layers} | {record.get('page', '')} | {record.get('tier', '')} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-detail", default=str(DETAIL_OUT))
    parser.add_argument("--out-summary", default=str(SUMMARY_OUT))
    parser.add_argument("--out-md", default=str(MARKDOWN_OUT))
    args = parser.parse_args(argv)

    audit = run_audit()
    summary = build_summary(audit)

    detail_path = Path(args.out_detail)
    detail_path.parent.mkdir(parents=True, exist_ok=True)
    detail_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")

    summary_path = Path(args.out_summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    markdown_path = Path(args.out_md)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(build_markdown(audit, summary), encoding="utf-8")

    print(
        json.dumps(
            {
                "runtime_nodes": audit["runtime_nodes"],
                "nodes_with_findings": audit["nodes_with_findings"],
                "nodes_with_any_finding": audit["nodes_with_any_finding"],
                "clean_nodes": audit["clean_nodes"],
                "nodes_without_vl_page": audit["nodes_without_vl_page"],
                "layer_node_counts": audit["layer_node_counts"],
                "confidence_node_counts": audit["confidence_node_counts"],
                "marker_nodes": audit["marker_nodes"],
                "manifest_nodes": audit["manifest_nodes"],
                "manifest_matches_marker_layer": audit["manifest_matches_marker_layer"],
                "nodes_outside_manifest": len(audit["nodes_outside_manifest"]),
            }
        )
    )
    print(f"detail  -> {detail_path}")
    print(f"summary -> {summary_path}")
    print(f"markdown-> {markdown_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

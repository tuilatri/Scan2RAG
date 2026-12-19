"""P69 — owner-ruling-driven text-node patcher for OCR mojibake.

Replaces the ``content`` of individual corpus nodes with clean text taken from
the PaddleOCR-VL-1.8 transcription (``data/vl18_evidence/<doc>/pNNN.md``).

Safety model (see ``drafts/plans/121426_49_draft/implementation_plan.md``):

* dry-run is the default; ``--apply`` is required to write anything;
* a lot is applied only when the owner signed it in the manifest
  (``status=approved`` **and** a non-empty ``owner_ruling_ref``);
* every entry asserts the current ``old_content_sha256`` in each declared
  layer, so an id that drifted between layers can never be patched silently;
* the new content may not change any number (number-lock) and may not keep
  any known mojibake marker (marker-lock);
* only ``content`` changes — id, page, breadcrumb, title and metadata are
  never touched;
* table nodes need ``--allow-table`` and must keep a valid table shape;
* all target layers are written in one transaction with a backup, and the
  tool is idempotent.

The agent never signs a lot. ``status`` and ``owner_ruling_ref`` are written
by the owner only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))

from appendix_fidelity_core import is_separator_line, split_cells  # noqa: E402


def configure_stdout() -> None:
    """Best-effort UTF-8 stdout for the CLI.

    Called from ``main()`` only: a library module must never reconfigure the
    host process stdout at import time (pytest captures stdout, and a capture
    wrapper may not support ``reconfigure``).
    """
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is None:
        return
    try:
        reconfigure(encoding="utf-8")
    except (ValueError, OSError, io.UnsupportedOperation):
        pass

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = ROOT / "docs" / "quality" / "p69_text_patch_manifest.json"
BACKUP_ROOT = ROOT / "data" / "_backup"
REPORT_DIR = ROOT / "data" / "exports" / "analysis"
EVIDENCE_ROOT = ROOT / "data" / "vl18_evidence"

RUNTIME_DIR = ROOT / "data" / "processed"
EXPERIMENT_DIR = ROOT / "data_experiments" / "qwen3.5-2b" / "data" / "processed"
CLEAN_FILE = ROOT / "data_experiments" / "qwen3.5-2b" / "data" / "finetune" / "corpus_clean.jsonl"

# Mojibake markers measured on the current corpus (P63 marker set).
GARBLE_MARKERS: tuple[str, ...] = (
    r"thềE",
    r"ềE",
    r"Chn\s",
    r"\bmt\b",
    r"BĘ",
    r"khng",
    r"thin\b",
    r"coun\s",
)

# Number token used by the number-lock. Mirrors the ingestion audit rule but
# also accepts the Vietnamese decimal comma so "29,9" cannot change silently.
NUMBER_TOKEN = re.compile(r"\d+(?:[.,]\d+)?(?:[Tt]|%)?")

LAYER_PATHS = {
    "runtime": RUNTIME_DIR,
    "experiment": EXPERIMENT_DIR,
    "clean": CLEAN_FILE,
}


# --------------------------------------------------------------------------- #
# text helpers
# --------------------------------------------------------------------------- #

def _fold_char(char: str) -> str:
    if char in "đĐ":
        return "d"
    decomposed = unicodedata.normalize("NFD", char.lower())
    return "".join(part for part in decomposed if not unicodedata.combining(part))


def fold(text: str) -> str:
    """Fold Vietnamese diacritics, lower-case and squeeze separators."""
    folded: list[str] = []
    separator = False
    for char in str(text or ""):
        piece = _fold_char(char)
        if piece.isalnum():
            folded.append(piece)
            separator = False
        elif folded and not separator:
            folded.append(" ")
            separator = True
    return "".join(folded).strip()


def fold_with_map(text: str) -> tuple[str, list[int]]:
    """Fold ``text`` and keep the original index of every folded character."""
    folded: list[str] = []
    index_map: list[int] = []
    separator = False
    for position, char in enumerate(str(text or "")):
        piece = _fold_char(char)
        if piece.isalnum():
            folded.append(piece)
            index_map.append(position)
            separator = False
        elif folded and not separator:
            folded.append(" ")
            index_map.append(position)
            separator = True
    return "".join(folded), index_map


def _original_slice(text: str, index_map: list[int], start: int, end: int) -> str:
    if start >= end or not index_map:
        return ""
    last = min(end, len(index_map)) - 1
    return text[index_map[start] : index_map[last] + 1]


def squeeze(text: str) -> str:
    return " ".join(str(text or "").split())


def garble_hits(text: str) -> dict[str, int]:
    hits: dict[str, int] = {}
    for marker in GARBLE_MARKERS:
        count = len(re.findall(marker, str(text or "")))
        if count:
            hits[marker] = count
    return hits


def number_multiset(text: str) -> Counter:
    return Counter(NUMBER_TOKEN.findall(str(text or "")))


def sha256_text(text: str) -> str:
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table_shape_ok(text: str) -> bool:
    """A patchable table keeps one header, one separator and a uniform row width."""
    lines = [line for line in str(text or "").splitlines() if line.strip()]
    if len(lines) < 3:
        return False
    if not all(line.strip().startswith("|") for line in lines):
        return False
    if not is_separator_line(lines[1]):
        return False
    widths = {len(split_cells(line)) for line in lines}
    return len(widths) == 1


# --------------------------------------------------------------------------- #
# candidate repair (used to build the ruling sheet; the owner decides)
# --------------------------------------------------------------------------- #

def repair_candidate(old_text: str, vl_text: str) -> tuple[str | None, float, str]:
    """Propose a corrected version of ``old_text`` using the VL-1.8 page.

    The repair is **token level**: the node keeps its own length and structure,
    only the words the VL transcription spells differently are replaced. That
    keeps the retrieval shape of the node untouched (P58/P65 lesson) and keeps
    every number identical (number-lock).

    Returns ``(candidate, confidence, note)``.
    """
    old = str(old_text or "")
    vl = str(vl_text or "")
    old_tokens = _tokenize(old)
    if not old_tokens:
        return None, 0.0, "empty old text"

    best_line, best_score, best_coverage = _best_vl_line(fold(old), vl)
    if best_line is None:
        return None, 0.0, "no VL line matches the node"
    vl_tokens = _tokenize_vl(best_line)
    if not vl_tokens:
        return None, 0.0, "VL line has no tokens"

    repaired: list[str] = [token for token, _s, _e in old_tokens]
    changed = 0
    # Two passes: the first fixes the flagged words, the second can then use
    # the repaired neighbours as context for the remaining words.
    for _pass in range(3):
        pass_changed = 0
        for index, (token, _start, _end) in enumerate(old_tokens):
            current = repaired[index]
            if _is_number_token(current):
                continue
            span, score, context_score = _best_vl_span(old_tokens, index, vl_tokens, repaired)
            flagged = bool(garble_hits(current + " "))
            threshold = 0.55 if flagged else 0.70
            min_context = 0.25 if flagged else 0.5
            if (
                span
                and score >= threshold
                and context_score >= min_context
                and not _span_has_number(span)
            ):
                replacement = " ".join(span)
                if replacement != current:
                    repaired[index] = replacement
                    pass_changed += 1
        changed += pass_changed
        if pass_changed == 0:
            break

    candidate = " ".join(repaired).strip()
    if not candidate:
        return None, 0.0, "alignment produced no text"
    confidence = round(best_score, 3)
    note = f"token-level repair, {changed}/{len(old_tokens)} tokens changed"
    if garble_hits(candidate):
        return candidate, confidence, "candidate still contains a mojibake marker"
    if number_multiset(candidate) != number_multiset(old):
        return candidate, confidence, "number-lock would fail"
    if squeeze(fold(candidate)) not in squeeze(fold(vl)):
        return candidate, confidence, "provenance not literal in the VL page"
    return candidate, confidence, note


def _tokenize(text: str) -> list[tuple[str, int, int]]:
    return [(match.group(0), match.start(), match.end()) for match in re.finditer(r"\S+", text)]


def _tokenize_vl(text: str) -> list[tuple[str, int, int]]:
    """Tokenize a VL markdown line without the markdown decorations."""
    tokens: list[tuple[str, int, int]] = []
    for token, start, end in _tokenize(text):
        cleaned = token.strip("#*|>+-").strip()
        if cleaned:
            tokens.append((cleaned, start, end))
    return tokens


def _is_number_token(token: str) -> bool:
    return bool(NUMBER_TOKEN.fullmatch(token.strip(".,;:()[]"))) and any(char.isdigit() for char in token)


def _span_has_number(tokens: list[str]) -> bool:
    return any(_is_number_token(token) for token in tokens)


def _best_vl_span(
    old_tokens: list[tuple[str, int, int]],
    index: int,
    vl_tokens: list[tuple[str, int, int]],
    current_tokens: list[str],
) -> tuple[list[str] | None, float, float]:
    """Find the VL word span that best matches the old token at ``index``."""
    target = fold(current_tokens[index] if index < len(current_tokens) else old_tokens[index][0])
    if not target:
        return None, 0.0, 0.0
    context = [fold(token) for token in current_tokens]
    vl_context = [fold(token) for token, _s, _e in vl_tokens]
    best: tuple[list[str] | None, float, float] = (None, 0.0, 0.0)
    for start in range(len(vl_tokens)):
        for length in (1, 2, 3):
            if start + length > len(vl_tokens):
                break
            span = [token for token, _s, _e in vl_tokens[start : start + length]]
            if _span_has_number(span):
                continue
            span_folded = fold(" ".join(span))
            token_score = difflib.SequenceMatcher(None, target, span_folded, autojunk=False).ratio()
            context_score = _context_score(context, index, vl_context, start, length)
            score = 0.65 * token_score + 0.35 * context_score
            if score > best[1]:
                best = (span, score, context_score)
    return best


def _context_score(
    old_context: list[str],
    old_index: int,
    vl_context: list[str],
    vl_start: int,
    vl_length: int = 1,
) -> float:
    """How well the words around the match agree (guards against wrong words).

    The left neighbours sit before ``vl_start``; the right neighbours sit
    after the matched span, so the span length has to be taken into account.
    """
    matches = 0
    total = 0
    pairs = (
        (old_index - 1, vl_start - 1),
        (old_index - 2, vl_start - 2),
        (old_index + 1, vl_start + vl_length),
        (old_index + 2, vl_start + vl_length + 1),
    )
    for old_position, vl_position in pairs:
        if not (0 <= old_position < len(old_context)):
            continue
        total += 1
        if 0 <= vl_position < len(vl_context) and old_context[old_position] == vl_context[vl_position]:
            matches += 1
    return matches / total if total else 0.0


def _best_vl_line(folded_old: str, vl: str) -> tuple[str | None, float, float]:
    """Pick the VL line that best matches the node (coverage first, then precision)."""
    best: tuple[str | None, float, float] = (None, 0.0, 0.0)
    for line in vl.splitlines():
        if not line.strip() or "<table" in line or line.strip().startswith("<"):
            continue
        folded_line, _ = fold_with_map(line)
        if not folded_line.strip():
            continue
        matcher = difflib.SequenceMatcher(None, folded_old, folded_line, autojunk=False)
        common = sum(block.size for block in matcher.get_matching_blocks())
        coverage = common / max(len(folded_old), 1)
        precision = common / max(len(folded_line), 1)
        score = 0.75 * coverage + 0.25 * precision
        if score > best[1]:
            best = (line, score, coverage)
    if best[0] is None or best[2] < 0.45:
        return None, best[1], best[2]
    return best


# --------------------------------------------------------------------------- #
# corpus layers
# --------------------------------------------------------------------------- #

def layer_path(layer: str, document_id: str) -> Path:
    if layer == "clean":
        return CLEAN_FILE
    return LAYER_PATHS[layer] / f"{document_id}.json"


def resolve_vl_source(vl_source: str) -> Path:
    """Resolve a VL source path (evidence layer first, then repo-relative)."""
    text = str(vl_source or "").replace("\\", "/")
    if text.startswith("data/vl18_evidence/"):
        return EVIDENCE_ROOT / text[len("data/vl18_evidence/") :]
    return ROOT / text


def read_layer_nodes(layer: str, document_id: str) -> dict[str, dict[str, Any]]:
    if layer == "clean":
        nodes: dict[str, dict[str, Any]] = {}
        path = CLEAN_FILE
        if not path.is_file():
            return nodes
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    record = json.loads(line)
                    nodes[record["id"]] = record
        return nodes
    path = layer_path(layer, document_id)
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {node["id"]: node for node in data.get("nodes", [])}


def write_layer_nodes(layer: str, document_id: str, updates: dict[str, str]) -> Path:
    """Apply ``updates`` to one layer; the clean layer is streamed line by line."""
    if layer == "clean":
        path = CLEAN_FILE
        temp = path.with_suffix(".jsonl.p69tmp")
        changed = 0
        with path.open("r", encoding="utf-8") as source, temp.open("w", encoding="utf-8") as target:
            for line in source:
                if not line.strip():
                    continue
                record = json.loads(line)
                if record["id"] in updates:
                    record["content"] = updates[record["id"]]
                    record["source_sha256"] = sha256_text(record["content"])
                    changed += 1
                target.write(json.dumps(record, ensure_ascii=False) + "\n")
        os.replace(temp, path)
        if changed != len(updates):
            raise RuntimeError(f"clean layer updated {changed} records, expected {len(updates)}")
        return path
    path = layer_path(layer, document_id)
    data = json.loads(path.read_text(encoding="utf-8"))
    changed = 0
    for node in data.get("nodes", []):
        if node["id"] in updates:
            node["content"] = updates[node["id"]]
            changed += 1
    if changed != len(updates):
        raise RuntimeError(f"{layer} updated {changed} nodes, expected {len(updates)}")
    temp = path.with_suffix(".json.p69tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)
    return path


# --------------------------------------------------------------------------- #
# manifest handling
# --------------------------------------------------------------------------- #

def load_manifest(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"manifest not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def find_lot(manifest: dict[str, Any], lot_id: str) -> dict[str, Any]:
    for lot in manifest.get("lots", []):
        if lot.get("id") == lot_id:
            return lot
    raise KeyError(f"lot {lot_id} not found in the manifest")


def lot_is_signed(lot: dict[str, Any]) -> bool:
    return (
        str(lot.get("status") or "") == "approved"
        and bool(str(lot.get("owner_ruling_ref") or "").strip())
    )


def validate_lot(lot: dict[str, Any], allow_table: bool = False) -> list[str]:
    """Return the list of refusals for one lot (empty list = lot is appliable)."""
    problems: list[str] = []
    document_id = str(lot.get("document_id") or "")
    if not document_id:
        problems.append("lot has no document_id")
    for entry in lot.get("entries", []):
        node_id = str(entry.get("node_id") or "")
        label = f"{lot.get('id')}/{node_id}"
        if not node_id:
            problems.append(f"{label}: missing node_id")
            continue
        new_content = str(entry.get("new_content") or "")
        if not new_content:
            problems.append(f"{label}: missing new_content")
            continue
        if garble_hits(new_content):
            problems.append(f"{label}: new_content still contains a mojibake marker")
        old_sha = str(entry.get("old_content_sha256") or "")
        expected_layers = entry.get("expect_in_layers") or {}
        for layer, expected in expected_layers.items():
            nodes = read_layer_nodes(layer, document_id)
            node = nodes.get(node_id)
            if expected and node is None:
                problems.append(f"{label}: missing in layer '{layer}'")
                continue
            if not expected:
                if node is not None:
                    problems.append(f"{label}: declared absent in '{layer}' but the node exists")
                continue
            current_sha = sha256_text(str(node.get("content") or ""))
            if current_sha == sha256_text(new_content):
                # already applied — idempotent re-run, nothing to write
                continue
            if current_sha != old_sha:
                problems.append(
                    f"{label}: content changed in layer '{layer}' (sha {current_sha[:12]} != {old_sha[:12]})"
                )
            if node.get("is_table") and not allow_table:
                problems.append(f"{label}: table node needs --allow-table")
            if node.get("is_table") and not table_shape_ok(new_content):
                problems.append(f"{label}: new_content would break the table shape")
        vl_source = str(entry.get("vl_source") or "")
        if not vl_source:
            problems.append(f"{label}: missing vl_source")
        else:
            vl_path = resolve_vl_source(vl_source)
            if not vl_path.is_file():
                problems.append(f"{label}: vl_source not found ({vl_source})")
            else:
                vl_text = vl_path.read_text(encoding="utf-8")
                if squeeze(fold(new_content)) not in squeeze(fold(vl_text)):
                    problems.append(f"{label}: new_content is not literal in the VL source")
        old_nodes = read_layer_nodes("runtime", document_id)
        old_node = old_nodes.get(node_id)
        if old_node is not None:
            old_content = str(old_node.get("content") or "")
            if number_multiset(new_content) != number_multiset(old_content):
                problems.append(f"{label}: number-lock would fail")
    return problems


def lot_updates(lot: dict[str, Any]) -> dict[str, str]:
    return {
        str(entry["node_id"]): str(entry["new_content"])
        for entry in lot.get("entries", [])
        if entry.get("node_id") and entry.get("new_content")
    }


# --------------------------------------------------------------------------- #
# apply
# --------------------------------------------------------------------------- #

def apply_lot(
    lot: dict[str, Any],
    manifest_path: Path,
    allow_table: bool = False,
    report_prefix: str = "p69",
) -> dict[str, Any]:
    document_id = str(lot["document_id"])
    updates = lot_updates(lot)

    # Drop the nodes that already carry the new content (idempotent re-run).
    runtime_nodes = read_layer_nodes("runtime", document_id)
    pending_updates: dict[str, str] = {}
    already_applied: list[str] = []
    for node_id, content in updates.items():
        node = runtime_nodes.get(node_id)
        if node is not None and str(node.get("content") or "") == content:
            already_applied.append(node_id)
        else:
            pending_updates[node_id] = content

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = BACKUP_ROOT / f"p69_{lot['id']}_{stamp}"
    backup_dir.mkdir(parents=True, exist_ok=True)

    touched: list[Path] = []
    for layer in ("runtime", "experiment", "clean"):
        path = layer_path(layer, document_id)
        if path.is_file():
            shutil.copy2(path, backup_dir / f"{layer}__{path.name}")
            touched.append(path)
    shutil.copy2(manifest_path, backup_dir / manifest_path.name)

    written: list[Path] = []
    try:
        for layer in ("runtime", "experiment", "clean"):
            path = layer_path(layer, document_id)
            if not path.is_file():
                continue
            layer_updates = {
                node_id: content
                for node_id, content in pending_updates.items()
                for entry in lot.get("entries", [])
                if entry.get("node_id") == node_id
                and (entry.get("expect_in_layers") or {}).get(layer, False)
            }
            if not layer_updates:
                continue
            written.append(write_layer_nodes(layer, document_id, layer_updates))
    except Exception:
        for path in written:
            backup = backup_dir / f"{_layer_name(path, document_id)}__{path.name}"
            if backup.is_file():
                shutil.copy2(backup, path)
        raise

    report = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "lot": lot.get("id"),
        "document_id": document_id,
        "owner_ruling_ref": lot.get("owner_ruling_ref"),
        "backup_dir": str(backup_dir),
        "layers": [
            {
                "layer": _layer_name(path, document_id),
                "path": _display_path(path),
                "sha256_after": sha256_file(path),
            }
            for path in written
        ],
        "patched_node_ids": sorted(pending_updates),
        "already_applied_node_ids": sorted(already_applied),
    }
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / f"{report_prefix}_patch_{lot['id']}.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    report["report_path"] = str(report_path)
    return report


def _layer_name(path: Path, document_id: str) -> str:
    for layer, base in LAYER_PATHS.items():
        if path == base or (isinstance(base, Path) and base in path.parents):
            return layer
    return "unknown"


def _display_path(path: Path) -> str:
    """Repo-relative path when possible, absolute path otherwise."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


# --------------------------------------------------------------------------- #
# batch apply (P71)
# --------------------------------------------------------------------------- #

DOCUMENT_SLUGS = {
    "thông_tư_106": "TT106",
    "thông_tư_88": "TT88",
    "thông_tư_105": "TT105",
    "thông_tư_68": "TT68",
    "hướng_dẫn_cục_quân_y": "HDCQY",
}


def document_slug(document_id: str) -> str:
    """An ASCII file-name fragment for a document id."""
    if document_id in DOCUMENT_SLUGS:
        return DOCUMENT_SLUGS[document_id]
    ascii_only = "".join(char for char in document_id if char.isascii() and (char.isalnum() or char in "_-"))
    return ascii_only or "doc"


def lot_fully_applied(lot: dict[str, Any]) -> bool:
    """True when every entry of the lot already carries its new content."""
    document_id = str(lot.get("document_id") or "")
    updates = lot_updates(lot)
    if not updates:
        return False
    nodes = read_layer_nodes("runtime", document_id)
    for node_id, content in updates.items():
        node = nodes.get(node_id)
        if node is None or str(node.get("content") or "") != content:
            return False
    return True


def next_batch_number(document_id: str, report_prefix: str) -> int:
    """The next batch index for one document (one report per batch)."""
    pattern = f"{report_prefix}_patch_{document_slug(document_id)}_batch*.json"
    return len(list(REPORT_DIR.glob(pattern))) + 1


def apply_batch(
    manifest: dict[str, Any],
    manifest_path: Path,
    document_id: str,
    allow_table: bool = False,
    resume: bool = False,
    apply: bool = False,
    report_prefix: str = "p71",
) -> dict[str, Any]:
    """Apply every **signed** lot of one document, one transaction per lot.

    A refused lot stops the batch: the lots after it are not touched, so the
    owner can inspect the failure and resume with ``--resume`` later.
    """
    lots = sorted(
        (lot for lot in manifest.get("lots", []) if str(lot.get("document_id") or "") == document_id),
        key=lambda lot: str(lot.get("id")),
    )
    results: list[dict[str, Any]] = []
    for lot in lots:
        lot_id = str(lot.get("id"))
        if not lot_is_signed(lot):
            status = str(lot.get("status") or "")
            if status == "approved":
                # an inconsistent state: the owner marked the lot approved but
                # left the ruling reference empty - never apply it silently
                results.append(
                    {
                        "lot": lot_id,
                        "status": "refused",
                        "problems": ["status=approved but owner_ruling_ref is empty"],
                    }
                )
                break
            results.append(
                {
                    "lot": lot_id,
                    "status": "skipped",
                    "reason": f"status={status or 'missing'} (owner has not signed this lot)",
                }
            )
            continue
        problems = validate_lot(lot, allow_table=allow_table)
        if problems:
            results.append({"lot": lot_id, "status": "refused", "problems": problems})
            break
        if resume and lot_fully_applied(lot):
            results.append({"lot": lot_id, "status": "already-applied"})
            continue
        if not apply:
            results.append({"lot": lot_id, "status": "dry-run", "entries": len(lot.get("entries", []))})
            continue
        report = apply_lot(lot, manifest_path, allow_table=allow_table, report_prefix=report_prefix)
        results.append(
            {
                "lot": lot_id,
                "status": "applied",
                "report_path": report.get("report_path"),
                "backup_dir": report.get("backup_dir"),
                "patched_node_ids": report.get("patched_node_ids"),
                "already_applied_node_ids": report.get("already_applied_node_ids"),
            }
        )

    batch = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "document_id": document_id,
        "manifest": str(manifest_path),
        "dry_run": not apply,
        "resume": resume,
        "lots_total": len(lots),
        "applied": [item["lot"] for item in results if item["status"] == "applied"],
        "already_applied": [item["lot"] for item in results if item["status"] == "already-applied"],
        "skipped": [item["lot"] for item in results if item["status"] == "skipped"],
        "refused": [item["lot"] for item in results if item["status"] == "refused"],
        "results": results,
    }
    if apply:
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        number = next_batch_number(document_id, report_prefix)
        report_path = REPORT_DIR / f"{report_prefix}_patch_{document_slug(document_id)}_batch{number}.json"
        report_path.write_text(json.dumps(batch, ensure_ascii=False, indent=2), encoding="utf-8")
        batch["report_path"] = str(report_path)
    return batch


# --------------------------------------------------------------------------- #
# ruling sheet
# --------------------------------------------------------------------------- #

def build_ruling_sheet(lot: dict[str, Any], nodes: dict[str, dict[str, Any]]) -> str:
    lines = [
        f"# Ruling sheet — {lot['id']} ({lot.get('lot')})",
        "",
        f"- **Văn bản:** `{lot.get('document_id')}` · **Nhóm rủi ro:** {lot.get('risk_class')}",
        f"- **Trạng thái manifest hiện tại:** `{lot.get('status')}` · **owner_ruling_ref:** `{lot.get('owner_ruling_ref') or '(chưa ký)'}`",
        "- **Cách ký:** sửa `docs/quality/p69_text_patch_manifest.json` → entry của lô này: "
        "`\"status\": \"approved\"`, `\"owner_ruling_ref\": \"<mã ruling>\"`, `\"signed_by\": \"<tên>\"`, `\"signed_at\": \"<ISO8601>\"`.",
        "- Agent **không** tự tick, không tự đặt `status`, không tự sửa kỳ vọng acceptance.",
        "",
        "| # | node_id | trang | tier | verification | old content | new content (đề xuất) | số | lớp |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for index, entry in enumerate(lot.get("entries", []), start=1):
        node = nodes.get(str(entry.get("node_id")), {})
        metadata = node.get("metadata") or {}
        old_content = str(entry.get("old_content_preview") or node.get("content") or "")
        new_content = str(entry.get("new_content") or "")
        # Escape the table separator outside the f-string: a backslash inside
        # an f-string expression is a SyntaxError on Python 3.11 (PEP 701 only
        # allows it from 3.12 on, and CI runs 3.11).
        old_preview = old_content.replace("|", "\\|")[:120]
        new_preview = new_content.replace("|", "\\|")[:120]
        numbers = ",".join(sorted(number_multiset(old_content)))
        layers = ",".join(
            layer for layer, expected in (entry.get("expect_in_layers") or {}).items() if expected
        )
        lines.append(
            f"| {index} | `{entry.get('node_id')}` | {entry.get('page')} | {entry.get('tier')} | "
            f"{metadata.get('verification_status', entry.get('verification_status', '-'))} | "
            f"{old_preview} | {new_preview} | "
            f"{numbers or '-'} | {layers} |"
        )
    lines += [
        "",
        "## Đối chiếu bắt buộc",
        "",
        "- Mỗi node tier A / bảng (tier D): đối chiếu **render PDF 200 DPI** (`scripts/render_table_page.py <doc> <page> --dpi 200`).",
        "- Số trong bảng điểm phải **giống hệt** bản cũ (number-lock) — chỉ sửa chữ.",
        "- Nếu chữ đề xuất **sai so với PDF**: sửa `new_content` trong manifest cho đúng rồi mới ký.",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def main(argv: list[str] | None = None) -> int:
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--lot", help="lot id, e.g. P69-L01")
    parser.add_argument(
        "--batch",
        help="apply every signed lot of one document, e.g. thông_tư_106",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="with --batch: skip the lots whose content is already applied",
    )
    parser.add_argument("--apply", action="store_true", help="write the lot (default is a dry run)")
    parser.add_argument("--ruling-sheet", action="store_true", help="write the owner ruling sheet")
    parser.add_argument("--out", help="output path for the ruling sheet")
    parser.add_argument("--list-lots", action="store_true")
    parser.add_argument("--allow-table", action="store_true", help="permit table nodes")
    args = parser.parse_args(argv)

    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)

    if args.list_lots:
        for lot in manifest.get("lots", []):
            signed = "signed" if lot_is_signed(lot) else "pending"
            print(
                f"{lot.get('id'):10} {signed:8} {lot.get('document_id'):20} "
                f"{lot.get('risk_class'):3} entries={len(lot.get('entries', []))} {lot.get('lot')}"
            )
        return 0

    if not args.lot and not args.batch:
        parser.error("--lot or --batch is required (or use --list-lots)")

    if args.batch:
        prefix = "p69" if Path(args.manifest) == DEFAULT_MANIFEST else "p71"
        batch = apply_batch(
            manifest,
            manifest_path,
            args.batch,
            allow_table=args.allow_table,
            resume=args.resume,
            apply=args.apply,
            report_prefix=prefix,
        )
        if args.apply:
            print(f"APPLIED BATCH {args.batch}: {len(batch['applied'])} lot(s) written")
            for item in batch["results"]:
                if item["status"] == "applied":
                    print(f"  {item['lot']}: {item['report_path']}")
                elif item["status"] == "refused":
                    print(f"  {item['lot']}: REFUSED ({len(item['problems'])} problem(s))")
                    for problem in item["problems"]:
                        print(f"    - {problem}")
                else:
                    print(f"  {item['lot']}: {item['status']}")
            print(f"batch report -> {batch.get('report_path')}")
            return 2 if batch["refused"] else 0
        print(
            f"DRY-RUN BATCH {args.batch}: {len(batch['applied']) + len(batch['already_applied'])} "
            f"lot(s) would be applied ({batch['lots_total']} lot(s) in the manifest)"
        )
        for item in batch["results"]:
            if item["status"] == "refused":
                print(f"  {item['lot']}: REFUSED ({len(item['problems'])} problem(s))")
                for problem in item["problems"]:
                    print(f"    - {problem}")
            elif item["status"] != "skipped":
                print(f"  {item['lot']}: {item['status']}")
        return 1 if batch["refused"] else 0

    lot = find_lot(manifest, args.lot)
    document_id = str(lot["document_id"])
    nodes = read_layer_nodes("runtime", document_id)

    if args.ruling_sheet:
        out = Path(args.out) if args.out else REPORT_DIR / f"p69_ruling_{lot['id']}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(build_ruling_sheet(lot, nodes), encoding="utf-8")
        print(f"ruling sheet -> {out}")
        return 0

    if not lot_is_signed(lot):
        status = str(lot.get("status") or "")
        if status == "approved":
            print(f"REFUSED {lot['id']}: status=approved but owner_ruling_ref is empty")
            return 2
        print(f"SKIPPED {lot['id']}: status={status or 'missing'} (owner has not signed this lot)")
        return 0

    problems = validate_lot(lot, allow_table=args.allow_table)
    if problems:
        print(f"REFUSED {lot['id']}: {len(problems)} problem(s)")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    if not args.apply:
        print(f"DRY-RUN {lot['id']}: {len(lot.get('entries', []))} entry/entries would be applied")
        for entry in lot.get("entries", []):
            print(
                f"  {entry.get('node_id')}: {str(entry.get('old_content_preview') or '')[:60]!r} "
                f"-> {str(entry.get('new_content') or '')[:60]!r}"
            )
        return 0

    report = apply_lot(lot, manifest_path, allow_table=args.allow_table)
    print(f"APPLIED {lot['id']} -> {report['report_path']}")
    print(f"backup: {report['backup_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

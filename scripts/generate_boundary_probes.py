# -*- coding: utf-8 -*-
"""Generate boundary-probe questions around the corpus's numeric thresholds.

Why: two real defects were caught by hand-probing boundary values - the BMI
comparator inversion (AC-21 answered the OPPOSITE of the corpus rule) and the
missing threshold echo for sub-threshold myopia (HQ-02). The lesson recorded
in ACCEPTANCE_TIMELINE: boundary values are where parser/route gaps hide, so
the probe must cover them systematically instead of relying on frozen sets.

The generator is READ-ONLY w.r.t. the running system: it reads the canonical
facts (EligibilityGraph) and writes a DRAFT probe dataset plus a report.
Every expectation traces to a corpus fact id (or a cited rule chunk for the
eligibility thresholds); nothing is guessed by the agent. Rows whose expected
outcome is a deferral ("cho điểm theo mục 1.1/1.2") are skipped and logged -
a probe must have one checkable outcome.

Blood-pressure and pulse bands are deliberately NOT generated yet: their
canonical rows are the known (2b) gap (missing from medical_scores), so a
probe there would only re-measure the gap instead of testing boundaries.

Usage:
    python scripts/generate_boundary_probes.py
        --out data/exports/analysis/boundary_probes_draft.json
        --report data/exports/analysis/boundary_probes_report.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.graph.eligibility_graph import EligibilityGraph  # noqa: E402


def fold(text: str) -> str:
    """Diacritic-insensitive fold used to match garbled OCR conditions."""
    decomposed = unicodedata.normalize("NFD", str(text).replace("đ", "d"))
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn").lower()


def parse_number(token: str) -> float:
    return float(token.replace(",", "."))


def signed_diopters(folded_condition: str) -> list[float]:
    """Signed diopter values appearing in a folded condition ('- 3d', '+1,5d')."""
    out: list[float] = []
    for match in re.finditer(r"([+-])\s*(\d+(?:[.,]\d+)?)\s*d\b", folded_condition):
        value = parse_number(match.group(2))
        out.append(-value if match.group(1) == "-" else value)
    return out


def fmt(value: float) -> str:
    text = f"{value:g}".replace(".", ",")
    return text


def build_probes() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (probes, skipped) - probes in harness dataset shape + extras."""
    graph = EligibilityGraph.build()
    facts = list(getattr(graph, "facts", []) or [])
    probes: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    seq = 0

    def add(
        domain: str,
        query: str,
        tokens: list[str],
        doc_ids: list[str],
        pages: list[int],
        source: dict[str, Any],
        note: str,
    ) -> None:
        nonlocal seq
        seq += 1
        probes.append(
            {
                "id": f"BP-{seq:02d}",
                "category": f"boundary_probe_{domain}",
                "query": query,
                "expected_document_ids": doc_ids,
                "expected_pages": pages,
                "expected_answer_tokens": tokens,
                "expect_refusal": False,
                "status": "draft_pending_owner_review",
                "source": source,
                "note": note,
            }
        )

    # --- Score bands from canonical facts (myopia, hyperopia, acuity) -------
    myopia_bands: list[tuple[float, float, float, str]] = []  # (lo, hi, score, fact_id)
    myopia_tro_len_garbled: list[tuple[float, str, str]] = []  # (score, fact_id, condition)
    hyperopia_bands: list[tuple[float, float, float, str]] = []
    acuity_pairs: list[tuple[float, float, float, str]] = []  # (right, total, score, fact_id)
    acuity_band_rows: list[tuple[float, float, float, str]] = []

    for fact in facts:
        condition = fold(fact.get("condition") or "")
        value = fact.get("value")
        value_type = str(fact.get("value_type") or "")
        fact_id = str(fact.get("id") or "")
        if value_type != "score" or value is None:
            continue
        score = float(value)

        if re.search(r"\bcan thi\b", condition):
            diopters = signed_diopters(condition)
            if "cho diem theo muc" in condition:
                skipped.append({"fact_id": fact_id, "reason": "deferral row (cho diem theo muc 1.1/1.2) - no single checkable score"})
                continue
            if len(diopters) == 2:
                lo, hi = sorted(diopters)  # e.g. -4 <= v < -3
                myopia_bands.append((lo, hi, score, fact_id))
            elif len(diopters) == 1 and "tro len" in condition:
                # "từ -5D trở lên" row: contiguous below the sibling band's hi
                myopia_bands.append((diopters[0] - 100.0, diopters[0], score, fact_id))
            elif "tro len" in condition:
                # Threshold digit garbled in the OCR ("- SD"); the value (6) is
                # intact. Infer the threshold from sibling-band continuity
                # (the most negative parsed lo) and flag for owner review.
                myopia_tro_len_garbled.append((score, fact_id, condition))
            else:
                skipped.append({"fact_id": fact_id, "reason": f"unparseable condition ({condition[:60]})"})

        if "vien thi" in condition:
            diopters = signed_diopters(condition)
            if "cho diem theo muc" in condition:
                skipped.append({"fact_id": fact_id, "reason": "deferral row (cho diem theo muc 1.1) - no single checkable score"})
                continue
            if len(diopters) == 2:
                lo, hi = sorted(diopters)
                hyperopia_bands.append((lo, hi, score, fact_id))
            else:
                skipped.append({"fact_id": fact_id, "reason": f"unparseable condition ({condition[:60]})"})

        if "tong thi luc 2 mat" in condition:
            fractions = [parse_number(m) for m in re.findall(r"(\d+(?:[.,]\d+)?)\s*/\s*10", condition)]
            if len(fractions) == 2:
                # Condition column order is inconsistent across rows; the total
                # is the sum of both eyes so it is always >= the right eye.
                right, total = min(fractions), max(fractions)
                acuity_pairs.append((right, total, score, fact_id))
            else:
                skipped.append({"fact_id": fact_id, "reason": f"unparseable acuity condition ({condition[:60]})"})
        elif re.match(r"^\d", condition.strip()) and "/10" in condition and "tong" not in condition:
            # Band rows without the header: "6,7/10 13/10-15/10" (right, total
            # range) or "6/10-12/10 1, 2, 3, 4, 5/10" (total range, right list).
            # "6,7/10 13/10-15/10": right eye, then total range.
            m = re.match(
                r"^(\d+(?:[.,]\d+)?)\s*/\s*10\s+(\d+(?:[.,]\d+)?)\s*/\s*10\s*-\s*(\d+(?:[.,]\d+)?)\s*/\s*10$",
                condition.strip(),
            )
            if m:
                right = parse_number(m.group(1))
                total_lo, total_hi = parse_number(m.group(2)), parse_number(m.group(3))
                acuity_band_rows.append((right, (total_lo + total_hi) / 2.0, score, fact_id))
                continue
            # "6/10-12/10 1, 2, 3, 4, 5/10": total range, then right-eye list.
            m = re.match(
                r"^(\d+(?:[.,]\d+)?)\s*/\s*10\s*-\s*(\d+(?:[.,]\d+)?)\s*/\s*10\s+(.+)$",
                condition.strip(),
            )
            if m:
                total_lo, total_hi = parse_number(m.group(1)), parse_number(m.group(2))
                rights = [parse_number(x) for x in re.findall(r"(\d+(?:[.,]\d+)?)", m.group(3))]
                if rights:
                    right = sorted(rights)[len(rights) // 2]
                    acuity_band_rows.append((right, (total_lo + total_hi) / 2.0, score, fact_id))
                    continue
            skipped.append({"fact_id": fact_id, "reason": f"unparseable acuity band row ({condition[:60]})"})

    # Garbled "từ -XD trở lên" rows: infer the threshold from sibling-band
    # continuity (the most negative parsed lo) and flag for owner review.
    if myopia_tro_len_garbled and myopia_bands:
        inferred = min(lo for lo, _, _, _ in myopia_bands)
        for score, fact_id, condition in myopia_tro_len_garbled:
            add(
                "myopia_score",
                f"Người cận thị {fmt(abs(inferred))} diop được tính mấy điểm theo Thông tư 105?",
                [f"{fmt(score)} điểm"],
                ["thông_tư_105"],
                [23],
                {
                    "fact_id": fact_id,
                    "band": [inferred - 100.0, inferred],
                    "value_type": "score",
                    "threshold_inferred": True,
                },
                f"boundary with threshold INFERRED ({fmt(inferred)}) from sibling-band "
                f"continuity; condition text garbled ('{condition.strip()[:40]}'); value {fmt(score)} from the fact row",
            )
            add(
                "myopia_score",
                f"Người cận thị {fmt(abs(inferred) + 0.5)} diop được tính mấy điểm theo Thông tư 105?",
                [f"{fmt(score)} điểm"],
                ["thông_tư_105"],
                [23],
                {
                    "fact_id": fact_id,
                    "band": [inferred - 100.0, inferred],
                    "value_type": "score",
                    "threshold_inferred": True,
                },
                f"interior just past the inferred edge expecting {fmt(score)} points",
            )

    # Myopia score probes: boundary (band start, inclusive) + interior point.
    for lo, hi, score, fact_id in sorted(myopia_bands, key=lambda b: -b[1]):
        band_hi = hi  # "từ hi đến dưới lo": values in [lo, hi)
        add(
            "myopia_score",
            f"Người cận thị {fmt(abs(band_hi))} diop được tính mấy điểm theo Thông tư 105?",
            [f"{fmt(score)} điểm"],
            ["thông_tư_105"],
            [23],
            {"fact_id": fact_id, "band": [lo, hi], "value_type": "score"},
            f"boundary: value at band start (inclusive) expecting {fmt(score)} points",
        )
        if lo < -100:
            # Open-ended band ("từ -5D trở lên"): interior just past the edge.
            interior = hi - 0.5
        else:
            interior = (lo + hi) / 2.0
        if abs(interior - band_hi) > 1e-9:
            add(
                "myopia_score",
                f"Người cận thị {fmt(abs(interior))} diop được tính mấy điểm theo Thông tư 105?",
                [f"{fmt(score)} điểm"],
                ["thông_tư_105"],
                [23],
                {"fact_id": fact_id, "band": [lo, hi], "value_type": "score"},
                f"interior of band expecting {fmt(score)} points",
            )

    # Hyperopia score probes: same shape.
    for lo, hi, score, fact_id in sorted(hyperopia_bands, key=lambda b: b[0]):
        add(
            "hyperopia_score",
            f"Người bị viễn thị {fmt(lo)} độ được tính mấy điểm theo Thông tư 105?",
            [f"{fmt(score)} điểm"],
            ["thông_tư_105"],
            [23],
            {"fact_id": fact_id, "band": [lo, hi], "value_type": "score"},
            f"boundary: band start (inclusive) expecting {fmt(score)} points",
        )
        interior = (lo + hi) / 2.0
        if abs(interior - lo) > 1e-9:
            add(
                "hyperopia_score",
                f"Người bị viễn thị {fmt(interior)} độ được tính mấy điểm theo Thông tư 105?",
                [f"{fmt(score)} điểm"],
                ["thông_tư_105"],
                [23],
                {"fact_id": fact_id, "band": [lo, hi], "value_type": "score"},
                f"interior of band expecting {fmt(score)} points",
            )

    # Acuity probes: exact pairs from facts + representative interior points of
    # the two band rows (right eye / total ranges).
    for right, total, score, fact_id in sorted(acuity_pairs, key=lambda p: -p[1]):
        add(
            "acuity",
            f"Thị lực mắt phải {fmt(right)}/10 và tổng thị lực 2 mắt {fmt(total)}/10 được tính mấy điểm theo Thông tư 105?",
            [f"{fmt(score)} điểm"],
            ["thông_tư_105"],
            [23],
            {"fact_id": fact_id, "pair": [right, total], "value_type": "score"},
            f"exact corpus pair expecting {fmt(score)} points",
        )
    for right, total, score, fact_id in acuity_band_rows:
        # Band rows carry ranges; probe a representative interior point chosen
        # deterministically (midpoint of the total range, the row's right value).
        add(
            "acuity",
            f"Thị lực mắt phải {fmt(right)}/10 và tổng thị lực 2 mắt {fmt(total)}/10 được tính mấy điểm theo Thông tư 105?",
            [f"{fmt(score)} điểm"],
            ["thông_tư_105"],
            [23],
            {"fact_id": fact_id, "band_row": [right, total], "value_type": "score"},
            f"representative interior of band row expecting {fmt(score)} points",
        )

    # --- Eligibility boundaries (rule chunks, not score facts) --------------
    # Myopia >1.5 diop disqualifies (HDCQY p2 / anchor rule_disqualify_refraction).
    for value, direction in ((1.4, "under"), (1.5, "at"), (1.6, "over")):
        if direction == "over":
            tokens = ["cận thị lớn hơn 1,5 diop"]
            note = "over threshold: disqualified, reason must quote the 1,5 diop rule"
        else:
            tokens = ["không có tiêu chí nào"]
            note = "not over threshold: must conclude no disqualifying criterion AND echo the 1,5 threshold"
        add(
            "myopia_eligibility",
            f"Công dân cận thị {fmt(value)} diop có được gọi nhập ngũ không?",
            tokens,
            ["hướng_dẫn_cục_quân_y"],
            [2],
            {"rule_chunk": "hướng_dẫn_cục_quân_y p2 (cận thị lớn hơn 1,5 diop)", "value": value},
            f"boundary {fmt(value)} diop ({direction})",
        )
    # BMI <18.0 or >29.9 disqualifies (TT68 p1 chunk_0036-0038; HDCQY p2 chunk_0049).
    for value, direction in ((17.9, "under"), (18.0, "at_low"), (25.0, "interior"), (29.9, "at_high"), (30.0, "over")):
        if direction in ("under", "over"):
            tokens = ["BMI ngoài ngưỡng"]
            note = "outside [18.0, 29.9]: disqualified with the threshold reason"
        else:
            tokens = ["không có tiêu chí nào"]
            note = "inside/at threshold: strict inequality means NOT disqualified"
        add(
            "bmi_eligibility",
            f"Chỉ số BMI {fmt(value)} có được gọi nhập ngũ không?",
            tokens,
            ["hướng_dẫn_cục_quân_y"],
            [2],
            {"rule_chunks": ["thông_tư_68 p1 chunk_0037-0038", "hướng_dẫn_cục_quân_y p2 chunk_0049"], "value": value},
            f"boundary BMI {fmt(value)} ({direction})",
        )
    # Hyperopia at any level disqualifies (one probe is enough for the boundary
    # concept: the rule has no numeric threshold).
    add(
        "hyperopia_eligibility",
        "Công dân bị viễn thị 2 độ có được gọi nhập ngũ không?",
        ["viễn thị"],
        ["hướng_dẫn_cục_quân_y"],
        [2],
        {"rule_chunk": "hướng_dẫn_cục_quân_y p2 (viễn thị các mức độ)", "value": 2.0},
        "rule without numeric threshold: any level disqualifies",
    )

    return probes, skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args(argv)

    probes, skipped = build_probes()
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "draft_pending_owner_review",
        "questions": probes,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report = {
        "generated_at": payload["generated_at"],
        "probes": len(probes),
        "by_domain": {},
        "skipped_rows": skipped,
    }
    for probe in probes:
        domain = probe["category"].replace("boundary_probe_", "")
        report["by_domain"][domain] = report["by_domain"].get(domain, 0) + 1
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"probes": len(probes), "by_domain": report["by_domain"], "skipped": len(skipped)}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

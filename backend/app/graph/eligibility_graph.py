"""Eligibility graph over canonical DOCX facts and the three guidance rules.

This is a deterministic read layer: it maps a condition to its score facts and
to the governing rule, then returns an evidence-backed summary for the prompt.
It never invents a score that is not in the canonical store.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.core.paths import ROOT
from app.graph.condition_parser import condition_label, parse_conditions

FACTS = ROOT / "data" / "canonical" / "medical_scores_docx.json"
RULES = ROOT / "data" / "canonical" / "medical_scores.json"

CONDITION_PATTERNS = (
    ("thị lực", "refraction"),
    ("viễn thị", "refraction"),
    ("cận thị", "refraction"),
    ("loạn thị", "astigmatism"),
    ("bmi", "bmi"),
)
DISQUALIFY_HINT = "không gọi nhập ngũ"
DIOPTER_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*D", re.IGNORECASE)
BMI_RE = re.compile(
    r"BMI[^0-9]*(dưới|nhỏ hơn|<|trên|lớn hơn|>)\s*(\d+(?:[.,]\d+)?)",
    re.IGNORECASE,
)
_BMI_BARE_RE = re.compile(r"BMI[^0-9]{0,20}(\d+(?:[.,]\d+)?)", re.IGNORECASE)
VERSION_NOTE = "VBHN 88 là văn bản hợp nhất được ưu tiên; TT105 đã được TT106 sửa đổi."


class EligibilityGraph:
    def __init__(self, facts: list[dict[str, Any]], rules: list[dict[str, Any]]) -> None:
        self.facts = [f for f in facts if f.get("authoritative")]
        self.rules = rules

    @classmethod
    def build(cls, facts_path: Path = FACTS, rules_path: Path = RULES) -> EligibilityGraph:
        facts = json.loads(facts_path.read_text(encoding="utf-8")).get("facts", [])
        rules = json.loads(rules_path.read_text(encoding="utf-8")).get("rules", [])
        return cls(facts=facts, rules=rules)

    @staticmethod
    def condition_kind(query: str) -> str | None:
        lowered = query.lower()
        for needle, kind in CONDITION_PATTERNS:
            if needle in lowered:
                return kind
        return None

    def decide_multi(self, query: str) -> dict[str, Any]:
        """Return a decision for every condition present in a compound query."""
        conditions = parse_conditions(query)
        if not conditions:
            return {"decided": False, "reason": "no recognized condition", "decisions": []}

        decisions: list[dict[str, Any]] = []
        disqualified: list[dict[str, Any]] = []
        for condition in conditions:
            value = condition.value
            if condition.kind == "myopia":
                above = (
                    condition.direction == "trên" and value is not None and value >= 1.5
                )
                if value is not None and (value > 1.5 or above):
                    decision = self._disqualify(condition, "cận thị lớn hơn 1,5 diop")
                else:
                    decision = {
                        "decided": False,
                        "condition": condition.kind,
                        "value": value,
                        "status": "undecided_missing_value",
                        "reason": "không đủ mức độ cận thị để chốt loại",
                    }
            elif condition.kind == "hyperopia":
                decision = self._disqualify(condition, "viễn thị các mức độ")
            elif condition.kind == "bmi":
                # Bare stated values use the strict source thresholds
                # ("nho hon 18,0 hoac lon hon 29,9" in the Cuc guide);
                # comparator statements keep inclusive threshold semantics.
                bare_outside = (
                    condition.direction is None
                    and value is not None
                    and (value < 18.0 or value > 29.9)
                )
                if bare_outside or (
                    condition.direction == "dưới"
                    and value is not None
                    and value <= 18.0
                ) or (
                    condition.direction == "trên"
                    and value is not None
                    and value >= 29.9
                ):
                    decision = self._disqualify(condition, "BMI ngoài ngưỡng 18,0–29,9")
                else:
                    decision = {
                        "decided": False,
                        "condition": condition.kind,
                        "value": value,
                        "status": "undecided_missing_value",
                        "reason": "không đủ ngưỡng BMI để chốt loại",
                    }
            elif condition.kind == "astigmatism":
                # Canonical (2b), owner-approved 2026-12-26: the old exact
                # match compared the SCORE (2/3) against the queried DIOPTER
                # value (0.5/1.5) - band semantics make exact-match wrong by
                # construction, and the store had no matchable fact anyway.
                # Band containment over the signed facts mirrors
                # diopter_bands._band_for; values still come from the store.
                from app.grounding.astigmatism_bands import (
                    astigmatism_bands,
                    band_for,
                    band_label,
                )

                band = band_for(value, astigmatism_bands()) if value is not None else None
                if band is not None:
                    decision = {
                        "decided": True,
                        "condition": condition.kind,
                        "value": value,
                        "status": "scored",
                        "conclusion": f"{band['score']} điểm",
                        "reason": f"{band_label(band)} theo canonical fact đã ký {band['fact_id']}",
                        "fact_ids": [band["fact_id"]],
                        "pages": [band["page"]],
                    }
                else:
                    decision = {
                        "decided": False,
                        "condition": condition.kind,
                        "value": value,
                        "status": "undecided_missing_fact",
                        "reason": "chưa có điểm đã kiểm chứng cho mức loạn thị này",
                    }
            else:
                decision = {
                    "decided": False,
                    "condition": condition.kind,
                    "value": value,
                    "status": "not_eligibility_condition",
                    "reason": "không phải điều kiện loại",
                }

            if decision.get("decided") and DISQUALIFY_HINT in str(decision.get("conclusion", "")):
                disqualified.append(decision)
            decisions.append(decision)

        if disqualified:
            return {
                "decided": True,
                "disqualified": True,
                "conclusion": DISQUALIFY_HINT,
                "reason": "; ".join(
                    str(item.get("reason", "")) for item in disqualified
                ),
                "decisions": decisions,
                "pages": [2],
                "version_note": VERSION_NOTE,
            }
        return {
            "decided": False,
            "disqualified": False,
            "conclusion": "chưa đủ dữ liệu để kết luận",
            "decisions": decisions,
            "version_note": VERSION_NOTE,
        }

    def _disqualify(self, condition: Any, reason: str) -> dict[str, Any]:
        return {
            "decided": True,
            "condition": condition.kind,
            "value": condition.value,
            "label": condition_label(condition),
            "status": "disqualified",
            "conclusion": f"{DISQUALIFY_HINT} ({reason})",
            "reason": reason,
            "fact_ids": [],
            "pages": [2],
        }

    def decide(self, query: str) -> dict[str, Any]:
        """Return a deterministic decision, or decided=False when data is missing."""
        kind = self.condition_kind(query)
        if not kind:
            return {"decided": False, "reason": "no recognized condition"}

        lowered = query.lower()
        decision: dict[str, Any] = {
            "decided": False,
            "condition": kind,
            "value": None,
            "conclusion": "không đủ dữ liệu để kết luận",
            "reason": "",
            "rule_ids": [],
            "fact_ids": [],
            "pages": [],
            "version_note": VERSION_NOTE,
        }
        facts = self.supporting_facts(query)

        if "viễn thị" in lowered:
            decision.update({
                "decided": True,
                "conclusion": "không gọi nhập ngũ (viễn thị các mức độ)",
                "reason": "tiêu chuẩn riêng, không cho điểm phân loại sức khỏe",
            })
        elif "cận thị" in lowered:
            match = DIOPTER_RE.search(query)
            value = float(match.group(1).replace(",", ".")) if match else None
            decision["value"] = value
            if value is not None and value > 1.5:
                decision.update({
                    "decided": True,
                    "conclusion": "không gọi nhập ngũ (cận thị lớn hơn 1,5 diop)",
                    "reason": "tiêu chuẩn riêng, không cho điểm phân loại sức khỏe",
                })
            else:
                decision.update({
                    "conclusion": "không bị loại bởi tiêu chuẩn riêng; cần xếp loại chung",
                    "reason": "cận thị không lớn hơn 1,5 diop",
                })
        elif kind == "bmi":
            match = BMI_RE.search(query)
            if match:
                direction, raw_value = match.group(1).lower(), match.group(2).replace(",", ".")
                value = float(raw_value)
                decision["value"] = value
                # The query states the boundary itself ("trên 29,9"), so the
                # captured value is the threshold — compare inclusively.
                if (direction in {"dưới", "nhỏ hơn", "<"} and value <= 18.0) or (
                    direction in {"trên", "lớn hơn", ">"} and value >= 29.9
                ):
                    decision.update({
                        "decided": True,
                        "conclusion": "không gọi nhập ngũ (BMI ngoài ngưỡng 18,0–29,9)",
                        "reason": "tiêu chuẩn riêng, không cho điểm phân loại sức khỏe",
                    })
            else:
                bare = _BMI_BARE_RE.search(query)
                if bare:
                    value = float(bare.group(1).replace(",", "."))
                    if 10.0 <= value <= 60.0:
                        decision["value"] = value
                        if value < 18.0 or value > 29.9:
                            decision.update({
                                "decided": True,
                                "conclusion": "không gọi nhập ngũ (BMI ngoài ngưỡng 18,0–29,9)",
                                "reason": "tiêu chuẩn riêng, không cho điểm phân loại sức khỏe",
                            })
        elif kind == "astigmatism":
            # TT105 Appendix I muc 4 (p23-24): sinh ly/<1D = 2 diem; >=1D = 3
            # diem; post-surgical scored by muc 1.1 + 1. The previous reason
            # claimed the >=1D band was uncertified - false against the corpus
            # (and the official text, cross-checked 2026-12-24).
            decision.update({
                "conclusion": "loạn thị được chấm điểm theo Phụ lục I (sinh lý/<1D: 2 điểm; từ 1D trở lên: 3 điểm)",
                "reason": "mức sinh lý hoặc dưới 1D được 2 điểm; mức từ 1D trở lên được 3 điểm; loạn thị đã phẫu thuật, hết loạn thị cho điểm theo mục 1.1 và tăng lên 1 điểm",
            })

        decision["fact_ids"] = [str(fact.get("id")) for fact in facts]
        decision["pages"] = sorted({int(fact.get("page", 0)) for fact in facts if fact.get("page")})
        decision["rule_ids"] = [
            str(rule.get("id"))
            for rule in self.rules
            if any(
                hint in str(rule.get("raw_text", "")).lower()
                for hint in ("không gọi nhập ngũ", "loại 1", "không cho điểm")
            )
        ]
        return decision

    def supporting_facts(self, query: str) -> list[dict[str, Any]]:
        kind = self.condition_kind(query)
        if not kind:
            return []
        needle = {
            "refraction": ("thị", "diop", "d"),
            "astigmatism": ("loạn",),
            "bmi": ("bmi",),
        }[kind]
        matched: list[dict[str, Any]] = []
        for fact in self.facts:
            condition = str(fact.get("condition", "")).lower()
            if any(item in condition for item in needle):
                matched.append(fact)
        return matched[:12]

    def summary(self, query: str) -> str:
        """Return a short rule chain suitable for appending to a grounded prompt."""
        kind = self.condition_kind(query)
        if not kind:
            return ""
        facts = self.supporting_facts(query)
        rule_texts = [
            f"{rule['condition']} [trang {rule['page']}]"
            for rule in self.rules
            if DISQUALIFY_HINT in str(rule.get("raw_text", "")).lower()
            or "loại 1" in str(rule.get("raw_text", "")).lower()
            or "không cho điểm" in str(rule.get("raw_text", "")).lower()
        ]
        fact_texts = [
            f"{fact['condition']} = {int(float(fact['value']))} điểm "
            f"[{fact['document_id']} trang {fact['page']}]"
            for fact in facts
        ]
        parts = ["CANONICAL RULE CHAIN (DOCX source):"]
        parts.extend(f"- {text}" for text in rule_texts)
        parts.extend(f"- {text}" for text in fact_texts)
        decision = self.decide(query)
        if decision["decided"]:
            parts.append(f"- DECISION: {decision['conclusion']}")
            parts.append(f"- Version: {VERSION_NOTE}")
        return "\n".join(parts)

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

ROOT = Path(__file__).resolve().parents[3]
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
        elif kind == "astigmatism":
            decision.update({
                "conclusion": "chưa đủ fact authoritative để chốt điểm loạn thị",
                "reason": "chỉ có fact 2 điểm cho mức sinh lý/<1D; thiếu fact mức ≥1D",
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

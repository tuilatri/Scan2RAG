"""Parse one query into explicit health conditions.

Vietnamese users write "3 độ" as often as "3D"; this parser understands both.
It never assigns a score — that belongs to the canonical fact layer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_DEGREE_RE = r"(\d+(?:[.,]\d+)?)\s*(?:D|độ|diop)"
# The separator is LAZY on purpose. With a greedy [^0-9]{0,20} the engine eats
# " nhỏ " and then matches the bare "hơn" alternative, so "BMI nhỏ hơn 18,0"
# parsed as direction "trên" (measured: AC-21 fell through to a stale BMI branch
# and was answered with the opposite of the rule). Lazy gives the alternation
# first chance at the earliest position, so "nhỏ hơn" is captured and the
# normalisation below maps it to "dưới".
_BMI_RE = re.compile(
    r"bmi[^0-9]{0,20}?(dưới|nhỏ hơn|thấp hơn|<|trên|lớn hơn|hơn|>)\s*"
    r"(\d+(?:[.,]\d+)?)",
    re.IGNORECASE,
)
# Bare stated value ("BMI 17,9") without a comparator word.
_BMI_BARE_RE = re.compile(r"bmi[^0-9]{0,20}(\d+(?:[.,]\d+)?)", re.IGNORECASE)


@dataclass(frozen=True)
class Condition:
    kind: str
    raw: str
    value: float | None = None
    direction: str | None = None


def _degree_value(text: str, label: str) -> tuple[float | None, str, str | None]:
    match = re.search(label + r"[^0-9]{0,12}" + _DEGREE_RE, text, re.IGNORECASE)
    if match:
        raw = match.group(0)
        direction = None
        if any(token in raw for token in ("lớn hơn", "trên", "hơn", "tăng", ">")):
            direction = "trên"
        return float(match.group(1).replace(",", ".")), raw, direction
    return None, label, None


def parse_conditions(query: str) -> list[Condition]:
    lowered = str(query).lower()
    conditions: list[Condition] = []

    bmi = _BMI_RE.search(lowered)
    if "bmi" in lowered and bmi:
        direction, raw_value = bmi.group(1), bmi.group(2)
        value = float(raw_value.replace(",", "."))
        normalized = (
            "dưới" if direction in {"dưới", "nhỏ hơn", "thấp hơn", "<"} else "trên"
        )
        conditions.append(Condition("bmi", bmi.group(0), value, normalized))
    elif "bmi" in lowered:
        bare = _BMI_BARE_RE.search(lowered)
        bare_value = (
            float(bare.group(1).replace(",", ".")) if bare else None
        )
        if bare_value is not None and 10.0 <= bare_value <= 60.0:
            conditions.append(Condition("bmi", bare.group(0), bare_value, None))
        else:
            conditions.append(Condition("bmi", "bmi"))

    if "loạn thị" in lowered:
        value, raw, direction = _degree_value(lowered, "loạn thị")
        conditions.append(Condition("astigmatism", raw or "loạn thị", value, direction))

    if "viễn thị" in lowered:
        value, raw, direction = _degree_value(lowered, "viễn thị")
        conditions.append(Condition("hyperopia", raw or "viễn thị", value, direction))

    if "cận thị" in lowered:
        value, raw, direction = _degree_value(lowered, "cận thị")
        conditions.append(Condition("myopia", raw or "cận thị", value, direction))

    if "thị lực" in lowered:
        conditions.append(Condition("visual_acuity", "thị lực"))

    return conditions


def condition_label(condition: Condition) -> str:
    if condition.kind == "bmi":
        if condition.value is None:
            return "BMI"
        formatted = f"{condition.value:.1f}".replace(".", ",")
        prefix = f"BMI {condition.direction} " if condition.direction else "BMI "
        return f"{prefix}{formatted}"
    if condition.value is None:
        return condition.raw
    formatted = f"{condition.value:g}".replace(".", ",")
    return f"{condition.raw} (≈ {formatted})"

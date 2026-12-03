"""Tests for deterministic Scan2RAG domain boundary helpers."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest


SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "evaluation"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from verify_domain_behavior import (  # noqa: E402
    classify_bmi,
    hyperopia_disqualifying,
    myopia_disqualifying,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (17.9, "under_18_0"),
        (18.0, "in_range"),
        (29.9, "in_range"),
        (30.0, "over_29_9"),
    ],
)
def test_classify_bmi_boundaries(value: float, expected: str) -> None:
    assert classify_bmi(value) == expected


@pytest.mark.parametrize(
    ("diopter", "expected"),
    [
        (1.4, False),
        (1.5, False),
        (1.6, True),
        (-3.0, True),
        (-4.0, True),
    ],
)
def test_myopia_disqualifying_boundary(diopter: float, expected: bool) -> None:
    assert myopia_disqualifying(diopter) is expected


def test_hyperopia_disqualifying_current_rule() -> None:
    assert hyperopia_disqualifying(0.5) is True
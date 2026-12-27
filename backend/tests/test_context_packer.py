"""P72.1 - unit tests for the prompt context packer.

The packer bounds what is sent to the model; it must never lose a chunk,
change the order or alter the verbatim source used for the citations.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.grounding.context_packer import (  # noqa: E402
    context_budget_from_env,
    pack_context,
)

TABLE = "\n".join(
    [
        "| Tiêu chuẩn | Điểm | Ghi chú |",
        "| Cận thị thị lực -3D | 4 | che mắt 1 bên |",
        "| Cận thị thị lực -4D | 4 | không che mắt |",
        "| Viêm mạch máu | 6 | dòng dư |",
        "| Loạn nhịp tim | 8 | dòng dư |",
    ]
)


def _chunk(chunk_id: str = "tt106_chunk_1228_w7", **overrides) -> dict:
    item = {
        "id": chunk_id,
        "content": TABLE,
        "document_id": "thông_tư_106",
        "document_name": "Thông tư 106",
        "breadcrumb": "Thông tư 106 > Bảng phụ lục (trang 19)",
        "page_number": 19,
        "is_table": True,
        "source_tier": "D",
    }
    item.update(overrides)
    return item


def _text_chunk(content: str = "Điều 1. Khoản 3 Điều 3.", **overrides) -> dict:
    item = {
        "id": "tt106_chunk_0019",
        "content": content,
        "document_id": "thông_tư_106",
        "document_name": "Thông tư 106",
        "breadcrumb": "Thông tư 106 > Điều 1",
        "page_number": 3,
        "is_table": False,
        "source_tier": "A",
    }
    item.update(overrides)
    return item


# --------------------------------------------------------------------------- #
# table windows
# --------------------------------------------------------------------------- #


def test_table_window_is_compacted_with_a_marker():
    packed = pack_context([_chunk()], max_table_chars=120, query="Cận thị thị lực")
    content = packed[0]["content"]
    assert len(content) <= 120
    assert "còn" in content and "trang 19" in content


def test_query_matching_rows_are_kept():
    packed = pack_context(
        [_chunk()], max_table_chars=400, query="Cận thị thị lực -3D điểm"
    )
    content = packed[0]["content"]
    assert "Cận thị thị lực -3D" in content
    assert "Tiêu chuẩn" in content


def test_tier_d_table_is_protected_when_asked():
    packed = pack_context(
        [_chunk()], max_table_chars=120, query="mấy điểm", protect_tier_d=True
    )
    assert packed[0]["content"] == TABLE
    assert packed[0]["packed"] is False


def test_tier_d_table_is_compacted_without_the_protection():
    packed = pack_context([_chunk()], max_table_chars=120, query="mấy điểm")
    assert packed[0]["content"] != TABLE
    assert packed[0]["packed"] is True


def test_table_that_fits_the_budget_is_left_untouched():
    """Compacting a table that fits is destructive and must not happen."""
    packed = pack_context([_chunk()], max_table_chars=len(TABLE) + 10, query="thời gian khám")
    assert packed[0]["content"] == TABLE
    assert packed[0]["packed"] is False


def test_table_without_matching_rows_keeps_the_leading_rows():
    """A header-only table makes the model invent a row (P72.C regression)."""
    packed = pack_context(
        [_chunk()], max_table_chars=120, query="thời gian khám sức khỏe hoàn thành"
    )
    content = packed[0]["content"]
    assert "Tiêu chuẩn" in content
    assert content.count("|") > 4  # at least one real data row survived
    assert "còn" in content


def test_graph_path_passes_the_query_to_the_packer(monkeypatch):
    """The tier-D protection needs the query - the graph path must pass it.

    The graph spine is the default chat path, so a packer call without the
    query would drop the score-intent protection of the owner ruling (and the
    query-matching rows of a compacted table).
    """
    from unittest.mock import Mock

    from app.services.qa_service import GroundedQAService

    chunk = {
        "id": "tt105_chunk_0999_w1",
        "content": "Cận thị từ -3D đến dưới -4D | 4 điểm",
        "document_id": "thông_tư_105",
        "document_name": "Thông tư 105",
        "breadcrumb": "Thông tư 105 > Bảng phụ lục (trang 23)",
        "page_number": 23,
        "source_tier": "A",
        "is_table": True,
    }
    searcher = Mock()
    searcher.search.return_value = []
    reranker = Mock()
    reranker.rerank.return_value = [chunk]
    router = Mock()
    router.classify_complexity.return_value = "simple"
    router.generate.return_value = {
        "content": "tra loi",
        "provider": "lm_studio_local",
        "model": "qwen3.5-2b",
    }
    captured: dict = {}
    original = GroundedQAService._sanitize_chunks

    def spy(chunks, query=""):
        captured["query"] = query
        return original(chunks, query)

    monkeypatch.setattr(GroundedQAService, "_sanitize_chunks", staticmethod(spy))
    service = GroundedQAService(searcher, reranker, router)
    service.use_graph = True
    # Not a deterministic-rule question: diopter-band, bounded-fact (step 2),
    # cross-document comparison (step 3), HQ-08-shape (step 9) and HQ-10-shape
    # (step 10) questions answer before the graph reaches the rerank/packing
    # step. An open-ended synthesis request has no deterministic branch.
    query = (
        "Hãy tổng hợp toàn bộ quy định về tiêu chuẩn sức khỏe theo thể lực "
        "trong các văn bản hiện hành."
    )
    service.answer_query(query)

    assert captured.get("query") == query, "the graph path must pass the query"


def test_tier_d_table_is_protected_when_the_protection_is_on():
    """A score question must keep the tier-D table verbatim."""
    packed = pack_context(
        [_chunk(source_tier="D")],
        max_table_chars=120,
        query="Cận thị -4,5D đến dưới -5,5D mấy điểm?",
        protect_tier_d=True,
    )
    assert packed[0]["content"] == TABLE
    assert packed[0]["packed"] is False


# --------------------------------------------------------------------------- #
# invariants
# --------------------------------------------------------------------------- #


def test_order_and_chunk_count_are_preserved():
    chunks = [_text_chunk("A"), _chunk(), _text_chunk("B", id="tt106_chunk_0020")]
    packed = pack_context(chunks, query="thông tư")
    assert [item["id"] for item in packed] == [item["id"] for item in chunks]
    assert len(packed) == 3


def test_original_content_is_kept_verbatim():
    chunks = [_chunk()]
    packed = pack_context(chunks, max_table_chars=100, query="điểm")
    assert packed[0]["original_content"] == TABLE
    assert packed[0]["content"] != TABLE
    assert chunks[0]["content"] == TABLE  # the input is not mutated


def test_short_chunk_is_not_cut():
    packed = pack_context([_text_chunk("Ngắn.")], max_chunk_chars=1200)
    assert packed[0]["content"] == "Ngắn."
    assert packed[0]["packed"] is False


def test_long_text_chunk_is_cut_on_a_word_boundary():
    content = "word " * 500
    packed = pack_context([_text_chunk(content)], max_chunk_chars=100)
    assert len(packed[0]["content"]) <= 120
    assert "…" in packed[0]["content"]
    assert not packed[0]["content"].endswith("wor")


def test_total_budget_is_respected():
    chunks = [_text_chunk("x " * 400, id=f"chunk_{index}") for index in range(10)]
    packed = pack_context(chunks, max_total_chars=500, max_chunk_chars=400)
    total = sum(len(item["content"]) for item in packed)
    assert total <= 500
    assert len(packed) == 10


def test_identity_fields_are_unchanged():
    packed = pack_context([_chunk()], max_table_chars=100, query="điểm")
    assert packed[0]["id"] == "tt106_chunk_1228_w7"
    assert packed[0]["breadcrumb"] == "Thông tư 106 > Bảng phụ lục (trang 19)"
    assert packed[0]["page_number"] == 19
    assert packed[0]["document_id"] == "thông_tư_106"


def test_packing_is_deterministic():
    chunks = [_chunk(), _text_chunk("Nội dung điều khoản.")]
    first = pack_context(chunks, query="điểm Cận thị")
    second = pack_context(chunks, query="điểm Cận thị")
    assert first == second


def test_packed_chars_matches_the_content():
    packed = pack_context([_chunk()], max_table_chars=120, query="điểm")
    assert packed[0]["packed_chars"] == len(packed[0]["content"])


# --------------------------------------------------------------------------- #
# configuration
# --------------------------------------------------------------------------- #


def test_budget_from_env_uses_the_defaults(monkeypatch):
    monkeypatch.delenv("CONTEXT_MAX_TOTAL_CHARS", raising=False)
    monkeypatch.delenv("CONTEXT_MAX_CHUNK_CHARS", raising=False)
    monkeypatch.delenv("CONTEXT_MAX_TABLE_CHARS", raising=False)
    budget = context_budget_from_env()
    assert budget["max_total_chars"] == 6000
    assert budget["max_chunk_chars"] == 1200
    assert budget["max_table_chars"] == 800


def test_budget_from_env_reads_the_overrides(monkeypatch):
    monkeypatch.setenv("CONTEXT_MAX_TOTAL_CHARS", "1234")
    monkeypatch.setenv("CONTEXT_MAX_CHUNK_CHARS", "not-a-number")
    budget = context_budget_from_env()
    assert budget["max_total_chars"] == 1234
    assert budget["max_chunk_chars"] == 1200


@pytest.mark.parametrize("limit", [0, -5])
def test_non_positive_limits_are_ignored(limit):
    packed = pack_context([_text_chunk("Ngắn.")], max_chunk_chars=limit)
    assert packed[0]["content"] == "Ngắn."

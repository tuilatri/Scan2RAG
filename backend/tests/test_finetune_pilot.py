"""P23 pilot tests: SFT seal/format and eval metric (pure stdlib paths)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PREPARE = REPO_ROOT / "scripts/finetune/prepare_sft.py"
EVAL = REPO_ROOT / "scripts/finetune/eval_pilot.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _pair(pid: str, split: str) -> dict:
    return {
        "id": pid,
        "question": f"Câu hỏi {pid} được mấy điểm?",
        "answer": "3",
        "evidence_span": "| bệnh mẫu | 3 |",
        "document_id": "thông_tư_105",
        "page": 10,
        "fact_family": "administrative",
        "source_sha256": "x" * 16,
        "reviewer": "Hà Minh Trí",
        "review_date": "2026-12-11",
        "evidence_checked": True,
        "split": split,
    }


def test_sft_keeps_only_train_split() -> None:
    prepare = _load(PREPARE, "prepare_sft")
    pairs = [_pair("T1", "train"), _pair("V1", "val"), _pair("H1", "held_out"), _pair("T2", "train")]
    rows = prepare.build_sft(pairs, seed=42)
    assert {row["id"] for row in rows} == {"T1", "T2"}


def test_sft_format_and_verbatim_answer() -> None:
    prepare = _load(PREPARE, "prepare_sft")
    rows = prepare.build_sft([_pair("T1", "train")], seed=42)
    messages = rows[0]["messages"]
    assert [m["role"] for m in messages] == ["system", "user", "assistant"]
    assert messages[1]["content"] == "Câu hỏi T1 được mấy điểm?"
    assert messages[2]["content"] == "3"


def test_sft_shuffle_is_deterministic() -> None:
    prepare = _load(PREPARE, "prepare_sft")
    pairs = [_pair(f"T{i}", "train") for i in range(8)]
    first = [r["id"] for r in prepare.build_sft(pairs, seed=42)]
    second = [r["id"] for r in prepare.build_sft(pairs, seed=42)]
    other = [r["id"] for r in prepare.build_sft(pairs, seed=7)]
    assert first == second and first != other


def test_exact_match_normalizes() -> None:
    evaluator = _load(EVAL, "eval_pilot")
    assert evaluator.exact_match("10 ngày.", "10 ngày") is True
    assert evaluator.exact_match("Ngày 30 Tháng 9 Năm 2025", "ngày 30 tháng 9 năm 2025") is True
    assert evaluator.exact_match("ngày 30/9/2025", "ngày 30 tháng 9 năm 2025") is False
    assert evaluator.exact_match("3", "4") is False


MERGE = REPO_ROOT / "scripts/finetune/merge_and_convert.py"


def test_convert_commands_are_deterministic() -> None:
    merger = _load(MERGE, "merge_and_convert")
    convert_cmd = merger.build_convert_command("convert.py", "model_dir", "out.gguf", "bf16")
    assert convert_cmd[:2] == [sys.executable, "convert.py"]
    assert "model_dir" in convert_cmd and "--outfile" in convert_cmd and "out.gguf" in convert_cmd
    quantize_cmd = merger.build_quantize_command("llama-quantize.exe", "in.gguf", "out-q4.gguf", "Q4_K_M")
    assert quantize_cmd == ["llama-quantize.exe", "in.gguf", "out-q4.gguf", "Q4_K_M"]

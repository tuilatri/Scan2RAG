"""Chat CLI for the local Scan2RAG service - ask questions and inspect grounding.

Builds the production QA service in-process (same construction as the HTTP
API) and answers questions against the local model, printing the answer, its
citations and routing metadata. With ``--trace`` it also shows the exact
prompt and the context chunks the model saw, which makes it the fast
inner loop for RAG/OCR experiments instead of full acceptance runs.

Usage:
    python scripts/chat_cli.py "Cau hoi ve thong tu 105?"
    python scripts/chat_cli.py --repl [--show-context] [--json out.json]
    python scripts/chat_cli.py --trace --json probe.json "Cau hoi?"

Environment is resolved BEFORE importing the app modules because the router
reads it at construction time. By default the CLI measures the pinned local
backend (http://localhost:1235/v1, model qwen3.5-2b) with cloud keys blanked
in this process only - the repo .env file is never modified.

Note: the first real question in a fresh process pays the lazy loading of
the embedder/reranker (~45s measured), so a discarded warmup query runs by
default (--no-warmup to skip). Answers can still depend on request history
(server KV-cache state, KNOWN_TRAPS #108); the acceptance gate remains the
referee - this CLI is the fast inspection loop, not a replacement gate.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CLOUD_KEYS = ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY")
DEFAULT_BASE_URL = "http://localhost:1235/v1"
DEFAULT_MODEL = "qwen3.5-2b"

TRACE: dict[str, Any] = {"chunks": [], "prompt": "", "prompts": 0}


def resolve_env(args: argparse.Namespace) -> dict[str, str]:
    """Apply CLI choices to the process env and return what was applied.

    Must run before any ``app`` import: the router reads its configuration
    from the environment at construction time and ``load_dotenv`` does not
    override variables that are already set.
    """
    applied: dict[str, str] = {}

    def setenv(key: str, value: str) -> None:
        os.environ[key] = value
        applied[key] = value

    setenv(
        "LM_STUDIO_BASE_URL",
        args.local_base_url or os.getenv("LM_STUDIO_BASE_URL") or DEFAULT_BASE_URL,
    )
    setenv("LOCAL_LLM_MODEL", args.local_model or os.getenv("LOCAL_LLM_MODEL") or DEFAULT_MODEL)
    if args.local_timeout is not None:
        setenv("LLM_LOCAL_TIMEOUT", str(args.local_timeout))
    os.environ.setdefault("EMBEDDER_DEVICE", "cpu")
    if not args.allow_cloud:
        for key in CLOUD_KEYS:
            setenv(key, "")
        os.environ.setdefault("PREFER_LOCAL", "true")
    return applied


def check_local_server(base_url: str, timeout: float = 5.0) -> bool:
    """True when the OpenAI-compatible local server answers /v1/models."""
    url = base_url.rstrip("/") + "/models"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status == 200
    except Exception:  # noqa: BLE001 - any failure means "not reachable"
        return False


def install_prompt_tracer() -> None:
    """Capture (chunks, prompt) of the most recent LLM call for --trace.

    Wraps the prompt builder without touching production code paths; the
    wrapper is transparent (same return value).
    """
    sys.path.insert(0, str(ROOT / "backend"))
    from app.services import qa_service as qa_mod

    original = qa_mod.GroundedPromptBuilder.build_qa_prompt

    def spy(query: str, chunks: list, *rest: Any, **kwargs: Any) -> str:
        prompt = original(query, chunks, *rest, **kwargs)
        TRACE["chunks"] = [dict(c) for c in chunks]
        TRACE["prompt"] = prompt
        TRACE["prompts"] += 1
        return prompt

    qa_mod.GroundedPromptBuilder.build_qa_prompt = staticmethod(spy)


def build_service() -> Any:
    """Build the production QA service (lazy app imports, env already set)."""
    sys.path.insert(0, str(ROOT / "backend"))
    install_prompt_tracer()
    from app.api.qa_endpoints import get_qa_service

    return get_qa_service()


def slim_chunk(chunk: dict[str, Any]) -> dict[str, Any]:
    content = str(chunk.get("original_content") or chunk.get("content") or "")
    return {
        "id": chunk.get("id"),
        "document_id": chunk.get("document_id"),
        "page_number": chunk.get("page_number"),
        "breadcrumb": chunk.get("breadcrumb"),
        "source_tier": chunk.get("source_tier"),
        "packed": chunk.get("packed"),
        "chars": len(content),
    }


def format_citations(citations: list[dict[str, Any]]) -> list[str]:
    lines: list[str] = []
    for cit in citations or []:
        doc = cit.get("document_name") or cit.get("document_id") or "?"
        page = cit.get("page_number")
        crumb = cit.get("breadcrumb") or ""
        suffix = f" (Trang {page})" if page is not None else ""
        lines.append(f"- {doc}{suffix} | {crumb}" if crumb else f"- {doc}{suffix}")
    return lines


def ask(service: Any, question: str) -> dict[str, Any]:
    """Ask one question and return a machine-readable record."""
    TRACE["chunks"] = []
    TRACE["prompt"] = ""
    before = TRACE["prompts"]
    started = time.perf_counter()
    result = service.answer_query(question)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    record: dict[str, Any] = {
        "question": question,
        "answer": result.get("answer"),
        "provider": result.get("provider"),
        "model": result.get("model"),
        "latency_ms": result.get("latency_total_ms") or elapsed_ms,
        "elapsed_ms": elapsed_ms,
        "latency_retrieval_ms": result.get("latency_retrieval_ms"),
        "latency_rerank_ms": result.get("latency_rerank_ms"),
        "citations": result.get("citations") or [],
        "fallback_reason": result.get("fallback_reason"),
        "claim_verification": result.get("claim_verification"),
        "fidelity_gate": result.get("fidelity_gate"),
        "llm_called": TRACE["prompts"] > before,
        "prompt_chars": len(TRACE["prompt"]),
        "chunks": [slim_chunk(c) for c in TRACE["chunks"]],
        "prompt": TRACE["prompt"] or None,
    }
    return record


def print_record(record: dict[str, Any], *, show_context: bool, trace: bool) -> None:
    print(f"Q: {record['question']}")
    print(record.get("answer") or "(empty answer)")
    citations = format_citations(record.get("citations") or [])
    if citations:
        print("-- citations:")
        for line in citations:
            print(f"  {line}")
    meta = (
        f"provider={record.get('provider')} model={record.get('model')} "
        f"latency={record.get('latency_ms')}ms llm_called={record.get('llm_called')}"
    )
    if record.get("fallback_reason"):
        meta += f" fallback_reason={record['fallback_reason']}"
    print(f"-- {meta}")
    if show_context or trace:
        print("-- context chunks:")
        for chunk in record.get("chunks") or []:
            print(
                f"  - {chunk.get('id')} | {chunk.get('document_id')} "
                f"p.{chunk.get('page_number')} | tier={chunk.get('source_tier')} "
                f"packed={chunk.get('packed')} chars={chunk.get('chars')}"
            )
    if trace and record.get("prompt"):
        print("-- prompt (first 1200 chars):")
        print(record["prompt"][:1200])
    print()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="*", help="question text (omit with --repl)")
    parser.add_argument("--repl", action="store_true", help="read questions from stdin, one per line")
    parser.add_argument("--questions-file", type=Path, default=None, help="UTF-8 file with one question per line (robust when piping on Windows)")
    parser.add_argument("--json", type=Path, default=None, help="write structured records to this file")
    parser.add_argument("--show-context", action="store_true", help="list the context chunks sent to the model")
    parser.add_argument("--trace", action="store_true", help="show context chunks and the prompt head")
    parser.add_argument("--local-base-url", default=None, help=f"default {DEFAULT_BASE_URL}")
    parser.add_argument("--local-model", default=None, help=f"default {DEFAULT_MODEL}")
    parser.add_argument("--local-timeout", type=float, default=None, help="per-call local timeout seconds (LLM_LOCAL_TIMEOUT)")
    parser.add_argument("--allow-cloud", action="store_true", help="keep cloud keys from the environment (default: local-only measurement)")
    parser.add_argument("--skip-server-check", action="store_true", help="do not probe /v1/models before building the service")
    parser.add_argument("--no-warmup", action="store_true", help="skip the discarded warmup query that loads embedder/reranker lazily")
    return parser.parse_args(argv)


def load_questions(path: Path) -> list[str]:
    """Load questions from a UTF-8 file (one per line, '#' comments skipped)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    one_shot = " ".join(args.question).strip()
    file_questions: list[str] = []
    if args.questions_file:
        file_questions = load_questions(args.questions_file)
    if not args.repl and not one_shot and not file_questions:
        print("error: give a question, --questions-file, or use --repl", file=sys.stderr)
        return 2

    applied = resolve_env(args)
    base_url = applied["LM_STUDIO_BASE_URL"]
    if not args.skip_server_check and not check_local_server(base_url):
        print(
            f"warning: local server not reachable at {base_url} - answers may "
            "come from rule paths or the offline fallback (check provider in output).",
            file=sys.stderr,
        )

    print("building service (first run loads embedder/reranker/corpus graphs)...", file=sys.stderr)
    started = time.perf_counter()
    service = build_service()
    print(f"service ready in {time.perf_counter() - started:.1f}s", file=sys.stderr)

    if not args.no_warmup:
        warm_started = time.perf_counter()
        ask(service, "khám sức khỏe nghĩa vụ quân sự")
        print(f"warmup done in {time.perf_counter() - warm_started:.1f}s (discarded)", file=sys.stderr)

    show_context = args.show_context or args.trace
    records: list[dict[str, Any]] = []

    def run_one(question: str) -> None:
        record = ask(service, question)
        print_record(record, show_context=show_context, trace=args.trace)
        records.append(record)

    if file_questions:
        for question in file_questions:
            run_one(question)
    elif args.repl:
        try:
            sys.stdin.reconfigure(encoding="utf-8")  # Windows consoles/pipes often default to cp932
        except Exception:  # noqa: BLE001 - reconfigure is best-effort
            pass
        print("REPL: one question per line; :ctx toggles context, :trace toggles prompt, :quit exits.", file=sys.stderr)
        while True:
            sys.stderr.write(">> ")
            sys.stderr.flush()
            line = sys.stdin.readline()
            if not line:
                break
            question = line.strip()
            if not question:
                continue
            if question in (":quit", ":q", "exit"):
                break
            if question == ":ctx":
                show_context = not show_context
                print(f"context display: {'on' if show_context else 'off'}", file=sys.stderr)
                continue
            if question == ":trace":
                args.trace = not args.trace
                show_context = show_context or args.trace
                print(f"trace display: {'on' if args.trace else 'off'}", file=sys.stderr)
                continue
            run_one(question)
    else:
        run_one(one_shot)

    if args.json:
        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "base_url": base_url,
            "model": applied["LOCAL_LLM_MODEL"],
            "allow_cloud": args.allow_cloud,
            "records": records,
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {len(records)} record(s) -> {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

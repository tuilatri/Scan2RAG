"""P71.X4 - acceptance gate for the frozen 78-question set.

The gate runs the acceptance harness N times against the owner-signed baseline
and applies the owner-signed drift budget
(``docs/quality/p71_acceptance_budget.json``).

It is the in-repo successor of the orchestrator that lived in ``%TEMP%`` during
P48/P71 and keeps the same procedure:

1. swap ``.env`` to the local-only model (LM Studio ``qwen3.5-2b``, cloud keys
   emptied) and keep a byte-exact backup;
2. run ``scripts/acceptance_run.py --mode local`` N times;
3. restore ``.env`` byte-exact;
4. diff every run against the baseline and apply the budget.

On top of that it adds the guards the P71 batch proved necessary:

* ``PYTHONUTF8=1`` for every child process (the Windows cp932 console crash,
  KNOWN_TRAPS #56);
* the ``.env`` sha is identical before and after the gate;
* the runtime corpus sha (3 layers) is identical before and after the gate;
* the Qdrant point count matches the expected index size before every run - a
  half-finished ingest looks like a green diff (KNOWN_TRAPS #98);
* the baseline sha matches ``acceptance_baselines/index.json``.

Usage:
    python scripts/p71_acceptance_gate.py --runs 3
        --budget docs/quality/p71_acceptance_budget.json
        [--baseline-dir docs/quality/acceptance_baselines]
        [--expect-points 7176] [--out data/exports/analysis/p71_acceptance_gate.json]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import acceptance_diff  # noqa: E402

PYTHON = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
if not PYTHON.exists():
    PYTHON = ROOT / "backend" / ".venv" / "bin" / "python"

ENV_FILE = ROOT / ".env"
ACCEPTANCE_RUN = ROOT / "scripts" / "acceptance_run.py"
DEFAULT_BASELINE_DIR = ROOT / "docs" / "quality" / "acceptance_baselines"
DEFAULT_BUDGET = ROOT / "docs" / "quality" / "p71_acceptance_budget.json"
DEFAULT_OUT = ROOT / "data" / "exports" / "analysis" / "p71_acceptance_gate.json"
EXPECTED_POINTS = 7176

CORPUS_LAYERS = (
    ROOT / "data" / "processed",
    ROOT / "data_experiments" / "qwen3.5-2b" / "data" / "processed",
)
CORPUS_FILES = (
    ROOT / "data_experiments" / "qwen3.5-2b" / "data" / "finetune" / "corpus_clean.jsonl",
)

LOCAL_ONLY_ENV = {
    "LM_STUDIO_BASE_URL": "LM_STUDIO_BASE_URL=http://localhost:1235/v1",
    "LOCAL_LLM_MODEL": "LOCAL_LLM_MODEL=qwen3.5-2b",
    "GROQ_API_KEY": "GROQ_API_KEY=",
    "OPENROUTER_API_KEY": "OPENROUTER_API_KEY=",
    "GEMINI_API_KEY": "GEMINI_API_KEY=",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def corpus_sha() -> dict[str, Any]:
    """Combined sha of the three corpus layers."""
    files: list[Path] = []
    for layer in CORPUS_LAYERS:
        if layer.is_dir():
            files.extend(sorted(layer.glob("*.json")))
    files.extend(path for path in CORPUS_FILES if path.is_file())
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return {"sha256": digest.hexdigest().upper(), "files": len(files)}


def qdrant_points() -> int:
    """Total points of the local Qdrant store (chunks + critical-rule anchors).

    ``CollectionDescription.points_count`` only exists in newer
    ``qdrant-client`` releases, so every collection is counted explicitly
    (``qdrant-client`` 1.20 has no ``points_count``).
    """
    code = (
        "from qdrant_client import QdrantClient;"
        "c=QdrantClient(path=r'data/qdrant_db');"
        "print(sum(c.count(col.name, exact=True).count"
        " for col in c.get_collections().collections))"
    )
    completed = subprocess.run(
        [str(PYTHON), "-c", code],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
    )
    output = (completed.stdout or "").strip().splitlines()
    for line in reversed(output):
        line = line.strip()
        if line.isdigit():
            return int(line)
    raise RuntimeError(
        f"cannot read the Qdrant point count (rc={completed.returncode}): "
        f"{(completed.stderr or '')[-400:]}"
    )


def swap_env(backup: Path) -> None:
    """Swap .env to the local-only model, keeping a byte-exact backup."""
    if not ENV_FILE.is_file():
        raise RuntimeError(f".env not found: {ENV_FILE}")
    shutil.copy2(ENV_FILE, backup)
    lines: list[str] = []
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            lines.append(line)
            continue
        key = stripped.split("=", 1)[0].strip()
        lines.append(LOCAL_ONLY_ENV.get(key, line))
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def restore_env(backup: Path) -> str:
    shutil.copy2(backup, ENV_FILE)
    return sha256_file(ENV_FILE)


def run_acceptance(out_file: Path, mode: str) -> dict[str, Any]:
    # Never let a stale report from a previous gate session masquerade as
    # this run's output when the harness dies before writing (uvicorn
    # startup timeout left the old acceptance_N.json in place).
    out_file.unlink(missing_ok=True)
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    completed = subprocess.run(
        [
            str(PYTHON),
            str(ACCEPTANCE_RUN),
            "--mode",
            mode,
            "--out",
            str(out_file),
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    return {
        "returncode": completed.returncode,
        "out": str(out_file),
        "stdout_tail": (completed.stdout or "")[-1500:],
        "stderr_tail": (completed.stderr or "")[-800:],
    }


def local_base_url() -> str:
    """The local OpenAI-compatible base URL the swapped .env points at."""
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("LM_STUDIO_BASE_URL="):
                return stripped.split("=", 1)[1].strip().strip('"').strip("'")
    return os.getenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")


def local_model_guard(providers_seen: set[str], probe_build: str | None) -> dict[str, Any] | None:
    """Violation dict for a missing lm_studio_local provider, or ``None``.

    The absence of lm_studio_local alone no longer proves unreachability: step 3
    (2026-12-26) moved every bounded-fact and comparison shape off the LLM
    route, so the frozen 78 can legitimately report zero LLM-path questions with
    the server healthy (measured: all 78 answered in ~44 ms avg with the pinned
    server up). A live /props probe (any build_info) is positive evidence of
    availability; only a failed probe keeps the violation.
    """
    if probe_build:
        return None
    return {
        "kind": "local_model_unavailable",
        "detail": (
            "no run reported provider lm_studio_local and a direct /props probe "
            "of the local server failed - the local model was unreachable, so "
            "this gate measured the offline fallback path"
        ),
        "providers_seen": sorted(providers_seen),
    }


def server_build_info(timeout: float = 10.0, url: str | None = None) -> str | None:
    """``build_info`` reported by the local llama-server, or ``None``.

    ``/props`` is the only endpoint that identifies the serving build
    (``b13146-ade310008``), which is exactly what the baseline pins.

    ``url`` overrides the base URL: the post-run guard fires AFTER ``.env`` is
    restored to production (port 1234, not running), so it must probe the URL
    captured while the swapped .env was in place - measuring the restored env
    instead would report a healthy server as unreachable (hit 2026-12-26).
    """
    import urllib.error
    import urllib.request

    url = (url or local_base_url()).rstrip("/")
    if url.endswith("/v1"):
        url = url[: -len("/v1")]
    try:
        with urllib.request.urlopen(f"{url}/props", timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    build = payload.get("build_info") if isinstance(payload, dict) else None
    return str(build) if build else None


def baseline_entry(baseline_dir: Path) -> tuple[Path, dict[str, Any]]:
    index_path = baseline_dir / "index.json"
    if not index_path.is_file():
        raise RuntimeError(f"baseline index not found: {index_path}")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    files = index.get("files") or {}
    if not files:
        raise RuntimeError(f"baseline index has no files: {index_path}")
    active = index.get("active_baseline")
    if active is not None and not isinstance(active, str):
        raise RuntimeError("active_baseline in the baseline index must be a string")
    name = active or sorted(files)[0]
    if name not in files:
        raise RuntimeError(f"active baseline {name!r} is not in the baseline index")
    baseline_path = baseline_dir / name
    if not baseline_path.is_file():
        raise RuntimeError(f"baseline file not found: {baseline_path}")
    expected_sha = str(files[name].get("sha256") or "").upper()
    actual_sha = sha256_file(baseline_path)
    if expected_sha and expected_sha != actual_sha:
        raise RuntimeError(
            f"baseline sha mismatch for {name}: {actual_sha} != {expected_sha}"
        )
    return baseline_path, {"index": index, "name": name, "sha256": actual_sha, "entry": files[name]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3, help="number of acceptance runs")
    parser.add_argument("--mode", default="local", help="acceptance mode (default: local)")
    parser.add_argument("--budget", type=Path, default=DEFAULT_BUDGET)
    parser.add_argument("--baseline-dir", type=Path, default=DEFAULT_BASELINE_DIR)
    parser.add_argument("--expect-points", type=int, default=EXPECTED_POINTS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "runs_requested": args.runs,
        "mode": args.mode,
        "guards": [],
        "runs": [],
        "diffs": [],
        "verdict": "FAIL",
        "violations": [],
    }

    try:
        budget = acceptance_diff.load_budget(args.budget)
    except acceptance_diff.BudgetError as exc:
        report["violations"].append({"kind": "invalid_budget", "detail": str(exc)})
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=True, indent=1))
        return 2
    report["budget"] = {
        "owner_ruling_ref": budget["owner_ruling_ref"],
        "signed_by": budget["signed_by"],
        "signed_at": budget["signed_at"],
        "accepted_option": budget["accepted_option"],
        "max_changed_questions": budget["max_changed_questions"],
        "max_citation_delta_per_question": budget["max_citation_delta_per_question"],
        "forbidden_question_ids": budget["forbidden_question_ids"],
        "source": budget["source"],
    }

    try:
        baseline_path, baseline_meta = baseline_entry(args.baseline_dir)
    except RuntimeError as exc:
        report["violations"].append({"kind": "invalid_baseline", "detail": str(exc)})
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=True, indent=1))
        return 2
    report["baseline"] = {
        "path": str(baseline_path),
        "name": baseline_meta["name"],
        "sha256": baseline_meta["sha256"],
    }

    env_sha_before = sha256_file(ENV_FILE)
    corpus_before = corpus_sha()
    report["env_sha_before"] = env_sha_before
    report["corpus_before"] = corpus_before

    work_dir = Path(tempfile.gettempdir()) / "scan2rag_acceptance_gate"
    work_dir.mkdir(parents=True, exist_ok=True)
    env_backup = work_dir / f"env_backup_{os.getpid()}.env"

    try:
        swap_env(env_backup)
        report["env_sha_swapped"] = sha256_file(ENV_FILE)

        # Backend identity guard: a dead server is caught by local_model_unavailable
        # after the runs, but a server that answers from the WRONG build looks like a
        # mass regression (measured 2026-12-22: restarting through the LM Studio CLI
        # instead of the pinned b13146 binary made AC-65 fail answer_hit and added 9
        # bounded questions with an unchanged context). Fail before spending a run.
        expected_build = str(((baseline_meta.get("entry") or {}).get("backend_pin") or {}).get("build_info") or "")
        actual_build = server_build_info()
        report["backend"] = {
            "expected_build_info": expected_build or None,
            "actual_build_info": actual_build,
            "url": local_base_url(),
        }
        if expected_build and actual_build != expected_build:
            report["violations"].append(
                {
                    "kind": "backend_mismatch",
                    "detail": (
                        f"the local server reports build_info={actual_build!r} but the "
                        f"baseline is pinned to {expected_build!r} - measuring this run "
                        "would compare two different inference backends"
                    ),
                }
            )
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(report, ensure_ascii=True, indent=1))
            return 2

        for index in range(1, max(1, args.runs) + 1):
            try:
                points = qdrant_points()
            except RuntimeError as exc:
                report["violations"].append(
                    {"kind": "index_gate", "detail": str(exc), "run": index}
                )
                break
            if points != args.expect_points:
                report["violations"].append(
                    {
                        "kind": "index_gate",
                        "run": index,
                        "qdrant_points": points,
                        "expected": args.expect_points,
                    }
                )
                break
            out_file = work_dir / f"acceptance_{index}.json"
            result = run_acceptance(out_file, args.mode)
            result["index"] = index
            result["qdrant_points"] = points
            report["runs"].append(result)
            if result["returncode"] != 0:
                report["violations"].append(
                    {"kind": "acceptance_failed", "run": index, "returncode": result["returncode"]}
                )
                break
    finally:
        if env_backup.is_file():
            report["env_sha_after"] = restore_env(env_backup)
            env_backup.unlink(missing_ok=True)
        else:  # pragma: no cover - only when the swap failed before the backup
            report["env_sha_after"] = sha256_file(ENV_FILE)

    report["env_restored"] = report.get("env_sha_after") == env_sha_before
    report["corpus_after"] = corpus_sha()
    report["corpus_unchanged"] = report["corpus_after"]["sha256"] == corpus_before["sha256"]
    if not report["env_restored"]:
        report["violations"].append({"kind": "env_not_restored"})
    if not report["corpus_unchanged"]:
        report["violations"].append({"kind": "corpus_changed_during_gate"})

    verdicts: list[str] = []
    for result in report["runs"]:
        out_file = Path(result["out"])
        if not out_file.is_file():
            report["violations"].append(
                {"kind": "missing_run_output", "run": result["index"], "out": str(out_file)}
            )
            continue
        diff_report = acceptance_diff.build_report(
            baseline_path, out_file, args.mode, budget
        )
        report["diffs"].append(
            {
                "run": result["index"],
                "verdict": diff_report["verdict"],
                "all_diffs_empty": diff_report["all_diffs_empty"],
                "classification": diff_report["classification"],
                "budget_usage": diff_report.get("budget_usage"),
                "violations": diff_report["violations"],
                "changed_questions": diff_report.get("changed_questions", {}),
            }
        )
        verdicts.append(str(diff_report["verdict"]))
        report["violations"].extend(
            {"kind": "budget", "run": result["index"], **item}
            for item in diff_report["violations"]
        )
        summary = (
            json.loads(out_file.read_text(encoding="utf-8")).get("summary", {}).get(args.mode, {})
        )
        result["summary"] = summary

    # Measurement-integrity guard: when the local model is unreachable every
    # LLM-path question silently degrades to the offline refusal template, so a
    # run can look "complete" while measuring the fallback path instead of the
    # product (measured 2026-12-20: llama-server had died mid-session, 14
    # questions flipped to refusal and the providers list lost lm_studio_local).
    # Fail loudly instead of reporting a meaningless verdict. The absence of
    # lm_studio_local alone no longer proves unreachability (see
    # ``local_model_guard``): probe the server directly before failing.
    providers_seen: set[str] = set()
    for result in report["runs"]:
        providers_seen.update((result.get("summary") or {}).get("providers") or [])
    report["providers_seen"] = sorted(providers_seen)
    if report["runs"] and "lm_studio_local" not in providers_seen:
        # Probe the URL captured while the swapped .env was in place: the
        # production .env (restored by now) points at a port that is not
        # running, which would fake an unreachable server.
        probe_build = server_build_info(
            url=str((report.get("backend") or {}).get("url") or "") or None
        )
        report["local_model_probe"] = probe_build
        violation = local_model_guard(providers_seen, probe_build)
        if violation is None:
            report["local_model_note"] = (
                "no run reported provider lm_studio_local, but the local server "
                f"answered /props with build_info={probe_build!r}: this dataset "
                "routes zero questions to the LLM (deterministic + scope_guard "
                "coverage), so the guard's absence premise does not apply"
            )
        else:
            report["violations"].append(violation)

    report["all_runs_agree"] = len(set(verdicts)) <= 1
    if len(verdicts) > 1 and not report["all_runs_agree"]:
        report["violations"].append(
            {"kind": "non_deterministic_runs", "verdicts": verdicts}
        )
    if len(verdicts) < max(1, args.runs):
        report["violations"].append(
            {"kind": "incomplete_runs", "expected": args.runs, "measured": len(verdicts)}
        )

    report["verdict"] = "PASS" if not report["violations"] else "FAIL"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "verdict": report["verdict"],
        "runs": len(report["runs"]),
        "verdicts": verdicts,
        "all_runs_agree": report["all_runs_agree"],
        "env_restored": report["env_restored"],
        "corpus_unchanged": report["corpus_unchanged"],
        "violations": report["violations"],
        "classification": [item["classification"] for item in report["diffs"]],
        "out": str(args.out),
    }
    print(json.dumps(summary, ensure_ascii=True, indent=1))
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

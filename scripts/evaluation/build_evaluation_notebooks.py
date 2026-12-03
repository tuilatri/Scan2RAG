"""Generate the Scan2RAG evaluation notebook suite."""

from __future__ import annotations

from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = ROOT / "evaluation"
KERNEL_NAME = "scan2rag-eval"


SETUP_CODE = '''import os
from datetime import datetime, timezone
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import pandas as pd


def _find_repo_root() -> Path | None:
    for env_key in ("SCAN2RAG_ROOT", "EVAL_REPO_ROOT"):
        candidate = os.getenv(env_key)
        if candidate:
            root = Path(candidate)
            if (root / "scripts" / "evaluation" / "build_evaluation_tables.py").exists():
                return root
    start = Path.cwd()
    for candidate in [start, *start.parents]:
        if (candidate / "scripts" / "evaluation" / "build_evaluation_tables.py").exists():
            return candidate
    return None


REPO_ROOT = _find_repo_root()
if REPO_ROOT is None:
    raise FileNotFoundError("Could not locate repository root for evaluation loaders.")
sys.path.insert(0, str(REPO_ROOT))

from scripts.evaluation.build_evaluation_tables import (
    acceptance_rows,
    artifact_inventory,
    benchmark_scalar_rows,
    citation_failure_rows,
    experiment_acceptance_rows,
    experiment_scalar_rows,
    hybrid_index_rows,
    missing_artifacts,
    variance_rows,
)

pd.set_option("display.max_colwidth", 180)
pd.set_option("display.max_rows", 200)
plt.rcParams["figure.figsize"] = (10, 5)

GENERATED_AT = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
print("Evaluation notebook started at", GENERATED_AT)
print("Repository root:", REPO_ROOT)
'''.strip()


def _notebook(cells: list[tuple[str, str]], title: str) -> nbformat.NotebookNode:
    nb = nbformat.v4.new_notebook()
    ordered: list[nbformat.NotebookNode] = []
    for kind, source in cells:
        ordered.append(
            nbformat.v4.new_markdown_cell(source)
            if kind == "md"
            else nbformat.v4.new_code_cell(source)
        )
    nb.cells = ordered
    nb.metadata["title"] = title
    nb.metadata["kernelspec"] = {
        "display_name": "Scan2RAG Eval",
        "language": "python",
        "name": KERNEL_NAME,
    }
    nb.metadata["language_info"] = {"name": "python"}
    return nb


INDEX_NOTEBOOK = [
    (
        "md",
        """# 00 — Evaluation index

Bản đồ toàn bộ giai đoạn đánh giá của Scan2RAG. Mỗi notebook dưới đây chỉ đọc artifact thật và ghi rõ artifact nào còn thiếu.""",
    ),
    ("code", SETUP_CODE),
    (
        "md",
        """## Artifact inventory

Cột `exists=False` nghĩa là artifact chưa có trên máy local. Notebook sẽ không thay thế bằng số liệu giả.""",
    ),
    (
        "code",
        """inventory = artifact_inventory()
missing = missing_artifacts()
inventory""",
    ),
    (
        "code",
        """print("Artifact count:", len(inventory))
print("Missing artifact count:", len(missing))
if not missing.empty:
    display(missing[["purpose", "path"]])""",
    ),
    (
        "md",
        "## Evaluation stage map",
    ),
    (
        "code",
        """stage_map = pd.DataFrame(
    [
        {"notebook": "01_ocr_ingestion_quality", "stage": "OCR / Ingestion"},
        {"notebook": "02_structure_chunking_audit", "stage": "Structure-aware chunking"},
        {"notebook": "03_hybrid_retrieval_audit", "stage": "Hybrid retrieval"},
        {"notebook": "04_acceptance_timeline_overview", "stage": "Acceptance timeline"},
        {"notebook": "05_release_v062_serving_acceptance", "stage": "Release serving"},
        {"notebook": "06_qwen35_experiment_comparison", "stage": "Local model experiment"},
        {"notebook": "07_citation_failure_analysis", "stage": "Failure analysis"},
        {"notebook": "08_future_upgrade_priorities", "stage": "Future upgrade target"},
    ]
)
stage_map""",
    ),
]


OCR_NOTEBOOK = [
    (
        "md",
        """# 01 — OCR & ingestion quality

Nguồn dữ liệu: các benchmark JSON dưới `data/benchmarks/`. Nếu file không tồn tại, notebook sẽ hiện `MISSING ARTIFACT`.""",
    ),
    ("code", SETUP_CODE),
    (
        "code",
        """missing = missing_artifacts()
ocr_missing = missing[missing["purpose"].str.contains("OCR|Diacritics", case=False, regex=True)]
display(ocr_missing)""",
    ),
    (
        "code",
        """benchmarks = benchmark_scalar_rows()
benchmarks""",
    ),
    (
        "md",
        "## Scalar metrics by benchmark source",
    ),
    (
        "code",
        """scalar_metrics = benchmarks.copy()
scalar_metrics["numeric_value"] = pd.to_numeric(scalar_metrics["value"], errors="coerce")
numeric_metrics = scalar_metrics.dropna(subset=["numeric_value"])
numeric_metrics[["source", "key", "numeric_value"]].sort_values(
    ["source", "key"]
)""",
    ),
    (
        "code",
        """if not numeric_metrics.empty:
    keys_of_interest = numeric_metrics[
        numeric_metrics["key"].str.contains(
            "page|table|word|cer|wer|accuracy|error|score|time|latency",
            case=False,
            regex=True,
        )
    ]
    if not keys_of_interest.empty:
        keys_of_interest.groupby(["source"], as_index=False).size().plot(
            kind="barh",
            x="source",
            y="size",
            legend=False,
            title="Benchmark metric key count by source",
        )
        plt.tight_layout()
        plt.show()
    else:
        print("No scalar numeric OCR metrics matched the plotted filters.")
else:
    print("No scalar numeric OCR metrics available.")""",
    ),
]


CHUNKING_NOTEBOOK = [
    (
        "md",
        """# 02 — Structure-aware chunking audit

Nguồn: `benchmark_summary`, `acceptance` point-check payloads và report keys liên quan chunk/node/page.""",
    ),
    ("code", SETUP_CODE),
    (
        "code",
        """benchmarks = benchmark_scalar_rows()
structure_relevant = benchmarks[
    benchmarks["key"].str.contains(
        "node|chunk|breadcrumb|structure|orphan|parent|page|table",
        case=False,
        regex=True,
    )
]
if structure_relevant.empty:
    print("No chunking-related scalar metrics found in available artifacts.")
display(structure_relevant)""",
    ),
    (
        "code",
        """acceptance = acceptance_rows()
hydex = hybrid_index_rows()
print("Acceptance artifact rows:", len(acceptance))
print("Hybrid point-check rows:", len(hydex))
display(hydex)""",
    ),
    (
        "code",
        """if not hydex.empty:
    latest = hydex.sort_values("generated_at").tail(6)
    latest.plot(
        kind="barh",
        x="file",
        y=["points", "expected_points"],
        title="Latest point-consistency checks",
    )
    plt.tight_layout()
    plt.show()
else:
    print("No point-consistency artifact available.")""",
    ),
]


RETRIEVAL_NOTEBOOK = [
    (
        "md",
        """# 03 — Hybrid retrieval audit

Nguồn: point-consistency payload trong `acceptance_*.json` và các acceptance summary có mode `local`/`cloud`.""",
    ),
    ("code", SETUP_CODE),
    (
        "code",
        """hybrid = hybrid_index_rows()
hybrid""",
    ),
    (
        "code",
        """if not hybrid.empty:
    latest_by_file = hybrid.sort_values("generated_at").groupby("file").tail(1)
    latest_by_file.plot(
        kind="bar",
        x="file",
        y=["points", "expected_points"],
        title="Points vs expected points",
    )
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.show()
else:
    print("No hybrid point-check artifact available.")""",
    ),
    (
        "code",
        """acceptance = acceptance_rows()
acceptance_modes = acceptance[acceptance["mode"].isin(["local", "cloud", "langgraph"])]
display(
    acceptance_modes[
        [
            "file",
            "generated_at",
            "mode",
            "questions",
            "answer_hit_hit",
            "semantic_hit_hit",
            "citation_doc_hit_hit",
            "citation_page_hit_hit",
        ]
    ].tail(20)
)""",
    ),
]


ACCEPTANCE_TIMELINE_NOTEBOOK = [
    (
        "md",
        """# 04 — Acceptance timeline

Mỗi bản ghi acceptance được đọc theo thời điểm `generated_at`. Không này chép dữ liệu.""",
    ),
    ("code", SETUP_CODE),
    (
        "code",
        """acceptance = acceptance_rows()
acceptance = acceptance.copy()
acceptance["generated_at_dt"] = pd.to_datetime(acceptance["generated_at"], errors="coerce", utc=True)
acceptance = acceptance.sort_values("generated_at_dt")
acceptance[
    [
        "file",
        "generated_at_dt",
        "mode",
        "questions",
        "answer_hit_hit",
        "semantic_hit_hit",
        "citation_doc_hit_hit",
        "citation_page_hit_hit",
        "providers",
    ]
].tail(30)""",
    ),
    (
        "code",
        """chart_data = acceptance.dropna(subset=["generated_at_dt", "answer_hit_num"])
if not chart_data.empty:
    chart_data.plot(
        kind="line",
        x="generated_at_dt",
        y="answer_hit_num",
        marker="o",
        title="Accepted answer count over recorded acceptance runs",
        legend=False,
    )
    plt.ylabel("answer_hit numerator")
    plt.tight_layout()
    plt.show()
else:
    print("No timestamped answer-hit data available.")""",
    ),
]


RELEASE_NOTEBOOK = [
    (
        "md",
        """# 05 — Release serving acceptance

Không hardcode bộ release. Nếu artifact `v0.6.2` không nằm trong `data/exports`, notebook hiện danh sách artifact gần nhất.""",
    ),
    ("code", SETUP_CODE),
    (
        "code",
        """acceptance = acceptance_rows()
acceptance = acceptance.copy()
acceptance["generated_at_dt"] = pd.to_datetime(acceptance["generated_at"], errors="coerce", utc=True)
acceptance = acceptance.sort_values(["generated_at_dt", "file"], na_position="first")
display(
    acceptance[
        [
            "file",
            "generated_at_dt",
            "mode",
            "questions",
            "answer_hit_hit",
            "semantic_hit_hit",
            "citation_doc_hit_hit",
            "citation_page_hit_hit",
            "refusal_marker_hit",
            "secondary_cloud_count",
            "local_fallback_count",
        ]
    ].tail(20)
)""",
    ),
    (
        "code",
        """latest_rows = acceptance.dropna(subset=["generated_at_dt"]).groupby("mode").tail(1)
if latest_rows.empty:
    print("No latest acceptance row available for chart.")
else:
    latest_rows.plot(
        kind="bar",
        x="mode",
        y=["answer_hit_num", "semantic_hit_num", "citation_doc_hit_num", "citation_page_hit_num"],
        title="Latest acceptance run by mode",
    )
    plt.tight_layout()
    plt.show()""",
    ),
    (
        "code",
        """if latest_rows.empty:
    print("Point-consistency status unavailable.")
else:
    hybrid = hybrid_index_rows()
    display(hybrid.sort_values("generated_at").tail(10))""",
    ),
]


QWEN_EXPERIMENT_NOTEBOOK = [
    (
        "md",
        """# 06 — qwen3.5-2b experiment comparison

So sánh `qwen3.5-2b` và `qwen2.5-1.5b-instruct` trên cùng experiment corpus sau cloud verify.""",
    ),
    ("code", SETUP_CODE),
    (
        "code",
        """experiment = experiment_acceptance_rows(version="v3")
if experiment.empty:
    print("MISSING ARTIFACT: experiment v3 acceptance files.")
else:
    display(
        experiment[
            [
                "file",
                "generated_at",
                "mode",
                "questions",
                "answer_hit_hit",
                "semantic_hit_hit",
                "citation_doc_hit_hit",
                "citation_page_hit_hit",
            ]
        ].sort_values("file")
    )""",
    ),
    (
        "code",
        """variance = variance_rows()
variance""",
    ),
    (
        "md",
        "## Median và target baseline",
    ),
    (
        "code",
        """variance = variance_rows()
target_metrics = ["answer_hit", "semantic_hit", "citation_doc_hit", "citation_page_hit"]
variance_metrics = variance[variance["metric"].isin(target_metrics)].copy()
median_table = variance_metrics.pivot(index="metric", columns="model", values="median")
median_table""",
    ),
    (
        "code",
        """variance = variance_rows()
variance_metrics = variance[variance["metric"].isin(target_metrics)].copy()
if not variance_metrics.empty:
    pct = variance_metrics.copy()
    pct["percent"] = pct.apply(lambda row: row["median"] / row["denominator"] * 100, axis=1)
    pct_pivot = pct.pivot(index="metric", columns="model", values="percent")
    pct_pivot.plot(
        kind="bar",
        title="Experiment median by metric (%)",
        ylabel="percent",
    )
    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.show()
else:
    print("No variance metrics available.")""",
    ),
    (
        "markdown",
        "## Cloud verify",
    ),
    (
        "code",
        """experiment_meta = experiment_scalar_rows()
display(experiment_meta)""",
    ),
]


FAILURE_NOTEBOOK = [
    (
        "md",
        """# 07 — Citation failure analysis

Chỉ hiện record acceptance fail thật, phân loại theo metric và mode.""",
    ),
    ("code", SETUP_CODE),
    (
        "code",
        """failures = citation_failure_rows()
if failures.empty:
    print("No failed records found in the newest local acceptance artifact.")
else:
    display(failures[["source_file", "mode", "id", "answer_hit", "citation_doc_hit", "citation_page_hit", "refusal_marker"]])""",
    ),
    (
        "code",
        """if failures.empty:
    print("No failure chart data.")
else:
    metric_columns = [
        "answer_hit",
        "citation_doc_hit",
        "citation_page_hit",
        "refusal_marker",
        "secondary_cloud_used",
        "local_fallback_used",
    ]
    rows = []
    for mode, group in failures.groupby("mode"):
        for metric in metric_columns:
            rows.append({"mode": mode, "metric": metric, "failed_count": int((group[metric] == False).sum())})
    failure_summary = pd.DataFrame(rows)
    failure_summary.plot(
        kind="bar",
        x="metric",
        y="failed_count",
        title="Failed metric count by mode",
        legend=False,
    )
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.show()
    display(failure_summary)""",
    ),
    (
        "code",
        """if failures.empty:
    print("No failed AC list.")
else:
    print("Failed acceptance IDs:", ", ".join(sorted(set(failures["id"].astype(str)))))""",
    ),
]


FUTURE_NOTEBOOK = [
    (
        "md",
        """# 08 — Future upgrade priorities

Current experiment median được đối chiếu với target baseline từ `docs/reports/EXPERIMENT_QWEN35_2B_INTERIM.md`.

Target không phải số bịa; nó là số liệu baseline đã ghi trong report ở thời điểm report.""",
    ),
    ("code", SETUP_CODE),
    (
        "code",
        """targets = pd.DataFrame(
    [
        {"metric": "answer_hit", "target": 47, "denominator": 55, "source": "Original v0.6.2 baseline"},
        {"metric": "semantic_hit", "target": 27, "denominator": 27, "source": "Original v0.6.2 baseline"},
        {"metric": "citation_doc_hit", "target": 42, "denominator": 50, "source": "Original v0.6.2 baseline"},
        {"metric": "citation_page_hit", "target": 21, "denominator": 27, "source": "Original v0.6.2 baseline"},
    ]
)
variance = variance_rows()
current_names = ["answer_hit", "semantic_hit", "citation_doc_hit", "citation_page_hit"]
variance_metrics = variance[variance["metric"].isin(current_names)].copy()
qwen35 = variance_metrics[variance_metrics["model"] == "qwen3.5-2b"][["metric", "median", "denominator"]]
current = qwen35.rename(columns={"median": "current", "denominator": "denominator_current"})
target_table = targets.merge(current, left_on="metric", right_on="metric", how="left")
target_table""",
    ),
    (
        "code",
        """priorities = pd.DataFrame(
    [
        {"priority": "1", "work": "Sửa 62 bảng bị VLM rejected", "expected_effect": "Tăng citation_page_hit và citation_doc_hit"},
        {"priority": "2", "work": "Sửa breadcrumb/chunking Điều-Khoản", "expected_effect": "Tăng citation_doc_hit và semantic_hit"},
        {"priority": "3", "work": "Chuẩn hóa canonical facts", "expected_effect": "Giảm lỗi medical/y tế"},
        {"priority": "4", "work": "Rebuild index + đo lại 3 vòng", "expected_effect": "Kết luận model ổn định"},
    ]
)
priorities""",
    ),
    (
        "code",
        """target_table = targets.merge(current, on="metric", how="left")
target_table["current_percent"] = target_table["current"] / target_table["denominator"] * 100
target_table["target_percent"] = target_table["target"] / target_table["denominator"] * 100
target_table.plot(
    kind="bar",
    x="metric",
    y=["target_percent", "current_percent"],
    title="Target vs current experiment (%)",
)
plt.xticks(rotation=0)
plt.tight_layout()
plt.show()""",
    ),
]


NOTEBOOKS: dict[str, list[tuple[str, str]]] = {
    "00_evaluation_index.ipynb": INDEX_NOTEBOOK,
    "01_ocr_ingestion_quality.ipynb": OCR_NOTEBOOK,
    "02_structure_chunking_audit.ipynb": CHUNKING_NOTEBOOK,
    "03_hybrid_retrieval_audit.ipynb": RETRIEVAL_NOTEBOOK,
    "04_acceptance_timeline_overview.ipynb": ACCEPTANCE_TIMELINE_NOTEBOOK,
    "05_release_v062_serving_acceptance.ipynb": RELEASE_NOTEBOOK,
    "06_qwen35_experiment_comparison.ipynb": QWEN_EXPERIMENT_NOTEBOOK,
    "07_citation_failure_analysis.ipynb": FAILURE_NOTEBOOK,
    "08_future_upgrade_priorities.ipynb": FUTURE_NOTEBOOK,
}


def build_notebooks() -> list[Path]:
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    for filename, cells in NOTEBOOKS.items():
        title = filename.replace(".ipynb", "")
        notebook = _notebook(cells, title)
        path = EVAL_DIR / filename
        nbformat.write(notebook, path)
        created.append(path)
    return created


if __name__ == "__main__":
    for notebook_path in build_notebooks():
        print(notebook_path)
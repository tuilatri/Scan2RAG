"""Download the two pinned HF models into the project-local untracked cache.

Cached files live in `.cache/huggingface` (gitignored). Run once when setting
up a new machine; afterwards backend/scripts use the same cache via HF_HOME.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "huggingface"

PINNED = {
    "intfloat/multilingual-e5-small": "614241f622f53c4eeff9890bdc4f31cfecc418b3",
    "BAAI/bge-reranker-base": "2cfc18c9415c912f9d8155881c133215df768a70",
}


def main() -> None:
    # This script is the *only* place allowed to reach the network for models.
    os.environ.pop("HF_HUB_OFFLINE", None)
    os.environ.pop("TRANSFORMERS_OFFLINE", None)
    os.environ["HF_HOME"] = str(CACHE)

    from huggingface_hub import snapshot_download  # noqa: E402

    CACHE.mkdir(parents=True, exist_ok=True)
    for repo_id, revision in PINNED.items():
        path = snapshot_download(
            repo_id=repo_id, revision=revision, cache_dir=str(CACHE)
        )
        print(f"READY {repo_id} @ {revision[:8]} -> {path}")


if __name__ == "__main__":
    sys.exit(main())

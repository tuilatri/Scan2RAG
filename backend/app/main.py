"""FastAPI Application Entrypoint for Scan2RAG."""

import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.document_endpoints import router as doc_router
from app.api.ocr_endpoints import router as ocr_router
from app.api.qa_endpoints import router as qa_router
from app.api.vl18_endpoints import router as vl18_router
from app.core.rate_limit import RateLimitMiddleware


@asynccontextmanager
async def lifespan(_: FastAPI):
    start = time.time()
    print("[warmup] loading models and checking Qdrant...", flush=True)
    from app.api.qa_endpoints import get_qa_service

    qa = get_qa_service()
    _ = qa.hybrid_searcher.embedder.model  # force HF model into RAM
    _ = qa.reranker.model

    store = qa.hybrid_searcher.vector_store
    info = store.client.get_collection(store.collection_name)
    points = int(info.points_count)
    expected = int(os.getenv("QDRANT_EXPECTED_POINTS", "7176"))
    print(
        f"[warmup] models loaded | Qdrant points={points}/{expected} | "
        f"{time.time() - start:.1f}s",
        flush=True,
    )
    if points != expected:
        print(
            f"[warmup] WARNING: expected {expected} points, found {points}; "
            "run scripts/ingest_chunks_to_qdrant.py if stale",
            flush=True,
        )
    yield


app = FastAPI(
    title="Scan2RAG Legal Intelligence API",
    description="Vietnamese Legal & Military Medical Document Intelligence RAG API",
    version="0.6.2",
    lifespan=lifespan,
)

# CORS Middleware configured via CORS_ORIGINS env (no wildcard with credentials)
_raw_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://localhost:5174,http://127.0.0.1:5173",
)
_allowed_origins = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(RateLimitMiddleware)

app.include_router(qa_router)
app.include_router(doc_router)
app.include_router(ocr_router)
app.include_router(vl18_router)


@app.get("/")
def root():
    return {
        "message": "Welcome to Scan2RAG Legal Intelligence API",
        "docs_url": "/docs",
        "health_url": "/api/v1/health",
    }

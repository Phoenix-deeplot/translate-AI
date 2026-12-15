import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import (
    APP_MODE,
    BUNDLE_DIR,
    CN_MIRROR_URL,
    DESKTOP_DOWNLOAD_URL,
    R2_PUBLIC_BASE_URL,
    TRIAL_MAX_CALLS,
    TRIAL_WINDOW_SECONDS,
)
from .database import get_db, init_db
from .routers import ai, documents, profile, settings, sources, vocabulary
from .routers.sources import seed_default_sources
from .services.dictionary import seed_starter_dictionary
from .services.ratelimit import get_trial_remaining

SAMPLE_PARAGRAPHS = [
    (
        "Chapter 01 · Fiscal Decentralization",
        "Fiscal decentralization creates incentives for local governments to compete for investment across different jurisdictions. However, without adequate institutional safeguards, this process may exacerbate regional economic disparities and weaken macroeconomic stability.",
    ),
    (
        "Chapter 01 · Fiscal Decentralization",
        "Empirical evidence suggests that when subnational authorities gain greater autonomy over taxation and public expenditure, accountability improves—provided that transparent regulatory frameworks and clear budget constraints are already in place.",
    ),
    (
        "Chapter 01 · Fiscal Decentralization",
        "At the same time, rapid technological consolidation and asymmetric capital liquidity can create structural bottlenecks. Policymakers must therefore calibrate monetary and fiscal instruments to sustain long-term resilience rather than short-term stagnation.",
    ),
]


def _seed_sample_document() -> None:
    with get_db() as conn:
        cnt = conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]
        if cnt > 0:
            return
        total_words = sum(len(p[1].split()) for p in SAMPLE_PARAGRAPHS)
        cur = conn.execute(
            """
            INSERT INTO documents (title, source_type, source_ref, domain, total_words)
            VALUES (?, 'txt', 'builtin_sample', 'political_economy', ?)
            """,
            ("Political Economy · Fiscal Decentralization (Sample)", total_words),
        )
        doc_id = cur.lastrowid
        conn.executemany(
            """
            INSERT INTO paragraphs (document_id, paragraph_index, chapter_title, text, word_count)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (doc_id, idx, ch, txt, len(txt.split()))
                for idx, (ch, txt) in enumerate(SAMPLE_PARAGRAPHS)
            ],
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_starter_dictionary()
    seed_default_sources()
    _seed_sample_document()
    yield


app = FastAPI(title="知树翻译 API", version="0.2.0", lifespan=lifespan)

_cors_env = os.environ.get("CORS_ORIGINS", "").strip()
if _cors_env:
    _allow_origins = [o.strip() for o in _cors_env.split(",") if o.strip()]
elif APP_MODE == "web_trial":
    _allow_origins = ["*"]
else:
    _allow_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allow_origins,
    allow_credentials=False if _allow_origins == ["*"] else True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(profile.router)
app.include_router(documents.router)
app.include_router(vocabulary.router)
app.include_router(ai.router)
app.include_router(sources.router)
app.include_router(settings.router)


@app.get("/api/v1/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/app/info")
def app_info(request: Request):
    win_url = (
        f"{R2_PUBLIC_BASE_URL}/downloads/ZhishuReading-Windows-x64.zip"
        if R2_PUBLIC_BASE_URL
        else DESKTOP_DOWNLOAD_URL
    )
    mac_url = (
        f"{R2_PUBLIC_BASE_URL}/downloads/ZhishuReading-macOS.zip"
        if R2_PUBLIC_BASE_URL
        else DESKTOP_DOWNLOAD_URL
    )
    return {
        "app_mode": APP_MODE,
        "desktop_download_url": win_url,
        "desktop_mac_url": mac_url,
        "cn_mirror_url": CN_MIRROR_URL,
        "trial_remaining": get_trial_remaining(request),
        "trial_limit": TRIAL_MAX_CALLS,
        "trial_window_hours": TRIAL_WINDOW_SECONDS // 3600,
    }


FRONTEND_DIST = BUNDLE_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        target = FRONTEND_DIST / full_path
        if full_path and target.exists() and target.is_file():
            return FileResponse(target)
        return FileResponse(FRONTEND_DIST / "index.html")

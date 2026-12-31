from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.system import router as system_router
from app.api.v1 import router as v1_router
from app.core.config import get_settings
from app.integrations.payments.blockonomics import BlockonomicsConfigurationError, BlockonomicsError

settings = get_settings()

app = FastAPI(
    title="Rapidfinil Commerce API",
    version="0.1.0",
)

# Permissive-but-scoped-to-localhost default: the Vite dev server picks
# whichever port is free (3000, 3001, 3002, ...), so a fixed origin list
# breaks on every restart. Tighten this to explicit origins before
# production (see docs/backend-spec.md security baseline).
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=settings.cors_allow_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(BlockonomicsError)
@app.exception_handler(BlockonomicsConfigurationError)
async def _blockonomics_error_handler(request: Request, exc: Exception) -> JSONResponse:
    # Handled here (not left to propagate) so the response passes back through
    # CORSMiddleware and carries Access-Control-Allow-Origin — an unhandled
    # 500 is emitted above that middleware and the browser reports it only as
    # "NetworkError when attempting to fetch resource".
    return JSONResponse(status_code=502, content={"detail": str(exc)})


app.include_router(system_router)
app.include_router(v1_router)

# Serves admin-uploaded product photos back out (see app/services/uploads.py)
# so a ProductImage.storage_key can be a real URL the storefront renders
# directly — the directory is created on first upload if it doesn't exist
# yet, but StaticFiles needs it to exist at mount time too.
_uploads_dir = Path(settings.uploads_dir)
_uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=_uploads_dir), name="uploads")

# --- Serve the Vite-built frontend (production) ---
# dist/ is produced by `npm run build` and bundled into the image by the
# Dockerfile's frontend build stage. Assets are immutable (Vite hashes
# filenames) so they can be cached aggressively.
_dist_dir = Path(__file__).resolve().parent.parent / "dist"
if _dist_dir.exists():
    app.mount(
        "/assets",
        StaticFiles(directory=_dist_dir / "assets"),
        name="assets",
    )
    app.mount(
        "/favicon.jpg",
        StaticFiles(directory=_dist_dir),
        name="favicon",
    )

    @app.get("/")
    async def _root() -> FileResponse:
        # SPA entrypoint for the root path — the {full_path:path} catch-all
        # below does not match "/", so the homepage needs its own route.
        return FileResponse(_dist_dir / "index.html")

    @app.get("/{full_path:path}")
    async def _spa_fallback(full_path: str):
        # Don't swallow API, upload, or health routes — they're matched
        # earlier by their own routers/mounts, but guard anyway.
        if full_path.startswith(("api/", "uploads/", "assets", "favicon.jpg")):
            raise HTTPException(status_code=404)
        return FileResponse(_dist_dir / "index.html")

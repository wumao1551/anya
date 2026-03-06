"""FastAPI application entry point."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.routers import auth
from app.routers import chat as chat_router
from app.routers import settings as settings_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="高等数学学习平台", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(settings_router.router)
app.include_router(chat_router.router)

# Mount static files
static_dir = Path(__file__).resolve().parent.parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
async def root():
    """Root: welcome HTML or redirect to frontend."""
    index_path = static_dir / "index.html"
    if index_path.exists():
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/static/index.html")
    return {"message": "Welcome to 高等数学学习平台 API", "docs": "/docs"}

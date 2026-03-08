"""FastAPI application entry point."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.routers import auth
from app.routers import chat as chat_router
from app.routers import homework as homework_router
from app.routers import plans as plans_router
from app.routers import search as search_router
from app.routers import settings as settings_router
from app.routers import wrong_questions as wrong_questions_router
from app.routers import checkins as checkins_router
from app.routers import materials as materials_router
from app.routers import admin as admin_router
from app.routers import daily_tasks as daily_tasks_router
from app.routers import account as account_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="高等数学学习平台", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(settings_router.router)
app.include_router(chat_router.router)
app.include_router(search_router.router)
app.include_router(homework_router.router)
app.include_router(plans_router.router)
app.include_router(wrong_questions_router.router)
app.include_router(checkins_router.router)
app.include_router(materials_router.router)
app.include_router(admin_router.router)
app.include_router(daily_tasks_router.router)
app.include_router(daily_tasks_router.generate_router)
app.include_router(account_router.router)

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

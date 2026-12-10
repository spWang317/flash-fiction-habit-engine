from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.router import router as auth_router
from app.config import settings
from app.daily.router import router as daily_router
from app.events.router import router as events_router
from app.reads.router import router as reads_router
from app.search.router import router as search_router
from app.settlement.router import router as settlement_router
from app.works.router import router as works_router

app = FastAPI(title="Flash Fiction Habit Engine", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    auth_router,
    daily_router,
    works_router,
    events_router,
    reads_router,
    search_router,
    settlement_router,
):
    app.include_router(router)


@app.get("/health")
async def health():
    return {"status": "ok"}

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import check_db_health
from app.routers.approvals import router as approvals_router
from app.routers.auth import router as auth_router
from app.routers.chat import router as chat_router
from app.routers.clinical import router as clinical_router
from app.routers.eval import router as eval_router
from app.routers.ews import router as ews_router
from app.routers.inventory import router as inventory_router
from app.routers.knowledge import router as knowledge_router
from app.routers.lab_explainer import router as lab_explainer_router
from app.routers.operations import router as operations_router
from app.routers.pharmacy import router as pharmacy_router
from app.routers.reports import router as reports_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Role-aware Hospital Intelligence & Workflow Orchestration API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys([*settings.cors_origin_list, "http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5174", "http://127.0.0.1:5174"])),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(clinical_router)
app.include_router(ews_router)
app.include_router(lab_explainer_router)
app.include_router(operations_router)
app.include_router(pharmacy_router)
app.include_router(inventory_router)
app.include_router(approvals_router)
app.include_router(knowledge_router)
app.include_router(chat_router)
app.include_router(eval_router)
app.include_router(reports_router)


@app.get("/", tags=["System"])
def root() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
    }


@app.get("/health", tags=["System"])
def health() -> dict[str, object]:
    db_status = check_db_health()
    return {
        "status": "ok" if db_status["connected"] else "degraded",
        "environment": settings.app_env,
        "database": db_status,
    }

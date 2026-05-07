import sys
import os
from contextlib import asynccontextmanager
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))


def load_local_env() -> None:
    env_path = Path(__file__).parent.parent / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_local_env()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.migrations import migrate
from backend.routers import (
    analytics,
    auth,
    compliance,
    copilot,
    devices,
    facilities,
    health_records,
    patients,
    predict,
    referrals,
    sync,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    migrate()
    yield


app = FastAPI(
    title="AarogyaAI API",
    description="AI-Enabled Affordable Healthcare & Early Diagnosis Platform - Andhra Pradesh",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(predict.router)
app.include_router(analytics.router)
app.include_router(facilities.router)
app.include_router(patients.router)
app.include_router(auth.router)
app.include_router(compliance.router)
app.include_router(sync.router)
app.include_router(devices.router)
app.include_router(referrals.router)
app.include_router(health_records.router)
app.include_router(copilot.router)


@app.get("/")
def root():
    return {"message": "AarogyaAI Platform - AP Health, Medical & Family Welfare Dept", "status": "running"}


@app.get("/health")
def health():
    return {"status": "ok"}

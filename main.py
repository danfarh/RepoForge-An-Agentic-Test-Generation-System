from __future__ import annotations

import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI

ROOT_DIR = Path(__file__).resolve().parent

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import app as shiny_app

api = FastAPI(
    title="Repo Test Agent Service",
    description="FastAPI service that hosts the Shiny UI and utility API endpoints.",
    version="0.1.0",
)


@api.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


api.mount("/", shiny_app)


if __name__ == "__main__":
    uvicorn.run(
        api,
        host="0.0.0.0",
        port=8000,
        reload=False,
    )

"""FastAPI entrypoint.

CORS is permissive (`allow_origins=["*"]`) deliberately: the deployed
path is same-origin anyway (FrontendStack's CloudFront distribution
proxies `/api/*` to this service, see Infra/infra/frontend_stack.py), so
CORS headers don't gate anything there. This only matters for local dev
(`npm run dev` hitting a FastAPI on a different port directly) and for
the no-authN/Z, public-GET-only API the root README describes -- nothing
here is credentialed, so a permissive origin isn't a new exposure.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .database import Base, get_engine
from .routers import properties
from .validation import ValidationError


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(get_engine())
    yield


app = FastAPI(title="program-12-3 Search API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(properties.router)


@app.exception_handler(ValidationError)
def handle_validation_error(request: Request, exc: ValidationError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"error": str(exc)})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

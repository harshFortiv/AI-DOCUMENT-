import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api import documents, reviews, audit, templates, validation

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

app = FastAPI(title="PropertyDoc AI API", version="1.0.0", description="Property document intelligence and human review workflow")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)
app.include_router(documents.router, prefix=settings.api_prefix)
app.include_router(reviews.router, prefix=settings.api_prefix)
app.include_router(audit.router, prefix=settings.api_prefix)
app.include_router(templates.router, prefix=settings.api_prefix)
app.include_router(validation.router, prefix=settings.api_prefix)


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "PropertyDoc AI Backend",
    }

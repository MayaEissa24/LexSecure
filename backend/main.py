"""LexSecure FastAPI application."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database.connection import get_engine
from routes import auth, detection, messages, steganography
from services import detection_service, shap_service

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Load the models once at the start, so that no user waits for them.
    detection_service.load_detector()
    try:
        shap_service.load_explainer()
    except shap_service.ReferencePhotosError as error:
        logger.warning("SHAP is not available: %s", error)
    yield


app = FastAPI(title="LexSecure API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(messages.router)
app.include_router(steganography.router)
app.include_router(detection.router)


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    """Say what is wrong without repeating the input: it can be a message, key or password."""
    details = [{"loc": item["loc"], "msg": item["msg"]} for item in error.errors()]
    return JSONResponse({"detail": details}, status_code=422)


@app.get("/")
def root() -> dict:
    return {"name": "LexSecure API", "docs": "/docs"}


@app.get("/health")
def health() -> JSONResponse:
    """Say whether the server can reach the database."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except (SQLAlchemyError, ValidationError) as error:
        # Log only the error type: the full text can contain connection details.
        logger.warning("Database check failed: %s", type(error).__name__)
        return JSONResponse({"status": "error", "database": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ok", "database": "connected"})

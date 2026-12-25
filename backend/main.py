"""LexSecure FastAPI application."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database.connection import get_engine
from routes import auth, messages

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="LexSecure API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(messages.router)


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

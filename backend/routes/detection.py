"""Detector and SHAP routes. Uploaded images and all results are not saved."""

from typing import Annotated, Literal

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from routes.auth import CurrentUser, DbSession
from routes.messages import MessageId, get_own_message, stored_file
from services import detection_service, image_service

router = APIRouter(prefix="/api", tags=["detection"])


class PredictionResponse(BaseModel):
    label: Literal["cover", "stego"]
    probability: float = Field(ge=0, le=1, description="How sure the detector is of the label")
    cover_probability: float = Field(ge=0, le=1)
    stego_probability: float = Field(ge=0, le=1)


class ExplanationResponse(BaseModel):
    explanation: str
    heatmap: str | None = Field(description="PNG picture as base64 text, or null")
    is_mock: bool


@router.post("/detection/predict")
def predict(user: CurrentUser, image: Annotated[UploadFile, File()]) -> PredictionResponse:
    """Say whether a 256x256 PNG looks like a cover or a stego image."""
    png = image_service.read_upload(image, ("PNG",), exact_size=True)
    try:
        return PredictionResponse(**detection_service.predict(png))
    except detection_service.UnsupportedImageError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None


@router.post("/explain/shap")
def explain(user: CurrentUser, image: Annotated[UploadFile, File()]) -> ExplanationResponse:
    """Explain the detector result for a 256x256 PNG."""
    png = image_service.read_upload(image, ("PNG",), exact_size=True)
    return ExplanationResponse(**detection_service.explain(png))


def _prepared_png(db: DbSession, user: CurrentUser, message_id: int) -> bytes:
    _, image = get_own_message(db, user, message_id, not_sent=True)
    return stored_file(image).read_bytes()


@router.post("/detection/predict/{message_id}")
def predict_prepared(message_id: MessageId, user: CurrentUser, db: DbSession) -> PredictionResponse:
    """Check a prepared image. Only its sender can, and only before sending."""
    return PredictionResponse(**detection_service.predict(_prepared_png(db, user, message_id)))


@router.post("/explain/shap/{message_id}")
def explain_prepared(
    message_id: MessageId, user: CurrentUser, db: DbSession
) -> ExplanationResponse:
    """Explain the detector result for a prepared image. Same rules as the check."""
    return ExplanationResponse(**detection_service.explain(_prepared_png(db, user, message_id)))

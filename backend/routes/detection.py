"""Detector and SHAP routes. Uploaded images and all results are not saved."""

from typing import Annotated, Literal

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from routes.auth import CurrentUser, DbSession
from routes.messages import MessageId, get_own_message, stored_file
from services import detection_service, image_service, shap_service

router = APIRouter(prefix="/api", tags=["detection"])


class PredictionResponse(BaseModel):
    label: Literal["cover", "stego"]
    probability: float = Field(ge=0, le=1, description="How sure the detector is of the label")
    cover_probability: float = Field(ge=0, le=1)
    stego_probability: float = Field(ge=0, le=1)


class RegionResponse(BaseModel):
    name: str = Field(description="One of 9 places, for example Upper left")
    pushes_towards: Literal["cover", "stego"]
    share: float = Field(ge=0, le=1, description="Share of the influence of all 9 regions")


class ExplanationResponse(BaseModel):
    label: Literal["cover", "stego"]
    explanation: str
    note: str
    regions: list[RegionResponse] = Field(description="The 3 most important, strongest first")
    heatmap: str = Field(
        description="256x256 PNG as base64 text. Red pushes towards Stego, blue towards Cover"
    )


def _explain(png: bytes) -> ExplanationResponse:
    try:
        return ExplanationResponse(**shap_service.explain(png))
    except detection_service.UnsupportedImageError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    except shap_service.ReferencePhotosError:
        problem = "The SHAP reference photos are not available. Please contact the administrator."
    except shap_service.ExplanationError:
        problem = "SHAP could not explain this image. You can still send the message."
    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, problem)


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
    return _explain(png)


def _prepared_png(db: DbSession, user: CurrentUser, message_id: int) -> bytes:
    _, image = get_own_message(db, user, message_id, not_sent=True)
    png = stored_file(image).read_bytes()
    db.rollback()  # free the message and the connection: SHAP can take a few seconds
    return png


@router.post("/detection/predict/{message_id}")
def predict_prepared(message_id: MessageId, user: CurrentUser, db: DbSession) -> PredictionResponse:
    """Check a prepared image. Only its sender can, and only before sending."""
    return PredictionResponse(**detection_service.predict(_prepared_png(db, user, message_id)))


@router.post("/explain/shap/{message_id}")
def explain_prepared(
    message_id: MessageId, user: CurrentUser, db: DbSession
) -> ExplanationResponse:
    """Explain the detector result for a prepared image. Same rules as the check."""
    return _explain(_prepared_png(db, user, message_id))

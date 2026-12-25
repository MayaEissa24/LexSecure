"""MOCK: the trained detector and the SHAP code are not delivered yet.

The results are fixed values. They say nothing about the image.
"""

IS_MOCK = True


def predict(image_png: bytes) -> dict:
    """Always return the same demo prediction."""
    return {"label": "cover", "probability": 0.5, "is_mock": IS_MOCK}


def explain(image_png: bytes) -> dict:
    """Return a demo explanation with no heatmap."""
    return {
        "explanation": "[Demo result] SHAP is not connected yet.",
        "heatmap": None,
        "is_mock": IS_MOCK,
    }

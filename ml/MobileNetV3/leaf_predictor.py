"""CO-PLANT MobileNetV3-Large inference.

Python: predictor = LeafPredictor(path_to_best_pt)
        result = predictor.predict(path_or_bytes)
HTTP: put best.pt beside this file or set CPLANT_CHECKPOINT, then run
      python -m uvicorn leaf_predictor:create_app --factory
POST /predict accepts a multipart field named file. Confidence is the
uncalibrated percentage of softmax mass on the highest scoring class.
"""

import os
import sys
from io import BytesIO
from pathlib import Path

import torch
from PIL import Image, ImageOps
from torchvision import models, transforms


DEFAULT_CHECKPOINT = Path(__file__).resolve().with_name("best.pt")
MAX_UPLOAD = 10 * 1024 * 1024
MAX_PIXELS = 25_000_000
CONDITIONS = {
    "Haunglongbing_(Citrus_greening)": "Huanglongbing (Citrus Greening)",
    "Cercospora_leaf_spot Gray_leaf_spot": "Cercospora Leaf Spot (Gray Leaf Spot)",
    "Spider_mites Two-spotted_spider_mite": "Two-Spotted Spider Mites",
}

# The portable soil model lives beside MobileNetV3 in the repository's ml folder.
SOIL_MODEL_DIR = Path(__file__).resolve().parents[1] / "Soil_predictor"
if str(SOIL_MODEL_DIR) not in sys.path:
    sys.path.insert(0, str(SOIL_MODEL_DIR))
from soil_predictor import soil_report


def format_label(label):
    _, condition = label.split("___", 1)
    return CONDITIONS.get(condition, condition.replace("_", " ").strip().title())


class InvalidImage(ValueError):
    """The input cannot be used as a single leaf photo."""


class LeafPredictor:
    """Load once per backend process. Accept a path, uploaded bytes or a PIL image."""

    def __init__(self, checkpoint=None, device=None):
        if checkpoint is None:
            checkpoint = os.environ.get("CPLANT_CHECKPOINT", DEFAULT_CHECKPOINT)
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        state = torch.load(checkpoint, map_location="cpu", weights_only=True)
        self.classes = list(state["classes"])
        if len(set(self.classes)) != 38 or len(self.classes) != 38:
            raise ValueError("Expected the 38-class CO-PLANT MobileNetV3 checkpoint.")
        self.labels = [format_label(name) for name in self.classes]
        self.model = models.mobilenet_v3_large(weights=None, num_classes=len(self.classes))
        self.model.load_state_dict(state["model_state_dict"], strict=True)
        self.model.to(self.device).eval()
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])

    def _prepare(self, image):
        if image.width * image.height > MAX_PIXELS:
            raise InvalidImage("Image exceeds 25 megapixels.")
        if getattr(image, "is_animated", False):
            raise InvalidImage("Upload a single still image.")
        return self.transform(ImageOps.exif_transpose(image).convert("RGB"))

    def _read(self, source):
        if isinstance(source, Image.Image):
            return self._prepare(source)
        if isinstance(source, bytes):
            source = BytesIO(source)
        try:
            with Image.open(source, formats=["JPEG", "PNG", "WEBP"]) as image:
                return self._prepare(image)
        except (FileNotFoundError, PermissionError, InvalidImage):
            raise
        except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
            raise InvalidImage("Provide a readable JPEG, PNG or WebP photo.") from exc

    @torch.inference_mode()
    def predict(self, source):
        batch = self._read(source).unsqueeze(0).to(self.device)
        scores = self.model(batch).softmax(dim=1)
        probability, index = scores[0].max(dim=0)
        diagnosis = self.labels[index.item()]
        return {
            "diagnosis": diagnosis,
            "confidence": round(100 * probability.item(), 2),
        }


def create_app():
    """Optional standalone FastAPI service. Load the model once at startup."""
    from fastapi import FastAPI, HTTPException, UploadFile

    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel, Field
    from threading import Lock

    class Prediction(BaseModel):
        diagnosis: str
        confidence: float = Field(ge=0, le=100, description="Uncalibrated top class score (%)")

    predictor = LeafPredictor()
    inference_lock = Lock()
    app = FastAPI(title="CO-PLANT Leaf Diagnosis")

    origins = [s.strip() for s in os.getenv("CPLANT_ORIGINS", "").split(",") if s.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"])

    @app.get("/health")
    def health():
        return {"status": "ready", "model": "MobileNetV3-Large",
                "classes": len(predictor.classes), "device": str(predictor.device)}

    @app.post("/predict", response_model=Prediction)
    def predict(file: UploadFile):
        try:
            with inference_lock:
                payload = file.file.read(MAX_UPLOAD + 1)
                if len(payload) > MAX_UPLOAD:
                    raise HTTPException(413, "Upload a photo of 10 MiB or less.")
                return predictor.predict(payload)
        except InvalidImage as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/soil/predict")
    def predict_soil(profile: dict, include_shap: bool = True):
        try:
            return soil_report(profile, npk_confirmed=True, include_shap=include_shap)
        except (ValueError, TypeError, OverflowError) as exc:
            raise HTTPException(422, str(exc)) from exc

    return app

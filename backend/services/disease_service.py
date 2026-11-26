"""Plant disease classification: image validation, inference, top-k, Grad-CAM."""
from __future__ import annotations

import base64
import io
import json
import logging
from dataclasses import dataclass, field

import numpy as np
import torch
import torch.nn as nn
from PIL import Image, ImageOps, UnidentifiedImageError
from torchvision import transforms
from torchvision.models import mobilenet_v3_small

log = logging.getLogger(__name__)

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


class ImageError(ValueError):
    """Raised when an uploaded image cannot be used. The message is safe to show to users."""


@dataclass
class Prediction:
    label: str
    confidence: float
    top_k: list[dict]
    status: str                 # "confident" | "uncertain" | "unrecognised"
    status_reason: str
    quality_warnings: list[str] = field(default_factory=list)
    heatmap_b64: str | None = None
    preview_b64: str | None = None


class DiseaseService:
    def __init__(self, config):
        self.cfg = config
        Image.MAX_IMAGE_PIXELS = config.MAX_IMAGE_PIXELS
        with open(config.DISEASE_CLASSES_PATH, "r", encoding="utf-8") as f:
            self.classes: list[str] = json.load(f)

        model = mobilenet_v3_small(weights=None)
        model.classifier[3] = nn.Linear(model.classifier[3].in_features, len(self.classes))
        state = torch.load(config.DISEASE_MODEL_PATH, map_location="cpu", weights_only=True)
        model.load_state_dict(state)
        model.eval()
        self.model = model

        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
        ])
        log.info("Disease model loaded with %d classes", len(self.classes))

    # ------------------------------------------------------------------ image handling
    def load_image(self, stream) -> Image.Image:
        try:
            img = Image.open(stream)
            img.load()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise ImageError("The file is not a valid image. Upload a JPG, PNG or WEBP photo.")
        img = ImageOps.exif_transpose(img).convert("RGB")
        if min(img.size) < self.cfg.MIN_IMAGE_SIDE:
            raise ImageError(
                f"The image is too small ({img.width}x{img.height}). Use a photo at least "
                f"{self.cfg.MIN_IMAGE_SIDE}px on each side."
            )
        return img

    @staticmethod
    def quality_warnings(img: Image.Image) -> list[str]:
        """Cheap checks that explain why a prediction may be poor."""
        warnings: list[str] = []
        gray = np.asarray(img.convert("L").resize((256, 256)), dtype=np.float32)

        if gray.mean() < 45:
            warnings.append("The photo is very dark. Retake it in daylight.")
        elif gray.mean() > 225:
            warnings.append("The photo is overexposed. Avoid direct glare on the leaf.")

        # Variance of a Laplacian filter: low values mean a blurry image.
        lap = (-4 * gray[1:-1, 1:-1] + gray[:-2, 1:-1] + gray[2:, 1:-1]
               + gray[1:-1, :-2] + gray[1:-1, 2:])
        if lap.var() < 40:
            warnings.append("The photo looks blurry. Hold the phone steady and focus on the affected leaf.")

        rgb = np.asarray(img.resize((128, 128)), dtype=np.float32)
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        plant_like = ((g > r * 0.9) & (g > b * 1.05)) | ((r > b * 1.1) & (g > b * 1.0) & (r < 230))
        if plant_like.mean() < 0.12:
            warnings.append("Little plant material is visible. Fill the frame with the leaf.")
        return warnings

    # ------------------------------------------------------------------ inference
    def predict(self, img: Image.Image, with_heatmap: bool = True, top_k: int = 3) -> Prediction:
        tensor = self.transform(img).unsqueeze(0)

        with torch.no_grad():
            probs = torch.softmax(self.model(tensor), dim=1)[0]

        k = min(top_k, len(self.classes))
        values, indices = torch.topk(probs, k)
        ranked = [
            {"label": self.classes[i], "confidence": round(float(v), 4)}
            for v, i in zip(values.tolist(), indices.tolist())
        ]
        top1 = ranked[0]
        margin = top1["confidence"] - (ranked[1]["confidence"] if len(ranked) > 1 else 0.0)

        status, reason = self._decide(top1["confidence"], margin, top1["label"])
        pred = Prediction(
            label=top1["label"],
            confidence=top1["confidence"],
            top_k=ranked,
            status=status,
            status_reason=reason,
            quality_warnings=self.quality_warnings(img),
            preview_b64=self._to_b64(img.resize(self._preview_size(img)), "JPEG"),
        )
        if with_heatmap and status != "unrecognised":
            try:
                pred.heatmap_b64 = self._gradcam(img, tensor, indices[0].item())
            except Exception:  # Grad-CAM is a bonus and must never break a diagnosis
                log.exception("Grad-CAM failed")
        return pred

    def _decide(self, confidence: float, margin: float, label: str | None = None) -> tuple[str, str]:
        if confidence < self.cfg.UNCERTAIN_THRESHOLD:
            return ("unrecognised",
                    "The model is not able to match this image to any problem it knows. "
                    "It may show a different crop or problem, or the photo may be unclear.")
        if confidence < self.cfg.CONFIDENT_THRESHOLD or margin < self.cfg.MIN_MARGIN:
            return ("uncertain",
                    "The model sees more than one possible cause. Treat the result as a lead, "
                    "and retake the photo or ask an expert to confirm.")
        if label == "Healthy":
            return ("uncertain",
                    "The model did not detect a supported disease or pest. This does not confirm that the plant is healthy. "
                    "If symptoms are visible, retake a close, well-lit photo or ask an extension officer.")
        return ("confident", "The model is clearly leaning towards this result.")

    # ------------------------------------------------------------------ explainability
    def _gradcam(self, img: Image.Image, tensor: torch.Tensor, class_idx: int) -> str:
        """Grad-CAM heat map showing which part of the leaf drove the prediction."""
        store: dict = {}
        layer = self.model.features[-1]

        def forward_hook(_m, _i, out):
            store["act"] = out
            out.register_hook(lambda grad: store.__setitem__("grad", grad))

        handle = layer.register_forward_hook(forward_hook)
        try:
            self.model.zero_grad()
            logits = self.model(tensor)
            logits[0, class_idx].backward()
        finally:
            handle.remove()

        act = store["act"].detach()[0]            # C x H x W
        grad = store["grad"].detach()[0]
        weights = grad.mean(dim=(1, 2), keepdim=True)
        cam = torch.relu((weights * act).sum(dim=0)).numpy()
        cam = cam - cam.min()
        if cam.max() > 0:
            cam = cam / cam.max()

        size = self._preview_size(img)
        cam_img = Image.fromarray((cam * 255).astype(np.uint8)).resize(size, Image.BICUBIC)
        heat = self._colourise(np.asarray(cam_img, dtype=np.float32) / 255.0)
        base = np.asarray(img.resize(size), dtype=np.float32)
        alpha = (np.asarray(cam_img, dtype=np.float32) / 255.0)[..., None] * 0.55
        blended = base * (1 - alpha) + heat * alpha
        return self._to_b64(Image.fromarray(blended.astype(np.uint8)), "JPEG")

    @staticmethod
    def _colourise(x: np.ndarray) -> np.ndarray:
        """Blue to green to yellow to red colour ramp without needing matplotlib."""
        r = np.clip(1.5 - np.abs(4 * x - 3), 0, 1)
        g = np.clip(1.5 - np.abs(4 * x - 2), 0, 1)
        b = np.clip(1.5 - np.abs(4 * x - 1), 0, 1)
        return np.stack([r, g, b], axis=-1) * 255

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _preview_size(img: Image.Image, max_side: int = 480) -> tuple[int, int]:
        scale = min(1.0, max_side / max(img.size))
        return max(1, int(img.width * scale)), max(1, int(img.height * scale))

    @staticmethod
    def _to_b64(img: Image.Image, fmt: str) -> str:
        buf = io.BytesIO()
        img.save(buf, format=fmt, quality=82)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

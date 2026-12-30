import base64
import io
import json
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity as ssim

from ..config import settings

CIVIC_CATEGORIES = [
    "Pothole",
    "Garbage Overflow",
    "Damaged Streetlight",
    "Drainage Problem",
]

CATEGORY_ALIASES = {
    "pothole": "Pothole",
    "potholes": "Pothole",
    "road_damage": "Pothole",
    "garbage": "Garbage Overflow",
    "garbage_overflow": "Garbage Overflow",
    "trash": "Garbage Overflow",
    "waste": "Garbage Overflow",
    "litter": "Garbage Overflow",
    "streetlight": "Damaged Streetlight",
    "damaged_streetlight": "Damaged Streetlight",
    "broken_streetlight": "Damaged Streetlight",
    "street_light": "Damaged Streetlight",
    "drainage": "Drainage Problem",
    "drainage_problem": "Drainage Problem",
    "blocked_drain": "Drainage Problem",
    "waterlogging": "Drainage Problem",
}


def _decode_image_bgr(image_bytes: bytes) -> Optional[np.ndarray]:
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is not None:
        return img
    try:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def compute_image_embedding(image_bytes: bytes) -> List[float]:
    """
    Computes a deterministic 56-dimensional L2-normalized computer vision embedding:
    - 24 dims: HSV color distribution (8 Hue, 8 Saturation, 8 Value)
    - 16 dims: 4x4 spatial luminance grid
    - 16 dims: Sobel gradient orientation/magnitude histogram
    """
    img = _decode_image_bgr(image_bytes)
    if img is None:
        return [0.0] * 56

    resized = cv2.resize(img, (128, 128), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)

    h_hist = cv2.calcHist([hsv], [0], None, [8], [0, 180]).flatten()
    s_hist = cv2.calcHist([hsv], [1], None, [8], [0, 256]).flatten()
    v_hist = cv2.calcHist([hsv], [2], None, [8], [0, 256]).flatten()

    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    grid = cv2.resize(gray, (4, 4), interpolation=cv2.INTER_AREA).flatten()

    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag, ang = cv2.cartToPolar(gx, gy, angleInDegrees=True)
    bins = np.linspace(0, 360, 17)
    edge_hist = np.zeros(16, dtype=np.float32)
    for i in range(16):
        mask = (ang >= bins[i]) & (ang < bins[i + 1])
        edge_hist[i] = float(np.sum(mag[mask]))

    vec = np.concatenate([h_hist, s_hist, v_hist, grid, edge_hist]).astype(np.float32)
    norm = float(np.linalg.norm(vec))
    if norm > 1e-8:
        vec = vec / norm
    return [round(float(x), 6) for x in vec.tolist()]


class VisionClassifierInterface(ABC):
    @abstractmethod
    def classify(self, image_bytes: bytes) -> Dict[str, Any]:
        raise NotImplementedError


class YOLOv8VisionClassifier(VisionClassifierInterface):
    """Custom-trained or pretrained YOLOv8 civic issue classifier."""

    def __init__(self, model_path: str):
        from ultralytics import YOLO  # type: ignore

        self.model = YOLO(model_path)
        self.model_path = model_path

    def classify(self, image_bytes: bytes) -> Dict[str, Any]:
        img = _decode_image_bgr(image_bytes)
        if img is None:
            raise ValueError("Unable to decode uploaded image.")

        results = self.model.predict(source=img, verbose=False)
        scores = {cat: 0.0 for cat in CIVIC_CATEGORIES}

        if results:
            res = results[0]
            names = res.names or {}
            # Support both YOLO detection (boxes) and YOLO classification (probs)
            if getattr(res, "boxes", None) is not None and len(res.boxes) > 0:
                for box in res.boxes:
                    cls_idx = int(box.cls[0])
                    conf = float(box.conf[0])
                    raw_name = str(names.get(cls_idx, "")).strip().lower().replace(" ", "_")
                    canonical = CATEGORY_ALIASES.get(raw_name)
                    if canonical:
                        scores[canonical] = max(scores[canonical], conf)
            elif getattr(res, "probs", None) is not None:
                probs = res.probs.data.cpu().numpy()
                for cls_idx, prob in enumerate(probs):
                    raw_name = str(names.get(cls_idx, "")).strip().lower().replace(" ", "_")
                    canonical = CATEGORY_ALIASES.get(raw_name)
                    if canonical:
                        scores[canonical] = max(scores[canonical], float(prob))

        total = sum(scores.values())
        if total > 0:
            norm_scores = {k: round(v / total, 4) for k, v in scores.items()}
            predicted = max(scores, key=scores.get)
            confidence = round(scores[predicted], 4)
        else:
            norm_scores = {cat: 0.25 for cat in CIVIC_CATEGORIES}
            predicted = "Pothole"
            confidence = 0.25

        return {
            "predicted_category": predicted,
            "confidence": confidence,
            "all_scores": norm_scores,
            "model_mode": f"yolov8 ({os.path.basename(self.model_path)})",
            "is_production_model": True,
            "model_notice": "Predicted using configured YOLOv8 weights.",
        }


class GeminiVisionClassifier(VisionClassifierInterface):
    """Uses Google Gemini Vision API when GEMINI_API_KEY is configured in backend .env."""

    def classify(self, image_bytes: bytes) -> Dict[str, Any]:
        import google.generativeai as genai

        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel(settings.GEMINI_MODEL)
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")

        prompt = (
            "Classify this civic infrastructure photograph into exactly one of these 4 categories: "
            "Pothole, Garbage Overflow, Damaged Streetlight, Drainage Problem. "
            "Return strict JSON only with keys: predicted_category, confidence (0.0 to 1.0), "
            "and all_scores (object with all 4 categories summing to 1.0)."
        )
        response = model.generate_content([prompt, pil_img])
        text = (response.text or "").strip().strip("`")
        if text.startswith("json"):
            text = text[4:].strip()
        data = json.loads(text)
        pred = data.get("predicted_category", "Pothole")
        if pred not in CIVIC_CATEGORIES:
            pred = CATEGORY_ALIASES.get(pred.lower().replace(" ", "_"), "Pothole")
        conf = float(data.get("confidence", 0.75))
        all_scores = data.get("all_scores") or {c: (conf if c == pred else round((1 - conf) / 3, 4)) for c in CIVIC_CATEGORIES}
        return {
            "predicted_category": pred,
            "confidence": round(max(0.0, min(1.0, conf)), 4),
            "all_scores": all_scores,
            "model_mode": f"gemini_vision ({settings.GEMINI_MODEL})",
            "is_production_model": True,
            "model_notice": "Predicted via Gemini multimodal vision model.",
        }


class OpenAIVisionClassifier(VisionClassifierInterface):
    """Uses OpenAI Vision API when OPENAI_API_KEY is configured in backend .env."""

    def classify(self, image_bytes: bytes) -> Dict[str, Any]:
        from openai import OpenAI

        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        resp = client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": "You classify civic infrastructure photos into Pothole, Garbage Overflow, Damaged Streetlight, or Drainage Problem. Respond in JSON with keys: predicted_category, confidence, all_scores.",
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Classify this civic issue image."},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                    ],
                },
            ],
            max_tokens=250,
        )
        data = json.loads(resp.choices[0].message.content)
        pred = data.get("predicted_category", "Pothole")
        if pred not in CIVIC_CATEGORIES:
            pred = CATEGORY_ALIASES.get(pred.lower().replace(" ", "_"), "Pothole")
        conf = float(data.get("confidence", 0.75))
        all_scores = data.get("all_scores") or {c: (conf if c == pred else round((1 - conf) / 3, 4)) for c in CIVIC_CATEGORIES}
        return {
            "predicted_category": pred,
            "confidence": round(max(0.0, min(1.0, conf)), 4),
            "all_scores": all_scores,
            "model_mode": f"openai_vision ({settings.OPENAI_MODEL})",
            "is_production_model": True,
            "model_notice": "Predicted via OpenAI vision model.",
        }


class OpenCVFeatureAnalyzer(VisionClassifierInterface):
    """
    Deterministic OpenCV visual-descriptor analyzer used when custom YOLOv8 weights
    or Vision LLM API keys are not yet configured.
    Transparently reports is_production_model=False so users know to confirm the category.
    """

    def classify(self, image_bytes: bytes) -> Dict[str, Any]:
        img = _decode_image_bgr(image_bytes)
        if img is None:
            raise ValueError("Unable to decode image file.")

        resized = cv2.resize(img, (256, 256), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

        h, s, v = cv2.split(hsv)
        mean_sat = float(np.mean(s)) / 255.0
        mean_val = float(np.mean(v)) / 255.0
        std_val = float(np.std(v)) / 255.0

        # Edge & texture features
        edges = cv2.Canny(gray, 60, 160)
        edge_density = float(np.mean(edges > 0))
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var()) / 2500.0
        lap_var = min(1.0, lap_var)

        # Vertical vs horizontal gradient bias (useful for poles vs road/drainage surfaces)
        gx = np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3))
        gy = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3))
        vertical_ratio = float(np.sum(gx) / (np.sum(gx) + np.sum(gy) + 1e-6))

        # Low-saturation gray/dark asphalt texture + central dark depression -> Pothole signal
        asphalt_mask = (s < 65) & (v > 35) & (v < 175)
        asphalt_ratio = float(np.mean(asphalt_mask))
        dark_patch = float(np.mean((v < 85) & (s < 70)))

        # High color variance / multi-hue saturation -> Garbage Overflow signal
        colorful_clutter = float(np.mean(s > 95))
        hue_std = float(np.std(h)) / 90.0

        # Night / low ambient brightness with bright localized lamp/glare -> Streetlight signal
        dark_sky = float(np.mean(v < 55))
        bright_spot = float(np.mean(v > 220))

        # Specular water / muddy brown-teal / reflective sheen -> Drainage signal
        water_hue = float(np.mean(((h >= 12) & (h <= 32)) | ((h >= 85) & (h <= 115))))
        sheen_ratio = float(np.mean((v > 180) & (s < 45)))

        raw_scores = {
            "Pothole": 0.25 + 0.45 * asphalt_ratio + 0.35 * dark_patch + 0.25 * lap_var - 0.15 * colorful_clutter,
            "Garbage Overflow": 0.20 + 0.50 * colorful_clutter + 0.30 * hue_std + 0.25 * edge_density + 0.15 * mean_sat,
            "Damaged Streetlight": 0.18 + 0.45 * dark_sky + 0.35 * bright_spot + 0.40 * max(0.0, vertical_ratio - 0.42) + 0.15 * std_val,
            "Drainage Problem": 0.22 + 0.35 * water_hue + 0.30 * sheen_ratio + 0.20 * (1.0 - mean_val) + 0.20 * edge_density,
        }
        # Ensure positive logits for softmax
        vals = np.array([max(0.05, raw_scores[c]) for c in CIVIC_CATEGORIES], dtype=np.float64)
        exp_vals = np.exp((vals - np.max(vals)) * 3.0)
        probs = exp_vals / np.sum(exp_vals)

        all_scores = {cat: round(float(probs[i]), 4) for i, cat in enumerate(CIVIC_CATEGORIES)}
        predicted = max(all_scores, key=all_scores.get)

        return {
            "predicted_category": predicted,
            "confidence": all_scores[predicted],
            "all_scores": all_scores,
            "model_mode": "opencv_feature_heuristic",
            "is_production_model": False,
            "model_notice": (
                "Custom YOLOv8 civic weights (YOLO_MODEL_PATH) or Vision LLM API key are not configured. "
                "Showing deterministic OpenCV visual-feature scores; please verify or adjust the category before submitting."
            ),
        }


def get_vision_classifier() -> VisionClassifierInterface:
    provider = settings.AI_VISION_PROVIDER

    if provider in ("auto", "yolo") and settings.YOLO_MODEL_PATH and os.path.exists(settings.YOLO_MODEL_PATH):
        try:
            return YOLOv8VisionClassifier(settings.YOLO_MODEL_PATH)
        except Exception:
            if provider == "yolo":
                raise

    if provider in ("auto", "gemini") and settings.GEMINI_API_KEY:
        try:
            return GeminiVisionClassifier()
        except Exception:
            if provider == "gemini":
                raise

    if provider in ("auto", "openai") and settings.OPENAI_API_KEY:
        try:
            return OpenAIVisionClassifier()
        except Exception:
            if provider == "openai":
                raise

    return OpenCVFeatureAnalyzer()


def classify_civic_image(image_bytes: bytes) -> Dict[str, Any]:
    classifier = get_vision_classifier()
    result = classifier.classify(image_bytes)
    result["image_embedding"] = compute_image_embedding(image_bytes)
    return result


def get_ai_model_status() -> Dict[str, Any]:
    yolo_ready = bool(settings.YOLO_MODEL_PATH and os.path.exists(settings.YOLO_MODEL_PATH))
    gemini_ready = bool(settings.GEMINI_API_KEY)
    openai_ready = bool(settings.OPENAI_API_KEY)
    active_vision = (
        "yolov8"
        if yolo_ready
        else "gemini_vision"
        if gemini_ready
        else "openai_vision"
        if openai_ready
        else "opencv_feature_heuristic"
    )
    active_llm = (
        f"gemini ({settings.GEMINI_MODEL})"
        if gemini_ready
        else f"openai ({settings.OPENAI_MODEL})"
        if openai_ready
        else "deterministic_data_summary"
    )
    return {
        "vision_classifier": active_vision,
        "is_production_vision_model": yolo_ready or gemini_ready or openai_ready,
        "yolo_weights_configured": yolo_ready,
        "llm_assistant_provider": active_llm,
        "llm_api_configured": gemini_ready or openai_ready,
        "duplicate_detection": "haversine_gps + tfidf_cosine + cv_embedding_cosine",
        "resolution_verification": "opencv_ssim_histogram_change",
        "priority_engine": "transparent_rule_based_scoring",
    }


def compare_before_after_images(before_bytes: Optional[bytes], after_bytes: bytes) -> Dict[str, Any]:
    """
    Compares before and after resolution photographs using SSIM, HSV histogram correlation,
    and edge/dark-anomaly surface reduction.
    """
    after_img = _decode_image_bgr(after_bytes)
    if after_img is None:
        return {
            "ai_verdict": "Unable to verify",
            "ai_confidence": 0.0,
            "visual_change_score": 0.0,
            "ssim_score": 0.0,
            "ai_notes": "After-resolution image could not be decoded.",
        }

    if not before_bytes:
        return {
            "ai_verdict": "Unable to verify",
            "ai_confidence": 0.35,
            "visual_change_score": 0.0,
            "ssim_score": 0.0,
            "ai_notes": "No original 'before' photograph is attached to this complaint for visual comparison.",
        }

    before_img = _decode_image_bgr(before_bytes)
    if before_img is None:
        return {
            "ai_verdict": "Unable to verify",
            "ai_confidence": 0.3,
            "visual_change_score": 0.0,
            "ssim_score": 0.0,
            "ai_notes": "Original 'before' photograph could not be decoded.",
        }

    size = (256, 256)
    b_res = cv2.resize(before_img, size, interpolation=cv2.INTER_AREA)
    a_res = cv2.resize(after_img, size, interpolation=cv2.INTER_AREA)

    b_gray = cv2.cvtColor(b_res, cv2.COLOR_BGR2GRAY)
    a_gray = cv2.cvtColor(a_res, cv2.COLOR_BGR2GRAY)

    ssim_val = float(ssim(b_gray, a_gray))
    visual_change = max(0.0, min(1.0, 1.0 - ssim_val))

    # Color histogram similarity
    b_hsv = cv2.cvtColor(b_res, cv2.COLOR_BGR2HSV)
    a_hsv = cv2.cvtColor(a_res, cv2.COLOR_BGR2HSV)
    b_hist = cv2.calcHist([b_hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
    a_hist = cv2.calcHist([a_hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
    cv2.normalize(b_hist, b_hist)
    cv2.normalize(a_hist, a_hist)
    hist_corr = float(cv2.compareHist(b_hist, a_hist, cv2.HISTCMP_CORREL))

    # Edge/clutter reduction between before & after
    b_edges = float(np.mean(cv2.Canny(b_gray, 60, 160) > 0))
    a_edges = float(np.mean(cv2.Canny(a_gray, 60, 160) > 0))
    clutter_reduction = b_edges - a_edges

    # Decision logic grounded in real SSIM + change + clutter metrics
    if ssim_val >= 0.86 and visual_change < 0.14:
        verdict = "Issue still visible"
        conf = round(min(0.95, 0.65 + (ssim_val - 0.85) * 2.0), 2)
        notes = (
            f"High structural similarity (SSIM={ssim_val:.2f}) indicates minimal change between before and after images. "
            "Human inspection required."
        )
    elif visual_change >= 0.32 and (clutter_reduction > 0.01 or hist_corr < 0.85):
        verdict = "Appears resolved"
        conf = round(min(0.92, 0.60 + visual_change * 0.45), 2)
        notes = (
            f"Significant visual improvement detected (visual change={visual_change:.2f}, SSIM={ssim_val:.2f}, "
            f"edge clutter delta={clutter_reduction:+.3f}). Awaiting authority confirmation."
        )
    elif visual_change >= 0.14:
        verdict = "Partially resolved"
        conf = round(0.55 + min(0.25, visual_change * 0.4), 2)
        notes = (
            f"Moderate scene change observed (SSIM={ssim_val:.2f}, visual change={visual_change:.2f}). "
            "Site may be partially cleared or shot from a different angle."
        )
    else:
        verdict = "Unable to verify"
        conf = 0.45
        notes = f"Ambiguous visual delta (SSIM={ssim_val:.2f}). Manual verification recommended."

    return {
        "ai_verdict": verdict,
        "ai_confidence": conf,
        "visual_change_score": round(visual_change, 4),
        "ssim_score": round(ssim_val, 4),
        "ai_notes": notes,
    }

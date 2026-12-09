import io
import math
from typing import Any, Optional

import numpy as np
from PIL import Image

from app.ai.gemini_client import GeminiClient

NAMED_COLORS = {
    "black": (20, 20, 22),
    "white": (240, 240, 240),
    "grey": (128, 128, 132),
    "silver": (192, 196, 202),
    "red": (195, 42, 42),
    "blue": (42, 92, 185),
    "navy": (22, 42, 90),
    "green": (46, 135, 72),
    "yellow": (225, 195, 45),
    "orange": (225, 118, 35),
    "brown": (125, 78, 45),
    "purple": (118, 56, 165),
    "pink": (222, 115, 155),
    "gold": (205, 170, 62),
}

CATEGORIES = [
    "Mobile Phones",
    "Laptops",
    "Wallets",
    "Identity Cards",
    "Books",
    "Bags",
    "Watches",
    "Jewellery",
    "Keys",
    "Electronic Accessories",
    "Clothing",
    "Documents",
    "Other",
]


def _closest_color_name(rgb: tuple[float, float, float]) -> str:
    best_name = "black"
    best_dist = float("inf")
    for name, ref in NAMED_COLORS.items():
        dist = math.sqrt(
            (rgb[0] - ref[0]) ** 2 + (rgb[1] - ref[1]) ** 2 + (rgb[2] - ref[2]) ** 2
        )
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def _extract_cv_palette_and_shape(image_bytes: bytes) -> dict[str, Any]:
    with Image.open(io.BytesIO(image_bytes)) as img:
        w, h = img.size
        aspect = round(w / max(h, 1), 2)
        rgb = img.convert("RGB")
        # Focus on central 65% of image to avoid background dominating dominant colour
        cw0, ch0 = int(w * 0.175), int(h * 0.175)
        cw1, ch1 = int(w * 0.825), int(h * 0.825)
        center = rgb.crop((cw0, ch0, cw1, ch1)).resize((64, 64))
        arr = np.asarray(center, dtype=np.float32).reshape(-1, 3)

        # Simple k-means-like quantization into color buckets
        quant = (arr // 32).astype(int)
        keys = quant[:, 0] * 64 + quant[:, 1] * 8 + quant[:, 2]
        counts = np.bincount(keys, minlength=512)
        top_buckets = np.argsort(counts)[::-1][:3]
        detected_colors = []
        for b in top_buckets:
            if counts[b] == 0:
                continue
            mask = keys == b
            mean_rgb = tuple(float(x) for x in arr[mask].mean(axis=0))
            cname = _closest_color_name(mean_rgb)
            if cname not in detected_colors:
                detected_colors.append(cname)

        # Edge density & brightness
        gray = np.asarray(center.convert("L"), dtype=np.float32) / 255.0
        gx = np.abs(np.diff(gray, axis=1)).mean()
        gy = np.abs(np.diff(gray, axis=0)).mean()
        edge_density = float(gx + gy)
        brightness = float(gray.mean())

        if 0.85 <= aspect <= 1.18:
            shape = "compact / square profile"
        elif aspect > 1.18:
            shape = "wide / horizontal profile"
        else:
            shape = "tall / vertical profile"

        characteristics = []
        if edge_density > 0.16:
            characteristics.append("high surface detail / straps or texture")
        elif edge_density < 0.06:
            characteristics.append("smooth / minimalist surface")
        if brightness < 0.3:
            characteristics.append("dark-toned finish")
        elif brightness > 0.72:
            characteristics.append("light-toned finish")

        return {
            "dominant_colors": detected_colors or ["black"],
            "primary_color": detected_colors[0] if detected_colors else "black",
            "shape": shape,
            "dimensions": f"{w}x{h}",
            "edge_density": round(edge_density, 4),
            "distinctive_characteristics": characteristics,
        }


def analyze_item_image(
    image_bytes: bytes,
    hint_name: Optional[str] = None,
    hint_category: Optional[str] = None,
) -> dict[str, Any]:
    """
    Analyze an uploaded image using Gemini Vision when GEMINI_API_KEY is configured,
    or clearly-labelled local CV analysis in development mode.
    """
    cv_metrics = _extract_cv_palette_and_shape(image_bytes)
    gemini = GeminiClient()

    if gemini.is_available:
        prompt = (
            "Analyze this lost/found item photograph and return strict JSON with keys: "
            "object_type (string), suggested_category (one of "
            + ", ".join(CATEGORIES)
            + "), primary_color (string), secondary_colors (array of strings), "
            "brand_or_logo (string or null), shape (string), "
            "distinctive_characteristics (array of strings), visible_text_ocr (string or null), "
            "condition_notes (string). "
            f"Optional context: name='{hint_name or ''}', category='{hint_category or ''}'."
        )
        ai_result = gemini.generate_json(prompt, image_bytes=image_bytes)
        if ai_result:
            ai_result["analysis_source"] = "gemini_vision"
            ai_result["cv_metrics"] = cv_metrics
            return ai_result

    # Clearly-labelled development-mode CV analysis (never pretends to be Gemini API)
    return {
        "object_type": hint_name or "Unclassified personal belonging",
        "suggested_category": hint_category if hint_category in CATEGORIES else "Other",
        "primary_color": cv_metrics["primary_color"],
        "secondary_colors": cv_metrics["dominant_colors"][1:],
        "brand_or_logo": None,
        "shape": cv_metrics["shape"],
        "distinctive_characteristics": cv_metrics["distinctive_characteristics"],
        "visible_text_ocr": None,
        "condition_notes": "Extracted via local computer vision color & edge analyzer (dev_fallback).",
        "analysis_source": "dev_fallback",
        "cv_metrics": cv_metrics,
    }

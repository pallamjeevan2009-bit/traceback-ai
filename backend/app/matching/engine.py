import math
import re
from datetime import datetime, timezone
from typing import Any, Optional

import numpy as np
from sqlalchemy.orm import Session

from app.ai.embeddings import cosine_similarity
from app.ai.gemini_client import GeminiClient
from app.core.config import get_settings
from app.models import FoundItem, ItemEmbedding, LostItem

COMPATIBLE_CATEGORIES = {
    frozenset({"Bags", "Clothing"}),
    frozenset({"Mobile Phones", "Electronic Accessories"}),
    frozenset({"Laptops", "Electronic Accessories"}),
    frozenset({"Wallets", "Identity Cards"}),
    frozenset({"Identity Cards", "Documents"}),
    frozenset({"Watches", "Jewellery"}),
    frozenset({"Watches", "Electronic Accessories"}),
}

COLOR_SIMILARITY_GROUPS = {
    frozenset({"black", "charcoal", "dark", "grey", "gray", "navy"}),
    frozenset({"blue", "navy", "indigo", "cobalt"}),
    frozenset({"white", "silver", "cream", "beige", "grey", "gray"}),
    frozenset({"brown", "tan", "gold", "beige"}),
    frozenset({"red", "maroon", "burgundy", "pink", "orange"}),
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_category_score(cat_a: str, cat_b: str) -> float:
    a = (cat_a or "").strip()
    b = (cat_b or "").strip()
    if not a or not b:
        return 30.0
    if a.lower() == b.lower():
        return 100.0
    if frozenset({a, b}) in COMPATIBLE_CATEGORIES:
        return 65.0
    if "other" in (a.lower(), b.lower()):
        return 35.0
    return 10.0


def compute_colour_score(col_a: str, col_b: str, extra_a: list[str] | None = None, extra_b: list[str] | None = None) -> float:
    a = (col_a or "").strip().lower()
    b = (col_b or "").strip().lower()
    if not a or not b:
        return 40.0
    if a == b or a in b or b in a:
        return 100.0
    for grp in COLOR_SIMILARITY_GROUPS:
        if a in grp and b in grp:
            return 72.0
    set_a = {a} | {c.lower() for c in (extra_a or [])}
    set_b = {b} | {c.lower() for c in (extra_b or [])}
    if set_a & set_b:
        return 75.0
    return 15.0


def compute_location_score(
    loc_a: str,
    city_a: str,
    lat_a: Optional[float],
    lon_a: Optional[float],
    loc_b: str,
    city_b: str,
    lat_b: Optional[float],
    lon_b: Optional[float],
) -> float:
    if lat_a is not None and lon_a is not None and lat_b is not None and lon_b is not None:
        dist_km = haversine_km(lat_a, lon_a, lat_b, lon_b)
        if dist_km <= 0.5:
            return 100.0
        if dist_km <= 2.0:
            return 88.0
        if dist_km <= 10.0:
            return 70.0
        if dist_km <= 30.0:
            return 45.0
        return 15.0

    tokens_a = set(re.findall(r"[a-z0-9]+", f"{loc_a} {city_a}".lower()))
    tokens_b = set(re.findall(r"[a-z0-9]+", f"{loc_b} {city_b}".lower()))
    # Remove very generic stopwords
    stop = {"the", "in", "at", "near", "inside", "outside", "floor", "room", "building"}
    tokens_a -= stop
    tokens_b -= stop
    if not tokens_a or not tokens_b:
        return 40.0
    overlap = len(tokens_a & tokens_b) / max(1, len(tokens_a | tokens_b))
    city_match = 1.0 if (city_a or "").strip().lower() == (city_b or "").strip().lower() and city_a else 0.0
    score = (overlap * 75.0) + (city_match * 25.0)
    return min(100.0, round(max(15.0, score), 2))


def compute_time_score(lost_at: datetime, found_at: datetime) -> float:
    if lost_at.tzinfo is None:
        lost_at = lost_at.replace(tzinfo=timezone.utc)
    if found_at.tzinfo is None:
        found_at = found_at.replace(tzinfo=timezone.utc)
    diff_hours = (found_at - lost_at).total_seconds() / 3600.0
    # Found before lost is possible if approximate time was off slightly, penalize sharply beyond 24h
    if diff_hours < -24:
        return 15.0
    abs_hours = abs(diff_hours)
    if abs_hours <= 6:
        return 100.0
    if abs_hours <= 24:
        return 90.0
    if abs_hours <= 72:
        return 75.0
    if abs_hours <= 168:  # 1 week
        return 55.0
    if abs_hours <= 720:  # 30 days
        return 35.0
    return 15.0


def compute_feature_score(
    brand_a: Optional[str],
    brand_b: Optional[str],
    features_a: Optional[str],
    features_b: Optional[str],
    ai_a: Optional[dict[str, Any]],
    ai_b: Optional[dict[str, Any]],
) -> float:
    score = 30.0
    ba = (brand_a or "").strip().lower()
    bb = (brand_b or "").strip().lower()
    if ba and bb:
        score = 85.0 if (ba == bb or ba in bb or bb in ba) else 20.0

    tok_a = set(re.findall(r"[a-z0-9]+", f"{features_a or ''} {ba}".lower()))
    tok_b = set(re.findall(r"[a-z0-9]+", f"{features_b or ''} {bb}".lower()))
    if ai_a and ai_a.get("distinctive_characteristics"):
        tok_a |= set(re.findall(r"[a-z0-9]+", " ".join(ai_a["distinctive_characteristics"]).lower()))
    if ai_b and ai_b.get("distinctive_characteristics"):
        tok_b |= set(re.findall(r"[a-z0-9]+", " ".join(ai_b["distinctive_characteristics"]).lower()))

    if tok_a and tok_b:
        jaccard = len(tok_a & tok_b) / max(1, len(tok_a | tok_b))
        score = max(score, min(100.0, 35.0 + jaccard * 85.0))
    return round(min(100.0, score), 2)


def classify_confidence_tier(overall_score: float) -> str:
    settings = get_settings()
    if overall_score >= settings.MATCH_VERY_HIGH_THRESHOLD:
        return "Very High Match"
    if overall_score >= settings.MATCH_HIGH_THRESHOLD:
        return "High Match"
    if overall_score >= settings.MATCH_POSSIBLE_THRESHOLD:
        return "Possible Match"
    return "Low Match"


def score_candidate_pair(
    lost: LostItem,
    found: FoundItem,
    lost_emb: Optional[ItemEmbedding],
    found_emb: Optional[ItemEmbedding],
) -> dict[str, Any]:
    # 1. Image similarity (0-100)
    if lost_emb and found_emb and lost_emb.image_embedding and found_emb.image_embedding:
        image_score = round(cosine_similarity(lost_emb.image_embedding, found_emb.image_embedding) * 100.0, 2)
    else:
        # Neutral baseline when one side has no uploaded photo
        image_score = 45.0

    # 2. Text similarity (0-100)
    if lost_emb and found_emb and lost_emb.text_embedding and found_emb.text_embedding:
        text_score = round(cosine_similarity(lost_emb.text_embedding, found_emb.text_embedding) * 100.0, 2)
    else:
        text_score = 40.0

    # 3. Category (0-100)
    category_score = compute_category_score(lost.category, found.category)

    # 4. Colour (0-100)
    extra_lost_cols = (lost.ai_extracted_features or {}).get("secondary_colors") or []
    extra_found_cols = (found.ai_extracted_features or {}).get("secondary_colors") or []
    colour_score = compute_colour_score(lost.colour, found.colour, extra_lost_cols, extra_found_cols)

    # 5. Location (0-100)
    location_score = compute_location_score(
        lost.lost_location, lost.city, lost.latitude, lost.longitude,
        found.found_location, found.city, found.latitude, found.longitude,
    )

    # 6. Time (0-100)
    time_score = compute_time_score(lost.lost_at, found.found_at)

    # 7. Distinctive features (0-100) — compare against public_features + brand + AI features (never expose private_features)
    feature_score = compute_feature_score(
        lost.brand,
        found.brand,
        lost.distinctive_features,
        found.public_features or found.description,
        lost.ai_extracted_features,
        found.ai_extracted_features,
    )

    overall_score = round(
        (image_score * 0.30)
        + (text_score * 0.25)
        + (category_score * 0.10)
        + (colour_score * 0.10)
        + (location_score * 0.10)
        + (time_score * 0.05)
        + (feature_score * 0.10),
        2,
    )

    tier = classify_confidence_tier(overall_score)

    matching_attrs = []
    differences = []
    if category_score >= 65:
        matching_attrs.append(f"Compatible category ({lost.category} / {found.category})")
    else:
        differences.append(f"Category differs ({lost.category} vs {found.category})")

    if colour_score >= 70:
        matching_attrs.append(f"Matching colour ({lost.colour} / {found.colour})")
    else:
        differences.append(f"Colour differs ({lost.colour} vs {found.colour})")

    if location_score >= 70:
        matching_attrs.append(f"Close proximity ({lost.lost_location} ↔ {found.found_location})")
    else:
        differences.append(f"Location distance ({lost.lost_location} vs {found.found_location})")

    if time_score >= 75:
        matching_attrs.append("Consistent loss/found time window")
    else:
        differences.append("Wide time gap between lost and found timestamps")

    if image_score >= 70:
        matching_attrs.append(f"Strong visual embedding similarity ({image_score:.1f}%)")
    if text_score >= 65:
        matching_attrs.append(f"Semantic description alignment ({text_score:.1f}%)")

    # Optional Gemini explanation without leaking private_features
    gemini = GeminiClient()
    explanation = (
        f"Hybrid AI scoring classified this pair as '{tier}' ({overall_score:.1f}%). "
        f"Visual similarity: {image_score:.1f}%, description similarity: {text_score:.1f}%, "
        f"location proximity: {location_score:.1f}%."
    )
    if gemini.is_available and overall_score >= 50.0:
        ai_exp = gemini.generate_json(
            "Summarize in 2 concise sentences why these lost and found item reports match or differ, "
            "without inventing details. Return JSON {\"explanation\": \"...\"}.\n"
            f"Lost: {lost.item_name}, {lost.category}, {lost.colour}, {lost.lost_location}, {lost.description[:200]}\n"
            f"Found: {found.item_name}, {found.category}, {found.colour}, {found.found_location}, {found.description[:200]}\n"
            f"Scores: overall={overall_score}, image={image_score}, text={text_score}, loc={location_score}"
        )
        if ai_exp and ai_exp.get("explanation"):
            explanation = ai_exp["explanation"]

    return {
        "image_score": image_score,
        "text_score": text_score,
        "category_score": category_score,
        "colour_score": colour_score,
        "location_score": location_score,
        "time_score": time_score,
        "feature_score": feature_score,
        "overall_score": overall_score,
        "confidence_tier": tier,
        "matching_attributes": matching_attrs,
        "differences": differences,
        "ai_explanation": explanation,
    }


def fetch_vector_candidates_pgvector(
    db: Session,
    report_type: str,
    target_embedding: Optional[list[float]],
    limit: int = 25,
) -> list[str]:
    """
    When running on PostgreSQL with pgvector, retrieve top-K candidate report_ids
    ordered by cosine distance (<=>) before full 7-dimension scoring.
    """
    opposite_type = "found" if report_type == "lost" else "lost"
    if not target_embedding:
        return []
    rows = (
        db.query(ItemEmbedding.report_id)
        .filter(
            ItemEmbedding.report_type == opposite_type,
            ItemEmbedding.text_embedding.isnot(None),
        )
        .order_by(ItemEmbedding.text_embedding.cosine_distance(target_embedding))
        .limit(limit)
        .all()
    )
    return [r[0] for r in rows]


def fetch_vector_candidates_local(
    db: Session,
    report_type: str,
    target_embedding: Optional[list[float]],
    limit: int = 40,
) -> list[str]:
    """
    Vectorized NumPy BLAS cosine-similarity top-K retrieval when running on
    SQLite/local storage without pgvector.
    """
    opposite_type = "found" if report_type == "lost" else "lost"
    if not target_embedding:
        return []
    rows = (
        db.query(ItemEmbedding.report_id, ItemEmbedding.text_embedding)
        .filter(
            ItemEmbedding.report_type == opposite_type,
            ItemEmbedding.text_embedding.isnot(None),
        )
        .all()
    )
    if not rows:
        return []
    target = np.asarray(target_embedding, dtype=np.float32)
    t_norm = float(np.linalg.norm(target))
    if t_norm == 0.0:
        return [r[0] for r in rows[:limit]]
    target = target / t_norm

    matrix = np.asarray([r[1] for r in rows], dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0.0] = 1.0
    sims = (matrix / norms) @ target
    top_idx = np.argsort(sims)[::-1][:limit]
    return [rows[int(i)][0] for i in top_idx]

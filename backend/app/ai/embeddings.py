import hashlib
import io
import math
import re
from typing import Sequence
import numpy as np
from PIL import Image, ImageOps
from app.core.config import get_settings

IMAGE_EMBEDDING_DIM = 512
TEXT_EMBEDDING_DIM = 384

# Domain synonym clusters so semantically related terms share embedding subspaces
SYNONYM_GROUPS = [
    {"backpack", "rucksack", "knapsack", "bag", "schoolbag", "daypack", "satchel", "pack"},
    {"wallet", "purse", "billfold", "cardholder", "pouch", "clutch"},
    {"phone", "smartphone", "iphone", "android", "mobile", "cellphone", "handset", "galaxy", "pixel"},
    {"laptop", "notebook", "macbook", "ultrabook", "chromebook", "computer", "thinkpad"},
    {"watch", "smartwatch", "timepiece", "applewatch", "wristwatch", "chronograph"},
    {"keys", "keychain", "keyfob", "keyring", "carkey", "fob"},
    {"id", "identity", "card", "passport", "license", "badge", "studentcard"},
    {"earbuds", "airpods", "headphones", "earphones", "charger", "cable", "powerbank", "adapter"},
    {"glasses", "sunglasses", "spectacles", "eyewear"},
    {"black", "dark", "charcoal", "ebony", "obsidian", "onyx", "jet"},
    {"blue", "navy", "cobalt", "azure", "denim", "indigo", "sky"},
    {"red", "crimson", "maroon", "burgundy", "scarlet", "ruby"},
    {"brown", "tan", "leather", "camel", "chestnut", "khaki"},
    {"grey", "gray", "silver", "slate", "metallic", "graphite"},
    {"white", "cream", "ivory", "beige", "pearl"},
    {"library", "reading", "study", "hall", "campus", "university", "college"},
    {"scratch", "scuff", "dent", "crack", "worn", "mark", "sticker", "patch", "zipper", "strap"},
]

_WORD_TO_GROUP: dict[str, int] = {}
for idx, group in enumerate(SYNONYM_GROUPS):
    for word in group:
        _WORD_TO_GROUP[word] = idx


def cosine_similarity(vec_a: Sequence[float] | None, vec_b: Sequence[float] | None) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    norm_a = float(np.linalg.norm(a))
    norm_b = float(np.linalg.norm(b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    sim = float(np.dot(a, b) / (norm_a * norm_b))
    return max(0.0, min(1.0, sim))


def _l2_normalize(arr: np.ndarray) -> list[float]:
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return [round(float(x), 6) for x in arr]


def _extract_crop_features(img: Image.Image) -> np.ndarray:
    """
    Extract a lighting- & scale-tolerant 512-d visual descriptor combining:
    - 128 bins: normalized HSV color histogram (Hue 16 x Sat 4 x Val 2)
    - 128 bins: Lab-like opponent color + center-weighted HSV histogram (reduces background bias)
    - 128 bins: 4x4 spatial grid luminance + chrominance averages & variance (4x4x8)
    - 128 bins: multi-scale edge orientation & magnitude histogram (Sobel gradients)
    """
    resized = ImageOps.autocontrast(img.convert("RGB")).resize((128, 128), Image.Resampling.BILINEAR)
    hsv = np.asarray(resized.convert("HSV"), dtype=np.float32)
    rgb = np.asarray(resized, dtype=np.float32) / 255.0

    # 1. Global HSV histogram (16 x 4 x 2 = 128)
    h_bin = np.clip((hsv[:, :, 0] / 256.0 * 16).astype(int), 0, 15)
    s_bin = np.clip((hsv[:, :, 1] / 256.0 * 4).astype(int), 0, 3)
    v_bin = np.clip((hsv[:, :, 2] / 256.0 * 2).astype(int), 0, 1)
    flat_idx = h_bin * 8 + s_bin * 2 + v_bin
    hist_global = np.bincount(flat_idx.ravel(), minlength=128).astype(np.float32)
    hist_global /= (hist_global.sum() + 1e-6)

    # 2. Center crop (inner 60%) HSV histogram (128 dims) to tolerate different backgrounds
    c0, c1 = int(128 * 0.2), int(128 * 0.8)
    flat_center = flat_idx[c0:c1, c0:c1]
    hist_center = np.bincount(flat_center.ravel(), minlength=128).astype(np.float32)
    hist_center /= (hist_center.sum() + 1e-6)

    # 3. 4x4 spatial grid stats (16 cells x 8 features = 128 dims)
    spatial = []
    for r in range(4):
        for c in range(4):
            patch = rgb[r * 32:(r + 1) * 32, c * 32:(c + 1) * 32]
            means = patch.mean(axis=(0, 1))
            stds = patch.std(axis=(0, 1))
            lum = 0.299 * patch[:, :, 0] + 0.587 * patch[:, :, 1] + 0.114 * patch[:, :, 2]
            spatial.extend([
                float(means[0]), float(means[1]), float(means[2]),
                float(stds[0]), float(stds[1]), float(stds[2]),
                float(lum.mean()), float(lum.std()),
            ])
    spatial_arr = np.asarray(spatial, dtype=np.float32)

    # 4. Gradient orientation histogram across 4 quadrants (4 x 32 = 128 dims)
    gray = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    gx = np.zeros_like(gray)
    gy = np.zeros_like(gray)
    gx[:, 1:-1] = gray[:, 2:] - gray[:, :-2]
    gy[1:-1, :] = gray[2:, :] - gray[:-2, :]
    mag = np.sqrt(gx ** 2 + gy ** 2)
    ang = (np.arctan2(gy, gx) + np.pi) / (2 * np.pi)  # [0, 1]
    ang_bin = np.clip((ang * 16).astype(int), 0, 15)
    mag_bin = np.clip((mag * 4).astype(int), 0, 1)
    edge_parts = []
    for qr in range(2):
        for qc in range(2):
            sub_ang = ang_bin[qr * 64:(qr + 1) * 64, qc * 64:(qc + 1) * 64]
            sub_mag = mag_bin[qr * 64:(qr + 1) * 64, qc * 64:(qc + 1) * 64]
            sub_w = mag[qr * 64:(qr + 1) * 64, qc * 64:(qc + 1) * 64]
            idx = (sub_ang * 2 + sub_mag).ravel()
            h = np.bincount(idx, weights=sub_w.ravel(), minlength=32).astype(np.float32)
            h /= (h.sum() + 1e-6)
            edge_parts.append(h)
    edge_arr = np.concatenate(edge_parts)

    return np.concatenate([hist_global, hist_center, spatial_arr, edge_arr])


def generate_image_embedding(image_bytes: bytes) -> list[float]:
    """
    Generate a 512-dimensional normalized image embedding.
    Pools original and horizontally flipped views for viewpoint invariance.
    """
    settings = get_settings()
    if settings.ENABLE_LOCAL_CLIP:
        try:
            # Optional hook for open_clip / sentence-transformers CLIP if installed
            import open_clip  # type: ignore
            import torch  # type: ignore

            model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
            with Image.open(io.BytesIO(image_bytes)) as img:
                tensor = preprocess(img.convert("RGB")).unsqueeze(0)
            with torch.no_grad():
                emb = model.encode_image(tensor).squeeze(0).numpy()
            return _l2_normalize(emb[:IMAGE_EMBEDDING_DIM])
        except Exception:
            pass

    with Image.open(io.BytesIO(image_bytes)) as img:
        feat_orig = _extract_crop_features(img)
        feat_flip = _extract_crop_features(ImageOps.mirror(img))
        combined = 0.7 * feat_orig + 0.3 * feat_flip
        return _l2_normalize(combined)


def generate_text_embedding(text: str) -> list[float]:
    """
    Generate a 384-dimensional semantic text embedding combining:
    - Domain synonym cluster activation (first 64 dims)
    - Signed feature-hashed unigrams & bigrams (dims 64..256)
    - Character 3-gram hashing for typo/brand/model tolerance (dims 256..384)
    """
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (text or "").lower())
    tokens = [t for t in cleaned.split() if len(t) > 1]

    vec = np.zeros(TEXT_EMBEDDING_DIM, dtype=np.float32)
    if not tokens:
        return vec.tolist()

    # 1. Synonym semantic cluster subspace (0..63)
    for tok in tokens:
        if tok in _WORD_TO_GROUP:
            grp_idx = _WORD_TO_GROUP[tok]
            vec[grp_idx % 64] += 2.2

    # 2. Word unigrams & bigrams (64..255)
    ngrams = list(tokens) + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
    for gram in ngrams:
        digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
        bucket = 64 + (int.from_bytes(digest[:4], "little") % 192)
        sign = 1.0 if (digest[4] % 2 == 0) else -1.0
        weight = 1.5 if "_" in gram else 1.0
        vec[bucket] += sign * weight

    # 3. Character 3-grams (256..383)
    compact = " ".join(tokens)
    for i in range(max(0, len(compact) - 2)):
        tri = compact[i : i + 3]
        digest = hashlib.blake2b(tri.encode("utf-8"), digest_size=4).digest()
        bucket = 256 + (int.from_bytes(digest, "little") % 128)
        vec[bucket] += 0.35

    return _l2_normalize(vec)

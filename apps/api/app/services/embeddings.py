from __future__ import annotations

import hashlib
import math
import re

EMBED_DIM = 64

_SYNONYMS: dict[str, list[str]] = {
    "ai": ["artificial", "intelligence", "agent", "llm", "automation", "gpt", "claude", "model"],
    "creator": ["youtube", "tiktok", "video", "channel", "audience", "edit", "hook", "viral"],
    "money": ["brand", "deal", "sponsor", "revenue", "income", "pricing", "gst", "monetize"],
    "tech": ["app", "software", "workflow", "coding", "gadget", "camera", "gear", "setup"],
    "growth": ["views", "retention", "algorithm", "thumbnail", "script", "storytelling"],
}


def embed_text(text: str) -> list[float]:
    """Deterministic lightweight semantic embedding (no LLM token cost)."""
    vec = [0.0] * EMBED_DIM
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not tokens:
        return vec

    expanded: list[str] = []
    for tok in tokens:
        expanded.append(tok)
        for root, group in _SYNONYMS.items():
            if tok == root or tok in group:
                expanded.append(root)
                expanded.extend(group[:3])

    for i, tok in enumerate(expanded):
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx1 = int.from_bytes(digest[0:2], "big") % EMBED_DIM
        idx2 = int.from_bytes(digest[2:4], "big") % EMBED_DIM
        sign1 = 1.0 if digest[4] % 2 == 0 else -1.0
        sign2 = 1.0 if digest[5] % 2 == 0 else -1.0
        weight = 1.0 if i < len(tokens) else 0.45
        vec[idx1] += sign1 * weight
        vec[idx2] += sign2 * weight * 0.7

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))

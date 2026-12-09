"""Arena Elo logistic normalization onto the Beta-IRT [0.001, 0.999] response scale."""

from __future__ import annotations

import logging
import math

import numpy as np

logger = logging.getLogger(__name__)

_MIN_DISPERSION = 1e-6
_CLIP_LO = 0.001
_CLIP_HI = 0.999


def calibrate_arena_item(elos: dict[str, float]) -> tuple[float, float] | None:
    """Estimate (mu, sigma) for an Arena Elo item, returning None if singleton or tied."""
    values = [float(v) for v in elos.values() if math.isfinite(float(v))]
    if len(values) < 2:
        logger.warning("Omitting singleton/empty Arena item (%d valid ratings)", len(values))
        return None
    arr = np.asarray(values, dtype=float)
    mu = float(np.mean(arr))
    sigma = float(np.std(arr, ddof=0))
    if not math.isfinite(sigma) or sigma <= _MIN_DISPERSION:
        logger.warning("Omitting zero-dispersion Arena item (sigma=%.3e <= %.1e)", sigma, _MIN_DISPERSION)
        return None
    return mu, sigma


def transform_elo(elo: float, mu: float, sigma: float) -> float:
    """Transform an Elo rating via sigmoid((elo - mu) / sigma) clipped to [0.001, 0.999]."""
    if not math.isfinite(sigma) or sigma <= _MIN_DISPERSION:
        raise ValueError(f"Arena item sigma must exceed {_MIN_DISPERSION}, got {sigma!r}")
    z = (float(elo) - float(mu)) / float(sigma)
    if z >= 0.0:
        p = 1.0 / (1.0 + math.exp(-z))
    else:
        ez = math.exp(z)
        p = ez / (1.0 + ez)
    return min(_CLIP_HI, max(_CLIP_LO, p))

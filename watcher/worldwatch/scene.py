from datetime import datetime, timezone

import numpy as np
from astral import Observer
from astral.sun import elevation
from PIL import Image


def sun_elevation(lat: float, lon: float, when: datetime | None = None) -> float:
    when = when or datetime.now(timezone.utc)
    return float(elevation(Observer(latitude=lat, longitude=lon), when))


def is_morning(lon: float, when: datetime | None = None) -> bool:
    when = when or datetime.now(timezone.utc)
    solar_hour = (when.hour + when.minute / 60 + lon / 15) % 24
    return solar_hour < 12


def thumb_small(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("L").resize((64, 36)), dtype=np.float32)


def frame_change(prev: np.ndarray | None, cur: np.ndarray) -> float:
    if prev is None:
        return 1.0
    return float(np.mean(np.abs(prev - cur)) / 255.0)


def sky_glow_score(img: Image.Image) -> float:
    """How vividly warm the upper part of the frame is (0..1).

    Sunsets and sunrises light up the sky in saturated oranges, reds, pinks and
    purples; dull or grey skies score near zero.
    """
    small = img.resize((160, 90))
    top = small.crop((0, 0, 160, 45))
    hsv = np.asarray(top.convert("HSV"), dtype=np.float32) / 255.0
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    warm = ((h < 0.12) | (h > 0.80)) & (s > 0.35) & (v > 0.25)
    return float(np.mean(warm) * np.clip(np.mean(s[warm]) if warm.any() else 0, 0, 1) * 2)


def brightness(img: Image.Image) -> float:
    return float(np.asarray(img.convert("L").resize((64, 36)), dtype=np.float32).mean() / 255.0)

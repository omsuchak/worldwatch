"""Optional Windy Webcams API source (https://api.windy.com/webcams).

Only active when WINDY_API_KEY is set. Image URLs on the free tier carry a token
that expires after 10 minutes, so URLs are refreshed before every cycle.
"""
import logging
import os

import httpx

from .cams import Cam

log = logging.getLogger(__name__)

API = "https://api.windy.com/webcams/api/v3/webcams"
WINDY_API_KEY = os.environ.get("WINDY_API_KEY", "").strip()
# Scenic categories only: no traffic, city or square cams that mostly show people and cars.
WINDY_CATEGORIES = os.environ.get("WINDY_CATEGORIES", "beach,mountain,lake,forest,coast")
WINDY_COUNTRIES = os.environ.get("WINDY_COUNTRIES", "")
WINDY_LIMIT = int(os.environ.get("WINDY_LIMIT", "25"))

KIND_FOR_CATEGORY = {"beach": "beach", "coast": "beach", "mountain": "mountain", "lake": "lake",
                     "forest": "forest", "river": "river", "volcano": "volcano"}


def enabled() -> bool:
    return bool(WINDY_API_KEY)


def _get(params: dict) -> list[dict]:
    r = httpx.get(API, params=params, headers={"x-windy-api-key": WINDY_API_KEY}, timeout=30)
    r.raise_for_status()
    return r.json().get("webcams", [])


def _preview(w: dict) -> str | None:
    cur = (w.get("images") or {}).get("current") or {}
    return cur.get("preview") or cur.get("thumbnail") or cur.get("icon")


def discover() -> list[Cam]:
    if not enabled():
        return []
    params = {"limit": min(WINDY_LIMIT, 50), "include": "categories,images,location,urls",
              "categories": WINDY_CATEGORIES, "categoryOperation": "or", "lang": "en"}
    if WINDY_COUNTRIES:
        params["countries"] = WINDY_COUNTRIES
    try:
        webcams = _get(params)
    except Exception as e:  # noqa: BLE001
        log.warning("Windy discovery failed: %s", e)
        return []
    cams = []
    for w in webcams:
        loc = w.get("location") or {}
        if loc.get("latitude") is None or w.get("status", "active") != "active":
            continue
        cats = [c.get("id") for c in (w.get("categories") or []) if isinstance(c, dict)]
        kind = next((KIND_FOR_CATEGORY[c] for c in cats if c in KIND_FOR_CATEGORY), "mountain")
        place = ", ".join(p for p in (loc.get("city"), loc.get("region")) if p) or loc.get("country", "")
        cams.append(Cam(
            id=f"windy-{w['webcamId']}", name=w.get("title", "Windy webcam"), source="windy", kind=kind,
            place=place, country=(loc.get("country_code") or "").upper(), lat=float(loc["latitude"]),
            lon=float(loc["longitude"]), url=_preview(w),
            link=(w.get("urls") or {}).get("detail") or f"https://www.windy.com/webcams/{w['webcamId']}",
        ))
    log.info("Windy: discovered %d webcams", len(cams))
    return cams


def refresh_urls(cams: list[Cam]) -> None:
    windy_cams = [c for c in cams if c.source == "windy"]
    for i in range(0, len(windy_cams), 50):
        batch = windy_cams[i:i + 50]
        ids = ",".join(c.id.removeprefix("windy-") for c in batch)
        try:
            fresh = {f"windy-{w['webcamId']}": _preview(w) for w in
                     _get({"webcamIds": ids, "include": "images", "limit": 50})}
        except Exception as e:  # noqa: BLE001
            log.warning("Windy refresh failed: %s", e)
            continue
        for c in batch:
            c.url = fresh.get(c.id) or c.url

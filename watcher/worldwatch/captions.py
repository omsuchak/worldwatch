import base64
import io
import json
import logging
import os
import random
import re

import httpx
from PIL import Image

log = logging.getLogger(__name__)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

KIND_PHRASES = {
    "feeder": "the feeder",
    "nest": "the nest",
    "den": "the den",
    "forest": "the forest clearing",
    "waterhole": "the waterhole",
    "underwater": "the underwater camera",
    "river": "the river",
    "railway": "the line",
    "mountain": "the mountain",
    "beach": "the coast",
    "lake": "the lake",
    "volcano": "the crater",
}

TEMPLATES = {
    "birds": ["A {label} visited {spot} at {cam}.", "A {label} dropped by {spot} in {place}.",
              "Spotted: a {label} at {cam}, {place}."],
    "wildlife": ["A {label} appeared at {cam} in {place}.", "Wildlife moment: a {label} near {spot}, {place}.",
                 "A {label} wandered into view at {cam}."],
    "animals": ["A {label} showed up at {cam}, {place}."],
    "transport": ["A train passed through {place}.", "A train rolled past the {cam} camera in {place}."],
    "weather": ["The weather changed at {cam}: {label}.", "{place}: {label}."],
    "sky": ["A {label} lit up the sky over {place}.", "{cam} caught a {label} over {spot}."],
    "nature": ["{cam} is showing {label} right now.", "{label} visible at {place}."],
}


def template_caption(event_type: str, label: str, cam) -> str:
    t = random.choice(TEMPLATES.get(event_type, ["{label} at {cam}, {place}."]))
    text = t.format(label=label, cam=cam.name, place=cam.place, spot=KIND_PHRASES.get(cam.kind, "the camera"))
    text = re.sub(r"\b([Aa]) ([aeiouAEIOU])", lambda m: f"{m.group(1)}n {m.group(2)}", text)
    return text[0].upper() + text[1:]


def gemini_caption(img: Image.Image, event_type: str, label: str, cam) -> str | None:
    """Optional richer caption from Gemini's free tier. Returns None on any failure."""
    if not GEMINI_API_KEY:
        return None
    buf = io.BytesIO()
    img.convert("RGB").resize((512, int(512 * img.height / img.width))).save(buf, "JPEG", quality=80)
    prompt = (
        f"This frame is from a public webcam ('{cam.name}', {cam.place}). A detector flagged: {event_type} - {label}. "
        "Write one short, warm, factual sentence (max 25 words) describing the event for a live feed of interesting "
        "things happening around the world. Never describe, identify or speculate about people, faces, vehicles or "
        "licence plates. If the detection looks wrong, reply with exactly: SKIP. "
        'Reply as JSON: {"caption": "..."}'
    )
    body = {
        "contents": [{"parts": [
            {"text": prompt},
            {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}},
        ]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }
    try:
        r = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
            headers={"x-goog-api-key": GEMINI_API_KEY},
            json=body,
            timeout=30,
        )
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        caption = json.loads(text).get("caption", "").strip()
        return caption or None
    except Exception as e:  # noqa: BLE001
        log.warning("gemini caption failed: %s", e)
        return None


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def make_caption(img: Image.Image, event_type: str, label: str, cam, also: list[str] | None = None) -> str | None:
    """Returns a caption, or None if the optional LLM judged the detection to be wrong."""
    full_label = _join([label] + list(also or [])) if also else label
    rich = gemini_caption(img, event_type, full_label, cam)
    if rich == "SKIP":
        return None
    if rich:
        return rich
    text = template_caption(event_type, label, cam)
    if also:
        text += f" Also spotted: {_join(list(also))}."
    return text

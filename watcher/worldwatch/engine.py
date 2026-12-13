import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np
from PIL import Image

from . import db, privacy, scene, windy
from .cams import Cam
from .captions import make_caption
from .config import INTERVAL_SECONDS, THUMB_DIR, THUMB_WIDTH
from .detect import Detector
from .sources import fetch_all

log = logging.getLogger(__name__)

# Minimum gap between two events of the same label on the same camera.
COOLDOWN = {"birds": 20 * 60, "wildlife": 30 * 60, "animals": 60 * 60, "transport": 10 * 60,
            "weather": 90 * 60, "sky": 6 * 3600, "nature": 6 * 3600}
MIN_CHANGE = 0.012
SUNSET_SUN_RANGE = (-5.0, 7.0)
SUNSET_GLOW = 0.18
SCENIC_KINDS = {"mountain", "beach", "lake", "river", "volcano", "railway"}


@dataclass
class CamState:
    prev_small: np.ndarray | None = None
    present: set[str] = field(default_factory=set)
    weather_history: list[str] = field(default_factory=list)
    weather_state: str | None = None
    last_fired: dict[str, float] = field(default_factory=dict)
    sky_fired_day: dict[str, str] = field(default_factory=dict)


class Engine:
    def __init__(self, cams: list[Cam], listeners=None):
        self.cams = cams
        self.detector = Detector()
        self.state: dict[str, CamState] = {c.id: CamState() for c in cams}
        self.listeners = listeners or []
        self._restore_cooldowns()

    def _restore_cooldowns(self):
        """Avoid re-announcing what was already announced before a restart."""
        for e in db.recent_events():
            st = self.state.get(e["cam_id"])
            if st is None:
                continue
            fired = datetime.fromisoformat(e["ts"]).timestamp()
            details = e["details"]
            if e["type"] == "weather":
                labels = [details.get("to", e["label"])]
            else:
                labels = [e["label"], *details.get("also", [])]
            for label in labels:
                st.last_fired[f"{e['type']}:{label}"] = fired
            if e["type"] == "sky":
                st.sky_fired_day[e["label"].split()[-1]] = e["ts"][:10]

    def _cooldown_ok(self, st: CamState, etype: str, label: str, now: float) -> bool:
        key = f"{etype}:{label}"
        if now - st.last_fired.get(key, 0) < COOLDOWN.get(etype, 1800):
            return False
        st.last_fired[key] = now
        return True

    def _save_thumb(self, img: Image.Image, objects: list[dict]) -> str:
        safe = privacy.blur_sensitive(img, objects)
        h = int(THUMB_WIDTH * safe.height / safe.width)
        name = f"{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:12]}.jpg"
        safe.resize((THUMB_WIDTH, h)).save(THUMB_DIR / name, "JPEG", quality=82)
        return name

    def _emit(self, cam: Cam, img: Image.Image, objects: list[dict], etype: str, label: str, conf: float,
              details: dict) -> dict | None:
        caption = make_caption(privacy.blur_sensitive(img, objects), etype, label, cam, details.get("also"))
        if caption is None:
            return None
        event = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "cam_id": cam.id, "cam_name": cam.name, "type": etype, "label": label, "caption": caption,
            "confidence": round(float(conf), 3), "place": cam.place, "country": cam.country.upper(),
            "lat": cam.lat, "lon": cam.lon, "thumb": self._save_thumb(img, objects), "page_url": cam.page_url,
            "details": details,
        }
        event["id"] = db.insert_event(event)
        log.info("EVENT %s | %s | %s (%.2f)", cam.id, etype, label, conf)
        for fn in self.listeners:
            fn(event)
        return event

    def process(self, cam: Cam, img: Image.Image | None) -> list[dict]:
        now_ts = datetime.now(timezone.utc)
        now = time.time()
        st = self.state[cam.id]
        sun = scene.sun_elevation(cam.lat, cam.lon, now_ts)
        if img is None:
            db.upsert_status(cam.id, now_ts.isoformat(timespec="seconds"), False, st.weather_state, sun)
            return []

        small = scene.thumb_small(img)
        change = scene.frame_change(st.prev_small, small)
        st.prev_small = small
        log.debug("%s change=%.4f", cam.id, change)
        weather_pending = sun > 3 and bool(st.weather_history) and st.weather_history[-1] != st.weather_state
        if change < MIN_CHANGE and st.present is not None and st.weather_state is not None and not weather_pending:
            db.upsert_status(cam.id, now_ts.isoformat(timespec="seconds"), True, st.weather_state, sun)
            return []

        res = self.detector.analyze(img, outdoor=cam.outdoor, underwater=cam.kind == "underwater")
        objects = res["objects"]
        events: list[dict] = []
        if privacy.is_too_personal(objects):
            log.info("skip %s: frame dominated by people", cam.id)
            db.upsert_status(cam.id, now_ts.isoformat(timespec="seconds"), True, st.weather_state, sun)
            return []

        # Subjects (animals, trains): fire when something appears that wasn't there in the last frame.
        # New subjects of the same type in one frame are grouped into a single card.
        current: dict[str, dict] = {}
        for s in res["subjects"]:
            if s["label"] not in current or s["conf"] > current[s["label"]]["conf"]:
                current[s["label"]] = s
        new_by_type: dict[str, list[dict]] = {}
        for label, s in current.items():
            if label not in st.present and self._cooldown_ok(st, s["type"], label, now):
                new_by_type.setdefault(s["type"], []).append(s)
        for etype, subs in new_by_type.items():
            subs.sort(key=lambda x: -x["conf"])
            top = subs[0]
            e = self._emit(cam, img, objects, etype, top["label"], top["conf"],
                           {"box": top["box"], "also": [x["label"] for x in subs[1:]],
                            "boxes": [x["box"] for x in subs if x["box"]]})
            if e:
                events.append(e)
        st.present = set(current)

        daylight = sun > 3
        # Weather: a change that holds for two consecutive frames, judged only in daylight.
        if res["weather"] and daylight:
            w = res["weather"]["label"] if res["weather"]["conf"] > 0.45 else None
            st.weather_history = (st.weather_history + [w])[-2:]
            if len(st.weather_history) == 2 and st.weather_history[0] == st.weather_history[1] and w:
                if st.weather_state and w != st.weather_state and w in ("fog", "snow", "rain", "storm", "clear"):
                    label = {"fog": "fog rolled in", "snow": "it started snowing", "rain": "rain arrived",
                             "storm": "storm clouds gathered", "clear": "the sky cleared"}[w]
                    if self._cooldown_ok(st, "weather", w, now):
                        e = self._emit(cam, img, objects, "weather", label, res["weather"]["conf"],
                                       {"from": st.weather_state, "to": w})
                        if e:
                            events.append(e)
                st.weather_state = w

        # Sunsets / sunrises: sun near the horizon and a vividly glowing sky.
        if cam.kind in SCENIC_KINDS and SUNSET_SUN_RANGE[0] <= sun <= SUNSET_SUN_RANGE[1]:
            glow = scene.sky_glow_score(img)
            clip_sunset = next((x["conf"] for x in res["special"] if x["label"] == "sunset"), 0.0)
            if glow >= SUNSET_GLOW or (glow >= SUNSET_GLOW / 2 and clip_sunset > 0.6):
                kind = "sunrise" if scene.is_morning(cam.lon, now_ts) else "sunset"
                day = now_ts.strftime("%Y-%m-%d")
                if st.sky_fired_day.get(kind) != day:
                    st.sky_fired_day[kind] = day
                    label = f"spectacular {kind}" if glow > SUNSET_GLOW * 1.8 else kind
                    e = self._emit(cam, img, objects, "sky", label, min(1.0, glow * 2 + clip_sunset * 0.3),
                                   {"glow": round(glow, 3), "sun_elevation": round(sun, 1)})
                    if e:
                        events.append(e)

        for sp in res["special"]:
            if sp["label"] == "sunset" or cam.kind not in SCENIC_KINDS:
                continue
            if sp["label"] == "aurora" and sun > -6:
                continue
            if sp["label"] == "lava glow" and cam.kind != "volcano":
                continue
            if self._cooldown_ok(st, sp["type"], sp["label"], now):
                e = self._emit(cam, img, objects, sp["type"], sp["label"], sp["conf"], {})
                if e:
                    events.append(e)

        db.upsert_status(cam.id, now_ts.isoformat(timespec="seconds"), True, st.weather_state, sun)
        return events

    async def cycle(self) -> int:
        t0 = time.time()
        if windy.enabled():
            await asyncio.to_thread(windy.refresh_urls, self.cams)
        frames = await fetch_all(self.cams)
        n = 0
        for cam in self.cams:
            try:
                n += len(await asyncio.to_thread(self.process, cam, frames.get(cam.id)))
            except Exception:  # noqa: BLE001
                log.exception("processing failed for %s", cam.id)
        online = sum(1 for f in frames.values() if f is not None)
        log.info("cycle done: %d/%d cams online, %d events, %.1fs", online, len(self.cams), n, time.time() - t0)
        return n

    async def run_forever(self, interval: int = INTERVAL_SECONDS):
        while True:
            start = time.time()
            try:
                await self.cycle()
            except Exception:  # noqa: BLE001
                log.exception("cycle failed")
            await asyncio.sleep(max(5, interval - (time.time() - start)))

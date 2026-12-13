import asyncio
import io
import logging
import time
from typing import Optional

import httpx
import numpy as np
from PIL import Image

from .cams import Cam
from .config import USER_AGENT

log = logging.getLogger(__name__)


def candidate_urls(cam: Cam) -> list[str]:
    if cam.source == "youtube":
        # YouTube refreshes the thumbnail of a live stream every few minutes,
        # which gives a keyless, rate-friendly snapshot of the stream.
        base = f"https://i.ytimg.com/vi/{cam.video_id}"
        return [f"{base}/maxresdefault_live.jpg", f"{base}/hqdefault_live.jpg"]
    if cam.source == "fotowebcam":
        return [f"https://www.foto-webcam.eu/webcam/{cam.cam}/current/1200.jpg"]
    if cam.source in ("jpeg", "windy") and cam.url:
        return [cam.url]
    return []


def trim_letterbox(img: Image.Image, thresh: int = 18) -> Image.Image:
    a = np.asarray(img.convert("L"), dtype=np.float32)
    rows = np.where(a.mean(axis=1) > thresh)[0]
    cols = np.where(a.mean(axis=0) > thresh)[0]
    if len(rows) < a.shape[0] * 0.3 or len(cols) < a.shape[1] * 0.3:
        return img
    return img.crop((cols[0], rows[0], cols[-1] + 1, rows[-1] + 1))


MAX_IMAGE_BYTES = 10 * 1024 * 1024


async def _get_image_bytes(client: httpx.AsyncClient, url: httpx.URL) -> Optional[bytes]:
    async with client.stream("GET", url) as r:
        if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image"):
            return None
        buf = bytearray()
        async for chunk in r.aiter_bytes():
            buf += chunk
            if len(buf) > MAX_IMAGE_BYTES:
                return None
        return bytes(buf)


async def fetch_frame(client: httpx.AsyncClient, cam: Cam) -> Optional[Image.Image]:
    for url in candidate_urls(cam):
        try:
            busted = httpx.URL(url).copy_merge_params({"t": int(time.time())})
            data = await _get_image_bytes(client, busted)
            if data is None:
                continue
            img = Image.open(io.BytesIO(data)).convert("RGB")
            if img.width < 200:
                continue
            return trim_letterbox(img)
        except Exception as e:  # noqa: BLE001
            log.debug("fetch failed for %s (%s): %s", cam.id, url, e)
    return None


async def fetch_all(cams: list[Cam], concurrency: int = 8) -> dict[str, Optional[Image.Image]]:
    sem = asyncio.Semaphore(concurrency)
    headers = {"User-Agent": USER_AGENT}
    async with httpx.AsyncClient(timeout=20, headers=headers, follow_redirects=True) as client:

        async def one(cam: Cam):
            async with sem:
                return cam.id, await fetch_frame(client, cam)

        return dict(await asyncio.gather(*(one(c) for c in cams)))

import json
from dataclasses import dataclass
from typing import Optional

from .config import CAMS_PATH


@dataclass
class Cam:
    id: str
    name: str
    source: str
    kind: str
    place: str
    country: str
    lat: float
    lon: float
    video_id: Optional[str] = None
    url: Optional[str] = None
    cam: Optional[str] = None
    link: Optional[str] = None

    @property
    def page_url(self) -> str:
        if self.link:
            return self.link
        if self.source == "youtube":
            return f"https://www.youtube.com/watch?v={self.video_id}"
        if self.source == "fotowebcam":
            return f"https://www.foto-webcam.eu/webcam/{self.cam}/"
        return self.url or ""

    @property
    def outdoor(self) -> bool:
        return self.kind not in ("underwater",)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.kind,
            "place": self.place,
            "country": self.country,
            "lat": self.lat,
            "lon": self.lon,
            "source": self.source,
            "page_url": self.page_url,
        }


def load_cams() -> list[Cam]:
    from . import windy

    with open(CAMS_PATH) as f:
        cams = [Cam(**c) for c in json.load(f)]
    return cams + windy.discover()

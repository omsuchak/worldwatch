import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("WW_DATA_DIR", ROOT / "data"))
THUMB_DIR = DATA_DIR / "thumbs"
DB_PATH = DATA_DIR / "worldwatch.sqlite"
WEB_DIR = Path(os.environ.get("WW_WEB_DIR", ROOT.parent / "web" / "out"))
CAMS_PATH = Path(os.environ.get("WW_CAMS", ROOT / "cams.json"))

INTERVAL_SECONDS = int(os.environ.get("WW_INTERVAL", "300"))
YOLO_MODEL = os.environ.get("WW_YOLO_MODEL", "yolov8s.pt")
CLIP_MODEL = os.environ.get("WW_CLIP_MODEL", "ViT-B-32")
CLIP_PRETRAINED = os.environ.get("WW_CLIP_PRETRAINED", "laion2b_s34b_b79k")
THUMB_WIDTH = 640
USER_AGENT = "Worldwatch/0.1 (+https://github.com/omsuchak/worldwatch)"

DATA_DIR.mkdir(parents=True, exist_ok=True)
THUMB_DIR.mkdir(parents=True, exist_ok=True)

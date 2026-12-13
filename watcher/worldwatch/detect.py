import logging
import threading

import numpy as np
import open_clip
import torch
from PIL import Image
from ultralytics import YOLO

from .config import CLIP_MODEL, CLIP_PRETRAINED, YOLO_MODEL

log = logging.getLogger(__name__)

ANIMAL_CLASSES = {"bird", "cat", "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe"}
TRANSPORT_CLASSES = {"train"}

BIRDS = [
    "northern cardinal", "blue jay", "pileated woodpecker", "downy woodpecker", "red-bellied woodpecker",
    "black-capped chickadee", "tufted titmouse", "american goldfinch", "house finch", "mourning dove",
    "white-breasted nuthatch", "dark-eyed junco", "european robin", "great tit", "blue tit",
    "great spotted woodpecker", "eurasian jay", "hummingbird", "toucan", "tanager", "motmot",
    "hornbill", "hoopoe", "bald eagle", "golden eagle", "black eagle", "philippine eagle", "osprey",
    "owl", "hawk", "heron", "crow", "seagull", "pelican", "duck", "parrot", "sparrow",
]
MAMMALS = [
    "red fox", "gray wolf", "white-tailed deer", "red deer", "roe deer", "moose", "elk", "black bear",
    "brown bear", "raccoon", "squirrel", "rabbit", "wild boar", "badger", "coyote", "bobcat", "lynx",
    "elephant", "giraffe", "zebra", "buffalo", "antelope", "warthog", "hyena", "leopard", "lion",
    "domestic cat", "domestic dog", "horse", "cow", "sheep", "manatee", "seal", "otter",
]
UNDERWATER = ["manatee", "fish", "school of fish", "sea turtle", "stingray", "shark", "octopus", "eel"]
EMPTY_UNDERWATER = ["empty clear water", "empty sandy sea floor", "empty coral reef", "murky empty water"]

WEATHER = {
    "clear": "a clear sunny sky",
    "cloudy": "an overcast cloudy grey sky",
    "fog": "a landscape covered in thick fog",
    "snow": "heavy snowfall",
    "rain": "rain falling, wet weather",
    "storm": "dark storm clouds",
}
SPECIAL = {
    "rainbow": ("sky", "a rainbow in the sky"),
    "lightning": ("weather", "a lightning bolt in the sky"),
    "aurora": ("sky", "green northern lights aurora in the night sky"),
    "lava glow": ("nature", "glowing red lava from a volcano"),
    "sunset": ("sky", "a spectacular colorful sunset sky"),
}
SPECIAL_NEGATIVES = ["an ordinary daytime landscape", "a dark night scene", "a dull grey sky", "a snowy mountain"]


class Detector:
    def __init__(self):
        log.info("loading YOLO %s", YOLO_MODEL)
        self.yolo = YOLO(YOLO_MODEL)
        log.info("loading CLIP %s/%s", CLIP_MODEL, CLIP_PRETRAINED)
        self.clip, _, self.preprocess = open_clip.create_model_and_transforms(CLIP_MODEL, pretrained=CLIP_PRETRAINED)
        self.clip.eval()
        self.tokenizer = open_clip.get_tokenizer(CLIP_MODEL)
        self._lock = threading.Lock()
        self._text_cache: dict[tuple, torch.Tensor] = {}

    def _text(self, prompts: tuple[str, ...]) -> torch.Tensor:
        if prompts not in self._text_cache:
            with torch.no_grad():
                t = self.clip.encode_text(self.tokenizer(list(prompts)))
                self._text_cache[prompts] = t / t.norm(dim=-1, keepdim=True)
        return self._text_cache[prompts]

    def _image(self, img: Image.Image) -> torch.Tensor:
        with torch.no_grad():
            e = self.clip.encode_image(self.preprocess(img).unsqueeze(0))
            return e / e.norm(dim=-1, keepdim=True)

    def zero_shot(self, img_emb: torch.Tensor, prompts: list[str]) -> np.ndarray:
        t = self._text(tuple(prompts))
        return (100 * img_emb @ t.T).softmax(-1)[0].numpy()

    def objects(self, img: Image.Image, conf: float = 0.3) -> list[dict]:
        r = self.yolo(img, verbose=False, conf=conf)[0]
        out = []
        for box, c, p in zip(r.boxes.xyxyn.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist()):
            x1, y1, x2, y2 = box
            out.append({"label": r.names[int(c)], "conf": float(p), "box": [x1, y1, x2, y2],
                        "area": (x2 - x1) * (y2 - y1)})
        return out

    def species(self, img: Image.Image, obj: dict) -> tuple[str, float]:
        w, h = img.size
        x1, y1, x2, y2 = obj["box"]
        pad = 0.1
        crop = img.crop((max(0, (x1 - pad) * w), max(0, (y1 - pad) * h), min(w, (x2 + pad) * w), min(h, (y2 + pad) * h)))
        names = BIRDS if obj["label"] == "bird" else MAMMALS
        prompts = [f"a webcam photo of a {n}" for n in names]
        probs = self.zero_shot(self._image(crop), prompts)
        i = int(probs.argmax())
        return names[i], float(probs[i])

    def analyze(self, img: Image.Image, outdoor: bool, underwater: bool) -> dict:
        with self._lock:
            objs = self.objects(img)
            emb = self._image(img)
            result: dict = {"objects": objs, "subjects": [], "weather": None, "special": []}

            for o in objs:
                if o["label"] in ANIMAL_CLASSES and o["conf"] >= 0.35 and o["area"] > 0.002:
                    name, p = self.species(img, o)
                    group = "birds" if o["label"] == "bird" else "wildlife"
                    if name in ("domestic cat", "domestic dog", "horse", "cow", "sheep"):
                        group = "animals"
                    result["subjects"].append({"type": group, "label": name, "conf": o["conf"] * 0.5 + p * 0.5,
                                               "box": o["box"]})
                elif o["label"] in TRANSPORT_CLASSES and o["conf"] >= 0.4:
                    result["subjects"].append({"type": "transport", "label": "train", "conf": o["conf"], "box": o["box"]})

            if underwater and not result["subjects"]:
                prompts = [f"an underwater webcam photo of a {n}" for n in UNDERWATER] + \
                          [f"an underwater webcam photo of {n}" for n in EMPTY_UNDERWATER]
                probs = self.zero_shot(emb, prompts)
                i = int(probs.argmax())
                if i < len(UNDERWATER) and probs[i] > 0.55:
                    result["subjects"].append({"type": "wildlife", "label": UNDERWATER[i], "conf": float(probs[i]),
                                               "box": None})

            if outdoor:
                keys = list(WEATHER)
                probs = self.zero_shot(emb, [f"a webcam photo of {WEATHER[k]}" for k in keys])
                i = int(probs.argmax())
                result["weather"] = {"label": keys[i], "conf": float(probs[i])}

                skeys = list(SPECIAL)
                prompts = [f"a webcam photo of {SPECIAL[k][1]}" for k in skeys] + \
                          [f"a webcam photo of {n}" for n in SPECIAL_NEGATIVES]
                probs = self.zero_shot(emb, prompts)
                for j, k in enumerate(skeys):
                    if probs[j] > 0.7:
                        result["special"].append({"type": SPECIAL[k][0], "label": k, "conf": float(probs[j])})
            return result

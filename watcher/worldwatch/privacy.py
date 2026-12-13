from PIL import Image, ImageFilter

# Classes that could identify a person (bodies, faces, licence plates) are
# blurred in anything we store, and are never the subject of an event.
SENSITIVE_CLASSES = {"person", "car", "truck", "bus", "motorcycle", "bicycle"}

# If people fill this much of the frame it is a close-up of people, which we
# drop entirely instead of trying to anonymise it.
MAX_PERSON_AREA = 0.12


def person_area(objects: list[dict]) -> float:
    return sum(o["area"] for o in objects if o["label"] == "person")


def is_too_personal(objects: list[dict]) -> bool:
    return person_area(objects) > MAX_PERSON_AREA


def blur_sensitive(img: Image.Image, objects: list[dict]) -> Image.Image:
    out = img.copy()
    w, h = out.size
    for o in objects:
        if o["label"] not in SENSITIVE_CLASSES:
            continue
        x1, y1, x2, y2 = o["box"]
        pad = 0.15
        bw, bh = (x2 - x1), (y2 - y1)
        box = (
            max(0, int((x1 - bw * pad) * w)),
            max(0, int((y1 - bh * pad) * h)),
            min(w, int((x2 + bw * pad) * w)),
            min(h, int((y2 + bh * pad) * h)),
        )
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        region = out.crop(box)
        radius = max(8, int(max(region.size) / 6))
        out.paste(region.filter(ImageFilter.GaussianBlur(radius)), box)
    return out

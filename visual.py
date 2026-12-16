"""Isolated visual observations. The host owns all I/O, grants and indexing."""
import base64
from io import BytesIO
import json
import math
from pathlib import Path
import secrets

from PIL import Image
from detector import Detector, VERSION, overlap
from features import WHOLE, changes, crop, feature

MANIFEST = json.loads(Path("kamirucho.json").read_text())
Image.MAX_IMAGE_PIXELS = 4_000_000


def distance(a, b):
    return math.hypot(a[0] + a[2] - b[0] - b[2], a[1] + a[3] - b[1] - b[3]) / 2


def track(old, objects):
    unused = list(old)
    result = []
    for obj in objects:
        eligible = [o for o in unused if obj["label"] == o["label"] and
                    (overlap(o["box"], obj["box"]) > .12 or distance(o["box"], obj["box"]) < 140)]
        if eligible:
            prior = min(eligible, key=lambda o: distance(o["box"], obj["box"]))
            unused.remove(prior)
            obj["track"] = prior["track"]
            obj["state"] = "moved" if distance(prior["box"], obj["box"]) >= 35 else "present"
        else:
            obj["track"] = secrets.token_hex(6)
            obj["state"] = "appeared"
        result.append(obj)
    return result, [v | dict(state="lost") for v in unused]


def follow_motion(image, windows, model):
    """Check the original view and up to two nearby crops for smaller people."""
    width, height = image.size
    views = [WHOLE]
    for x, y, r, b in windows[:2]:
        # Boxes use thousandths on each axis. Fit the movement inside
        # roughly 64% of the crop, including on wide views.
        size = round(max(.55 * width, (r-x)*width/640, (b-y)*height/640))
        w, h = min(width, size), min(height, size)
        left = max(0, min(width-w, int((x+r)*width/2000 - w/2)))
        top = max(0, min(height-h, int((y+b)*height/2000 - h/2)))
        view = [left*1000//width, top*1000//height, (left+w)*1000//width, (top+h)*1000//height]
        if not any(overlap(view, v) > .90 for v in views):
            views.append(view)

    candidates = []
    for view in views:
        x, y, r, b = view
        for obj in model.infer(crop(image, view)):
            if obj["label"] != "person" or obj["score"] < .45:
                continue
            u, v, right, bottom = obj["box"]
            rect = [x + u*(r-x)//1000, y + v*(b-y)//1000,
                    x + right*(r-x)//1000, y + bottom*(b-y)//1000]
            if not any(local_overlap(rect, box) for box in windows):
                continue
            candidates.append(obj | dict(box=rect))
        if any(v["score"] >= .75 for v in candidates):
            break
    found = []
    for candidate in sorted(candidates, key=lambda v: -v["score"]):
        if not any(overlap(candidate["box"], v["box"]) > .35 for v in found):
            found.append(candidate)
    return found[:12]


def local_overlap(rect, window):
    x, y, r, b = rect
    left, top, right, bottom = window
    if (right-left)*(bottom-top) >= 600000:
        return False
    width = max(0, min(r, right) - max(x, left))
    height = max(0, min(b, bottom) - max(y, top))
    return width*height*10 >= (r-x)*(b-y)


class Scene:
    def __init__(self):
        self.thumb = None
        self.last = self.detected = 0
        self.objects = []
        self.settling = 0

    def observe(self, image, stamp, settings, model, force, detail=False):
        gap = self.last == 0 or stamp <= self.last or stamp - self.last > 5000
        if gap:
            self.__init__()
        self.last = stamp
        old = self.thumb
        self.thumb, windows, motion = changes(old, image, settings["sensitivity"])
        refresh = force or gap or windows or stamp - self.detected >= settings["interval"] * 1000
        if detail:
            # Ignore exposure jumps and the few frames in which night mode
            # settles. These often look like motion over a fixed object.
            if old is not None and (motion > .30 or abs(self.thumb.mean() - old.mean()) >= 14):
                self.settling = stamp + 1500
            refresh = bool(windows) and stamp > self.settling
        objects = []
        if refresh and model.status == "ready":
            boxes = follow_motion(image, windows, model) if detail else model.infer(image)
            for obj in boxes:
                obj.update(feature(image, obj["box"]))
            if model.status == "ready":
                self.objects, missing = track(self.objects, boxes)
                self.detected = stamp
                objects = self.objects if detail else self.objects + missing
        if detail and not objects:
            self.objects = []
            return dict(engine=model.status, objects=[], detail=True)
        for box in windows:
            objects.append(dict(label="change", state="changed", box=box, **feature(image, box)))
        return dict(motion=motion, gap=gap, objects=objects, detail=detail, sampled=self.detected == stamp,
                    scene=feature(image, WHOLE), engine=model.status,
                    model=VERSION if model.runtime else "changes", version=MANIFEST["version"])


class Vision:
    def __init__(self):
        self.live = {}
        self.replay = {}

    def process(self, request):
        op = request["op"]
        if op == "describe":
            self.config = request["config"]
            self.cameras = set(request["cameras"])
            self.model = Detector(self.config["detector"] == "Automatic", self.config["confidence"])
            return dict(id=MANIFEST["id"], version=MANIFEST["version"])
        if op in ("ping", "engine"):
            return dict(engine=self.model.status, detector=VERSION, motionDetail=self.model.status == "ready")
        if request.get("camera") not in self.cameras:
            raise PermissionError
        image = Image.open(BytesIO(base64.b64decode(request["jpeg"], validate=True)), formats=["JPEG", "PNG"])
        if image.width * image.height > Image.MAX_IMAGE_PIXELS or image.width < 8 or image.height < 8:
            raise ValueError("dimensions")
        image = image.convert("RGB")
        if op == "reference":
            return feature(image, request.get("box", WHOLE))
        if op not in ("frame", "replay"):
            raise ValueError("operation")
        stamp = request["stamp"]
        if op == "frame":
            scene = self.live.setdefault(request["camera"], Scene())
        else:
            # Manual reviews, app requests and the background index can
            # interleave. Never lose a job's previous frame to another job.
            key = request["camera"], request["job"]
            scene = self.replay.pop(key, None)
            if scene is None:
                if len(self.replay) >= 8:
                    self.replay.pop(next(iter(self.replay)))
                scene = Scene()
            self.replay[key] = scene
        return scene.observe(image, stamp, self.config, self.model, op == "replay",
                             op == "replay" and request.get("detail") is True)

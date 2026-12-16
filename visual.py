"""Isolated visual observations. The host owns all I/O, grants and indexing."""
import base64
from io import BytesIO
import json
import math
from pathlib import Path
import secrets

from PIL import Image
from detector import Detector, VERSION, overlap
from features import WHOLE, changes, feature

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


class Scene:
    def __init__(self):
        self.thumb = None
        self.last = self.detected = 0
        self.objects = []

    def observe(self, image, stamp, settings, model, force):
        gap = self.last == 0 or stamp <= self.last or stamp - self.last > 5000
        if gap:
            self.__init__()
        self.last = stamp
        self.thumb, windows, motion = changes(self.thumb, image, settings["sensitivity"])
        refresh = force or gap or windows or stamp - self.detected >= settings["interval"] * 1000
        objects = []
        if refresh and model.status == "ready":
            boxes = model.infer(image)
            for obj in boxes:
                obj.update(feature(image, obj["box"]))
            if model.status == "ready":
                self.objects, missing = track(self.objects, boxes)
                self.detected = stamp
                objects = self.objects + missing
        for box in windows:
            objects.append(dict(label="change", state="changed", box=box, **feature(image, box)))
        return dict(motion=motion, gap=gap, objects=objects, sampled=self.detected == stamp,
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
            return dict(engine=self.model.status, detector=VERSION)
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
            job = request["job"]
            if job not in self.replay:
                self.replay = {job: Scene()}
            scene = self.replay[job]
        return scene.observe(image, stamp, self.config, self.model, op == "replay")

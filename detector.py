"""Optional CPU inference. Only the reviewed model can be loaded."""
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image

MODEL = Path("/models/yolox_nano.onnx")
SHA256 = "c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d"
VERSION = "YOLOX Nano 0.1.1rc0"
CLASSES = (
    "person,bicycle,car,motorcycle,airplane,bus,train,truck,boat,traffic light,"
    "fire hydrant,stop sign,parking meter,bench,bird,cat,dog,horse,sheep,cow,"
    "elephant,bear,zebra,giraffe,backpack,umbrella,handbag,tie,suitcase,frisbee,"
    "skis,snowboard,sports ball,kite,baseball bat,baseball glove,skateboard,"
    "surfboard,tennis racket,bottle,wine glass,cup,fork,knife,spoon,bowl,banana,"
    "apple,sandwich,orange,broccoli,carrot,hot dog,pizza,donut,cake,chair,couch,"
    "potted plant,bed,dining table,toilet,tv,laptop,mouse,remote,keyboard,cell phone,"
    "microwave,oven,toaster,sink,refrigerator,book,clock,vase,scissors,teddy bear,"
    "hair drier,toothbrush"
).split(",")


class Detector:
    def __init__(self, enabled, confidence):
        self.status = "off"
        self.runtime = None
        if not enabled:
            return
        if not MODEL.is_file():
            self.status = "missing"
            return
        try:
            if MODEL.stat().st_size != 3659407 or hashlib.sha256(MODEL.read_bytes()).hexdigest() != SHA256:
                self.status = "integrity"
                return
            import onnxruntime as ort
            config = ort.SessionOptions()
            config.log_severity_level = 4
            config.intra_op_num_threads = 1
            config.inter_op_num_threads = 1
            runtime = ort.InferenceSession(str(MODEL), sess_options=config, providers=["CPUExecutionProvider"])
            self.input = runtime.get_inputs()[0].name
            self.threshold = confidence / 100
            levels = []
            for step in (8, 16, 32):
                n = 416 // step
                y, x = np.indices((n, n), dtype=np.float32)
                levels.append(np.stack([x, y, np.full_like(x, step)], axis=-1).reshape(-1, 3))
            self.cells = np.concatenate(levels)
            self.runtime = runtime
            self.status = "ready"
        except Exception:
            self.status = "unavailable"

    def infer(self, image):
        if self.runtime is None:
            return []
        try:
            return self._predict(image)
        except Exception:
            self.runtime = None
            self.status = "failed"
            return []

    def _predict(self, image):
        ratio = 416 / max(image.size)
        width, height = [max(1, int(x * ratio)) for x in image.size]
        small = np.asarray(image.resize((width, height), Image.Resampling.BILINEAR))
        pixels = np.full((416, 416, 3), 114, dtype=np.float32)
        pixels[:height, :width] = small[:, :, ::-1]
        tensor = np.ascontiguousarray(pixels.transpose(2, 0, 1)[None, ...])
        raw = self.runtime.run(None, {self.input: tensor})[0][0]
        if raw.shape != (len(self.cells), 85):
            raise ValueError("unexpected output")
        scores = raw[:, 4] * raw[:, 5:].max(axis=1)
        keep = np.flatnonzero(scores >= self.threshold)
        order = keep[np.argsort(-scores[keep])[:240]]
        centers = (raw[order, :2] + self.cells[order, :2]) * self.cells[order, 2:3]
        half = np.exp(np.clip(raw[order, 2:4], -12, 12)) * self.cells[order, 2:3] / 2
        rects = np.concatenate((centers - half, centers + half), axis=1)
        rects = np.clip(rects * 1000 / [width, height, width, height], 0, 1000).astype(int)
        result = []
        for k, box in zip(order, rects.tolist()):
            if box[2] - box[0] < 4 or box[3] - box[1] < 4:
                continue
            label = CLASSES[int(raw[k, 5:].argmax())]
            if any(v["label"] == label and overlap(v["box"], box) > .45 for v in result):
                continue
            result.append(dict(label=label, box=box, score=round(float(scores[k]), 3)))
            if len(result) == 24:
                break
        return result


def overlap(a, b):
    x, y = max(a[0], b[0]), max(a[1], b[1])
    w, h = min(a[2], b[2]) - x, min(a[3], b[3]) - y
    if w <= 0 or h <= 0:
        return 0
    areas = sum((r[2] - r[0]) * (r[3] - r[1]) for r in (a, b))
    return w * h / (areas - w * h)

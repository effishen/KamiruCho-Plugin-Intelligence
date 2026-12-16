"""Isolated worker. The host owns credentials, authorisation and I/O."""
import json
from pathlib import Path

from conditions import Evaluator, Window, replay

MANIFEST = json.loads(Path("kamirucho.json").read_text())


class Worker:
    def process(self, request):
        op = request["op"]
        if op == "describe":
            self.config = request["config"]
            self.cameras = set(request["cameras"])
            return dict(id=MANIFEST["id"], version=MANIFEST["version"])
        if op == "ping":
            return {}
        if op == "test":
            rule = request["rule"]
            if rule["camera"] not in self.cameras:
                raise PermissionError
            if rule["trigger"] == "schedule":
                return dict(report=replay(rule, request))
            # The live evaluator and this read-only history window never
            # share state. A missing batch cannot produce a partial receipt.
            token, sequence = request["job"], request["sequence"]
            if sequence == 0:
                self.test = (token, 0, Window(rule))
            current, expected, window = self.test
            if token != current or expected != sequence or window.rule != rule:
                raise ValueError("history batch")
            window.consume(request["samples"], request["gap"])
            if request["done"]:
                del self.test
                return dict(report=window.summary() | dict(times=window.times))
            self.test = (token, expected + 1, window)
            return dict(next=expected + 1)
        if op == "tick":
            batch = request["batch"]
            if len(batch) > 48 or any(j["rule"]["camera"] not in self.cameras for j in batch):
                raise PermissionError
            if not hasattr(self, "engine"):
                self.engine = Evaluator()
            return dict(results=self.engine.tick(batch))
        raise ValueError("operation")

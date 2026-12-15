"""Isolated worker. The host owns credentials, authorisation and I/O."""
import json
from pathlib import Path
import sys

from conversation import answer, clarify, interpret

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
        if op == "interpret":
            if any(c["id"] not in self.cameras for c in request["cameras"]):
                raise PermissionError
            try:
                return interpret(request, self.config)
            except (TypeError, KeyError, ValueError, OverflowError):
                return clarify("Check the date, time, area and previous selection.")
        if op == "answer":
            if any(r["camera"] not in self.cameras for r in request["rows"]):
                raise PermissionError
            return answer(request)
        raise ValueError("operation")


def main():
    worker = Worker()
    for line in sys.stdin:
        msg = json.loads(line)
        reply = dict(api=1, ticket=msg.get("ticket"), ok=False)
        try:
            if msg["api"] == 1:
                reply.update(worker.process(msg))
                reply["ok"] = True
        except Exception:
            pass
        print(json.dumps(reply, allow_nan=False, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()

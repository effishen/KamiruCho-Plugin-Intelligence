"""Isolated worker. The host owns credentials, authorisation and I/O."""
import json
from pathlib import Path
import sys

MANIFEST = json.loads(Path("kamirucho.json").read_text())


class Worker:
    def process(self, request):
        from conversation import answer, clarify, interpret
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
    worker = None
    for line in sys.stdin:
        msg = json.loads(line)
        reply = dict(api=1, ticket=msg.get("ticket"), ok=False)
        try:
            if msg["api"] == 1:
                if worker is None:
                    if msg["op"] != "describe":
                        raise PermissionError
                    # Core supplies only the approved sources and grants of this
                    # process. A role cannot be switched by an action request.
                    if "models.local" in msg["grants"]:
                        from visual import Vision
                        worker = Vision()
                    elif "rules.run" in msg["grants"]:
                        from rules import Worker as Evaluator
                        worker = Evaluator()
                    else:
                        worker = Worker()
                reply.update(worker.process(msg))
                reply["ok"] = True
        except Exception:
            pass
        print(json.dumps(reply, allow_nan=False, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()

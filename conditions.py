"""Sampled conditions with server-local weekdays. All timestamps use Unix milliseconds."""


def scheduled(rule, day, minute):
    if day not in range(7) or minute not in range(1440):
        return False
    start, end = rule["start"], rule["end"]
    if start == end:
        return bool(rule["days"] & (1 << day))
    if start < end:
        return start <= minute < end and bool(rule["days"] & (1 << day))
    if minute < end:
        day = (day + 6) % 7
    elif minute < start:
        return False
    return bool(rule["days"] & (1 << day))


class Window:
    """Evaluate one rule in timestamp order. Absence rearms, a gap breaks duration."""
    def __init__(self, rule, last_fire=None):
        self.rule = rule
        self.fired = last_fire
        self.start = self.last = None
        self.matches = self.alerts = self.suppressed = self.samples = self.breaks = 0
        self.times = []
        self.state = "Waiting"
        self.first = None
        self.count = None

    def interrupt(self, reason):
        if self.last is not None:
            self.breaks += 1
        self.start = self.last = self.count = None
        self.state = reason

    def visit(self, stamp, active, count, gap, reset=False):
        if self.last is not None:
            if stamp <= self.last:
                return
            if reset or stamp - self.last > gap:
                self.interrupt("Gap")
        self.last = stamp
        if self.first is None:
            self.first = stamp
        self.samples += 1
        self.count = count
        if not active or count < self.rule["minimum"]:
            self.fired = self.start = None
            self.state = "No match" if active else "Outside schedule"
            return
        self.matches += 1
        if self.start is None:
            self.start = stamp
        if stamp - self.start < self.rule["duration"] * 1000:
            self.state = "Timing"
            return
        repeat = self.rule["repeat"] * 1000
        if self.fired is not None and (repeat == 0 or stamp < self.fired + repeat):
            self.suppressed += 1
            self.state = "Already reported"
            return
        self.fired = stamp
        self.alerts += 1
        self.state = "Matched"
        if len(self.times) < 30:
            self.times.append(stamp)

    def minute(self, first, end, active):
        """Aggregate a constant stretch of the once-per-second schedule."""
        if end <= first:
            return
        self.visit(first, active, 1, 2000)
        extra = (end - first - 1) // 1000
        if not extra:
            return
        self.samples += extra
        self.last = first + extra * 1000
        if self.start is None:
            return
        self.matches += extra
        eligible = max(first + 1000, self.start + self.rule["duration"] * 1000)
        if eligible > self.last:
            return
        self.suppressed += 1 + (self.last - eligible) // 1000
        self.state = "Already reported"
        repeat = self.rule["repeat"] * 1000
        if self.fired is not None:
            if not repeat:
                return
            eligible = max(eligible, self.fired + repeat)
        if eligible > self.last:
            return
        fires = 1 + ((self.last - eligible) // repeat if repeat else 0)
        self.alerts += fires
        self.suppressed -= fires
        self.times.extend(eligible + i*repeat for i in range(min(fires, 30 - len(self.times))))
        self.fired = eligible + (fires - 1) * repeat
        if self.fired == self.last:
            self.state = "Matched"

    def consume(self, events, gap):
        for stamp, day, minute, count, reset in events:
            if count is None:
                self.interrupt("Missing coverage")
                continue
            self.visit(stamp, scheduled(self.rule, day, minute), count, gap, reset)

    def summary(self):
        return dict(samples=self.samples, first=self.first, last=self.last, matches=self.matches,
                    alerts=self.alerts, suppressed=self.suppressed, gaps=self.breaks,
                    count=self.count, state=self.state, since=self.start, fired=self.fired)


def replay(rule, request):
    history = Window(rule)
    if rule["trigger"] == "schedule":
        # Core supplies local minute boundaries, including real clock changes.
        start, end = request["since"], request["until"]
        if not 0 < end - start <= 1_209_600_000:
            raise ValueError("interval")
        for stamp, day, minute in request["clock"]:
            active = scheduled(rule, day, minute)
            # Keep the sub-second offset across every minute transition.
            first = max(stamp + start % 1000, start)
            history.minute(first, min(stamp + 60000, end), active)
    else:
        history.consume(request["samples"], request["gap"])
    return history.summary() | dict(times=history.times)


class Evaluator:
    def __init__(self):
        self.windows = {}

    def tick(self, batch):
        current, results = {}, []
        for job in batch:
            rule, key = job["rule"], job["key"]
            if key in current:
                raise ValueError("duplicate")
            w = self.windows.get(key) or Window(rule, job.get("fired"))
            current[key] = w
            if job.get("unavailable"):
                w.interrupt(job["unavailable"])
            else:
                w.consume(job["samples"], job["gap"])
                if w.last is not None and job["now"] - w.last > job["gap"]:
                    w.interrupt("Waiting for fresh samples")
            result = w.summary()
            result.update(key=key, times=w.times.copy())
            w.times.clear()
            results.append(result)
        self.windows = current
        return results

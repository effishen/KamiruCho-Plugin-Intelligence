"""A small offline English grammar. Unsupported requests ask for clarification."""
from datetime import datetime, timedelta, timezone
import re

COLORS = "black gray white red orange yellow green cyan blue purple pink".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
COUNTS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
NUMBERS = dict(zip(COUNTS, range(len(COUNTS)))) | {"a": 1, "an": 1, "thirty": 30, "forty": 40, "sixty": 60}
UNITS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}
SPAN = r"(\d{1,6}|" + "|".join(NUMBERS) + r")\s+(second|minute|hour|day)s?\b"
SETS = {
    "person": "people persons adult adults human humans someone anyone somebody everybody visitor visitors man men woman women child children",
    "bicycle": "bicycles bike bikes",
    "car": "cars automobile automobiles",
    "motorcycle": "motorcycles motorbike motorbikes",
    "dog": "dogs doggy doggies puppy puppies",
    "cat": "cats kitten kittens",
    "parcel": "parcels package packages delivery deliveries",
    "change": "changes changing changed motion movement activity",
    "cell phone": "mobile cellphone smartphone phones phone",
    "toolbox": "toolboxes",
    "backpack": "backpacks",
    "suitcase": "suitcases",
    "handbag": "handbags",
}
SINGULAR = {variant: label for label, words in SETS.items() for variant in [label, *words.split()]}
ARTICLES = set("""
does did was were has had have also same again well yesterday it them this that they there he she their his her in by i we you a is are any earlier later
at on under from these those the near above behind front of show find search look for through footage here me us please
when where how what who which last first latest time again now recent recently just then most minutes seconds hours days before
after yesterday today morning afternoon evening tonight since past within during until currently about happened been there recorded
seen see visible latest can could will would my go went gone lost appeared left leave enter arrived disappeared vanished appear moved
move change happened changed stayed remains remain stays went away same similar like picture image reference photo still objects object
count many much all every or and an to around camera cameras live outside inside between detected spot check view watching watch dont
if stays staying sitting sits present longer than happens occurs once every notify alert tell record trigger recording send weekdays disappear vanish arrive happen occur return visits recently
weekends weekend weekday daily on always set make create rule whenever stays should include also add instead use only from with seconds
""".split()) | set(NUMBERS)
CLOCK = r"([01]?\d|2[0-3])(?::([0-5]\d))\s*(am|pm)?\b"


def contains(text, name):
    return bool(name and re.search(r"(?<!\w)" + re.escape(name.lower()) + r"(?!\w)", text))


def amount(text):
    match = re.search(r"\b" + SPAN, text)
    if not match:
        return None
    n, unit = match.groups()
    number = int(n) if n.isdigit() else NUMBERS[n]
    return number * UNITS[unit]


def clock(t):
    match = re.fullmatch(CLOCK, t.strip())
    if not match:
        return None
    h, m, am = match.groups()
    h = int(h)
    if am:
        if not 1 <= h <= 12:
            raise ValueError("clock")
        h = h % 12 + (12 if am == "pm" else 0)
    return h * 60 + int(m)


def date_limits(text, request, prefs):
    now = request["now"]
    end = min(now + 1000, request.get("until") or (now + 1000))
    start = request.get("since") or max(0, end - 3600000 * prefs["hours"])
    delta = timezone(timedelta(minutes=request.get("offset", 0)))
    midnight = datetime.fromtimestamp(now / 1000, delta).replace(hour=0, minute=0, second=0, microsecond=0)
    date = re.search(r"\b(\d{4}-\d\d-\d\d)\b", text)
    if date:
        midnight = datetime.fromisoformat(date.group()).replace(tzinfo=delta)
    if "yesterday" in text:
        midnight -= timedelta(days=1)
    if date or re.search(r"\b(yesterday|today|tonight|this morning|this evening)\b", text):
        start = int(midnight.timestamp()) * 1000
        end = min(end, start + 86400000)
        if "morning" in text:
            end = min(end, start + 43200000)
        if "evening" in text or "tonight" in text:
            start += 64800000
    times = time_range(text)
    if times:
        start = int(midnight.timestamp()) * 1000
        end = min(end, start + times[1] * 60000 + (86400000 if times[1] <= times[0] else 0))
        start += times[0] * 60000
    short = re.search(r"\b(?:last|past|previous)\s+(second|minute|hour|day)\b", text)
    if short:
        start = end - 1000 * UNITS[short.group(1)]
    recent = re.search(r"\b(?:last|past|within|previous)\s+" + SPAN, text)
    if recent:
        start = end - amount(recent.group()) * 1000
    if request.get("since"):
        start = max(start, request["since"])
    return start, end


def time_range(text):
    matches = list(re.finditer(CLOCK, text))
    if len(matches) == 2:
        return [clock(m.group()) for m in matches]
    return None


def day_bits(text, previous=0):
    days = 0
    if re.search(r"\b(?:daily|every day|everyday|all days)\b", text):
        days = 127
    if contains(text, "weekdays") or contains(text, "weekday"):
        days |= 31
    if contains(text, "weekends") or contains(text, "weekend"):
        days |= 96
    for i, day in enumerate(DAYS):
        if contains(text, day) or contains(text, day + "s"):
            days |= 1 << i
    names = "|".join(DAYS)
    interval = re.search(r"\b(" + names + r")\s*(?:-|to|through|until)\s*(" + names + r")\b", text)
    if interval:
        first, last = (DAYS.index(s) for s in interval.groups())
        for step in range((last - first) % 7 + 1):
            days |= 1 << ((first + step) % 7)
    if days and re.search(r"\b(?:add|include|also|too)\b", text):
        days |= previous
    if days and re.search(r"\b(?:exclude|remove|except)\b", text):
        days = (previous or 127) & ~days
    return days or previous or 127


def target(text, cameras, zones, chosen, area):
    """Resolve explicit camera first. A unique region can also identify its camera."""
    names = [v for v in cameras if contains(text, v["name"])]
    if chosen and chosen not in {v["id"] for v in cameras}:
        return None, None, "That camera is no longer assigned."
    if len(names) > 1:
        return None, None, "Choose one camera or remove camera names to search all assigned views."
    who = chosen or (names[0]["id"] if names else "")
    if names and who and not any(c["id"] == who for c in names):
        return None, None, "The selected camera differs from the name in the question. Choose one."
    candidates = [z for z in zones if not who or z["camera"] == who]
    hit = [z for z in candidates if z["name"] == area] if area else [z for z in candidates if contains(text, z["name"])]
    if hit and not area:
        size = max(len(z["name"]) for z in hit)
        hit = [z for z in hit if len(z["name"]) == size]
    if len(hit) > 1 or (area and not hit):
        return who, None, "Choose one assigned camera and an available area."
    zone = hit[0] if hit else None
    return (zone["camera"] if zone else who), zone, ""


def subject(text, cameras, zone):
    for name in [c["name"] for c in cameras] + ([zone["name"]] if zone else []):
        text = re.sub(r"(?<!\w)" + re.escape(name.lower()) + r"(?!\w)", " ", text)
    text = re.sub(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b", "", text)
    text = text.replace("grey", "gray")
    color = next((c for c in COLORS if contains(text, c)), "")
    quoted = re.search(r'["“]([^"”]{1,60})["”]', text)
    if quoted:
        return quoted.group(1).strip(), color
    labels = [k for k in SINGULAR if contains(text, k)]
    if labels:
        return SINGULAR[labels[0]], color
    words = [w for w in re.findall(r"[a-z][a-z-]+", text) if w not in ARTICLES and w not in COLORS]
    if not words:
        return "", color
    label = words[0]
    return (label[:-1] if len(label) > 4 and label.endswith("s") else label), color

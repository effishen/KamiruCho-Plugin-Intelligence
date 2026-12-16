"""Offline English search filters, local clock windows and rule schedules."""
from datetime import datetime, timedelta, timezone
import re

COLORS = "black gray white red orange yellow green cyan blue purple pink".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
COUNTS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
NUMBERS = dict(zip(COUNTS, range(len(COUNTS)))) | {"a": 1, "an": 1, "thirty": 30, "forty": 40, "sixty": 60}
UNITS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}
SPAN = r"(\d{1,6}|" + "|".join(NUMBERS) + r")\s+(second|minute|hour|day)s?\b"
SETS = {
    "person": "people persons adult adults human humans someone anyone somebody anybody everybody everyone visitor visitors man men woman women child children kid kids",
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
    "couch": "couches sofa sofas",
    "chair": "chairs",
    "bed": "beds",
    "truck": "trucks lorry lorries",
    "bus": "buses",
    "bird": "birds",
}
SINGULAR = {variant: label for label, words in SETS.items() for variant in [label, *words.split()]}
ARTICLES = set("""
a about above activity add after afternoon again alert all also always an and any anything appear
appeared are around arrive arrived at available away been before behind between by camera cameras
can change changed check could count create currently daily days describe detect detected did
disappear disappeared do does dont during earlier enter evening every everything explain find first
footage for found from front go going gone had happen happened happening happens has have he her
here his hours how i if image in include inside instead is it just last later latest leave left like
live longer look looking looks lost make many me mean minutes morning most move moved much my near
notify now object objects occur occurring occurs of on once only or outside past photo picture
please present recent recently record recorded recording reference remain remains return right rule
same scene search seconds see seeing seen send set she should show showing similar since sits
sitting situation spot spotted stayed staying stays still summarise summarize tell than that the
their them then there these they this those through time to today tonight trigger under until us use
vanish vanished view visible visits was watch watching we weekday weekdays weekend weekends went
were what when whenever where which who will with within would yesterday you
am pm midnight noon hour minute second day previous saw sighting sightings times night
clip clips recordings videos video earliest oldest latest newest recent result results detected
come coming came comes walk walks walked walking pass passed passing wearing wore dressed clothes
anywhere across finding appears entering enters arrivals ago week weeks miss missed
throughout passage up already far
""".split()) | set(NUMBERS)
CLOCK = r"\b(?:(?:[01]?\d|2[0-3]):[0-5]\d(?:\s*[ap]m)?|(?:0?[1-9]|1[0-2])\s*[ap]m|midnight|noon)\b"
PERIOD = r"\b(?:last|past|within|previous)\s+(?:(?:\d{1,6}|" + "|".join(NUMBERS) + r")\s+)?(?:second|minute|hour|day)s?\b"


# A camera number identifies a name, never a row, tile or registration order.
# Exclude adjacent clock times and durations ("on camera 5 minutes ago").
NUMBER = r"(?:[0-9]+|" + "|".join(COUNTS) + r")"
UNIT_OR_TIME = r"(?!:\d|\s*(?:[ap]\.?m\.?|s|m|h|secs?|mins?|hrs?|seconds?|minutes?|hours?|days?|weeks?)\b)"
CAMERA_NUMBER = re.compile(
    r"(?<!\w)(?:kamiru|camera|cam)s?[\s_#‐‑–—-]*(?:(?:number|no\.?)\s*)?("
    + NUMBER + r")\b" + UNIT_OR_TIME)
MORE_NUMBERS = re.compile(
    r"\s*(?:and|or|through|to|[,&/+‐‑–—-])\s*#?" + NUMBER + r"\b" + UNIT_OR_TIME)
LOCATION = re.compile(
    r"\b(?:inside|outside|at|on|near|in|by|past|through|to|from|beside) (?:the |my )?"
    r"(?:front |back |side |first |second )?(?:garden|yard|door|porch|gate|driveway|kitchen|hallway|garage|room|lobby|entrance|office|stairs|window|floor)\b")


def camera_names(text, cameras, zones):
    """Expand a unique camera shorthand before removing locations from a question."""
    if not CAMERA_NUMBER.search(text):
        return text

    def number(token):
        return int(token) if token.isdecimal() else NUMBERS[token]

    assigned = {}
    explicit = []
    for item in [*cameras, *zones]:
        name = item["name"].lower()
        explicit.extend(m.span() for m in re.finditer(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text))
    for camera in cameras:
        name = camera["name"].lower()
        match = CAMERA_NUMBER.fullmatch(name)
        if match:
            assigned.setdefault(number(match[1]), []).append(name)

    def expand(match):
        if MORE_NUMBERS.match(text, match.end()):
            raise ValueError("multiple cameras")
        if any(a <= match.start() and match.end() <= b for a, b in explicit):
            return match[0]
        names = assigned.get(number(match[1]), [])
        if len(names) != 1:
            raise ValueError("unclear camera")
        return names[0]

    return CAMERA_NUMBER.sub(expand, text)


def normalize(text):
    text = " ".join(text.lower().replace("’", "'").split())
    text = re.sub(r"(?<![a-z])([ap])\.m\.?(?=\s|[?!,]|$)", r"\1m", text)
    text = re.sub(r"\b(\d+)\s*(secs?|mins?|hrs?|[smh])\b",
                  lambda m: m[1] + " " + {"s": "seconds", "m": "minutes", "h": "hours"}[m[2][0]], text)
    text = re.sub(r"\b(secs?|mins?|hrs?)\b",
                  lambda m: {"s": "seconds", "m": "minutes", "h": "hours"}[m[1][0]], text)
    text = re.sub(r"\b1st\b", lambda m: "1st" if
                  re.search(r"\b" + MONTH + r"\s+$", text[:m.start()]) or
                  re.match(r"\s+(?:of\s+)?" + MONTH + r"\b", text[m.end():]) else "first", text)
    text = re.sub(r"\bpast (?:one |a )?week\b", "past 7 days", text)
    # A meridiem suffix distinguishes compact clock input from a year or ID.
    text = re.sub(r"\b(0?[1-9]|1[0-2])\.?([0-5]\d)\s*([ap]m)\b", r"\1:\2\3", text)
    # The final suffix can apply to the first time in a spoken range.
    return re.sub(r"(?<![\w:\-])(0?[1-9]|1[0-2])(?::?([0-5]\d))?(\s+(?:and|to|until)\s+\d{1,2}(?::\d\d)?\s*([ap]m))\b",
                  lambda m: m[1] + (":" + m[2] if m[2] else "") + m[4] + m[3], text)


def ordering(text):
    # A rolling window ("first in the last hour") is independent of order.
    phrase = re.sub(PERIOD, "", text)
    phrase = re.sub(r"\blast (?:night|week|" + "|".join(DAYS) + r")\b|\bfirst (?:floor|level)\b", "", phrase)
    first = bool(re.search(r"\b(?:first|earliest|oldest)\b", phrase))
    last = bool(re.search(r"\b(?:last|latest|newest|most recent)\b", phrase))
    recorded = bool(re.search(r"\b(?:clips?|recordings?|recorded|footage|videos?)\b", text))
    if first and last:
        return None
    current = current_time(text)
    return first, recorded or ((first or last) and not current)


def current_time(text):
    return bool(re.search(r"\b(?:now|currently|live)\b", re.sub(r"\b(?:till|to|until|through|by) now\b", "", text)))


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
    if t in ("noon", "midnight"):
        return 720 if t == "noon" else 0
    if not re.fullmatch(CLOCK, t.strip()):
        raise ValueError("clock")
    match = re.fullmatch(r"(\d{1,2})(?::(\d\d))?\s*([ap]m)?", t.strip())
    h, m, am = match.groups()
    h = int(h)
    if am:
        if not 1 <= h <= 12:
            raise ValueError("clock")
        h = h % 12 + (12 if am == "pm" else 0)
    return h * 60 + int(m or 0)


def time_range(text):
    matches = list(re.finditer(CLOCK, text))
    if len(matches) == 2:
        return [clock(m.group()) for m in matches]
    if len(matches) > 2:
        raise ValueError("clock range")
    return None


MONTHS = "january february march april may june july august september october november december".split()
MONTH = r"(?:" + "|".join(MONTHS + [m[:3] for m in MONTHS] + ["sept"]) + r")\.?"
DATE_DAY = r"(\d{1,2})(?:st|nd|rd|th)?"
DATE_YEAR = r"(?:,?\s+(\d{4}))?\b"


def calendar_dates(text, midnight):
    """Resolve a named date without a year to its most recent occurrence."""
    def replace(match):
        first, second, year = match.groups()
        day, month = (first, second) if first.isdecimal() else (second, first)
        number = next(i+1 for i, name in enumerate(MONTHS) if name.startswith(month[:3]))
        recent = midnight.year - int((number, int(day)) > (midnight.month, midnight.day))
        return datetime(int(year) if year else recent, number, int(day)).date().isoformat()

    text = re.sub(r"\b" + DATE_DAY + r"\s+(?:of\s+)?(" + MONTH + ")" + DATE_YEAR, replace, text)
    return re.sub(r"\b(" + MONTH + r")\s+" + DATE_DAY + DATE_YEAR, replace, text)


def date_limits(text, request, prefs):
    now = request["now"]
    end = min(now + 1000, request.get("until") or (now + 1000))
    start = request.get("since") or max(0, end - 3600000 * prefs["hours"])
    delta = timezone(timedelta(minutes=request.get("offset", 0)))
    midnight = datetime.fromtimestamp(now / 1000, delta).replace(hour=0, minute=0, second=0, microsecond=0)
    text = calendar_dates(text, midnight)
    dates = re.findall(r"\b\d{4}-\d\d-\d\d\b", text)
    weekdays = [d for d in DAYS if contains(text, d)]
    ago = re.search(r"\b" + SPAN + r"\s+ago\b", text)
    period = re.search(PERIOD, text)
    days_back = 1 if contains(text, "yesterday") or contains(text, "last night") else 0
    week = re.search(r"\b(?:last|this) week\b", text)
    if len(dates) + len(weekdays) + days_back + bool(ago) + bool(week) + bool(period) > 1:
        raise ValueError("use one date")
    if dates:
        midnight = datetime.fromisoformat(dates[0]).replace(tzinfo=delta)
    elif weekdays:
        days_back = (midnight.weekday() - DAYS.index(weekdays[0])) % 7
        if not days_back and contains(text, "last " + weekdays[0]):
            days_back = 7
    elif ago and ago[2] == "day":
        days_back = amount(ago.group()) // 86400
    midnight -= timedelta(days=days_back)
    day = int(midnight.timestamp()) * 1000
    times = time_range(text)
    single = re.search(CLOCK, text)
    remaining = re.sub(CLOCK, "", text)
    if re.search(r"\b\d+:\d+|\b\d+\s*[ap]m\b", remaining):
        raise ValueError("invalid time")
    if re.search(r"\b(?:before|after|by|at|between|around|until|since|from|and|to) \d{1,2}\b(?!\s*(?:seconds?|minutes?|hours?|days?))", remaining):
        raise ValueError("missing time suffix")
    if (single or re.search(r"\b(?:morning|afternoon|evening)\b", text)) and (week or period):
        raise ValueError("multiple time windows")
    ongoing = bool(re.search(r"\bsince\b|\b(?:until|to|through|till) now\b", text))
    night = contains(text, "last night") or contains(text, "yesterday night")
    if times:
        if times[0] == times[1]:
            raise ValueError("empty clock range")
        start = day + times[0] * 60000
        end = min(end, day + times[1] * 60000 + (86400000 if times[1] < times[0] else 0))
    elif single:
        minute = clock(single.group())
        at = day + minute * 60000 + (86400000 if night and minute < 360 else 0)
        prefix = text[:single.start()].rstrip()
        if re.search(r"\b(?:before|earlier than|until|by)$", prefix):
            start, end = day + (64800000 if night else 0), min(end, at)
        elif ongoing or re.search(r"\b(?:after|later than|from)$", prefix):
            start = at
            if not ongoing:
                end = min(end, day + (108000000 if night else 86400000))
        elif re.search(r"\b(?:around|about|near)$", prefix):
            start, end = at - 300000, min(end, at + 300000)
        else:
            start, end = at, min(end, at + 60000)
    elif period:
        span = amount(period.group())
        if span is None:
            span = UNITS[period.group().split()[-1].rstrip("s")]
        start = end - span * 1000
    elif week:
        start = day - (midnight.weekday() + (7 if week.group() == "last week" else 0)) * 86400000
        end = min(end, start + 7 * 86400000)
    elif ago and ago[2] != "day":
        at = now - amount(ago.group()) * 1000
        start = at if ongoing else at - 30000
        if not ongoing:
            end = min(end, at + 30000)
    elif dates or weekdays or ago or re.search(r"\b(?:yesterday|today|tonight|last night|this (?:morning|afternoon|evening))\b", text):
        lower, upper = 0, 24
        if night:
            lower, upper = 18, 30
        elif "morning" in text:
            upper = 12
        elif "afternoon" in text:
            lower, upper = 12, 18
        elif "evening" in text or "tonight" in text:
            lower = 18
        start = day + lower * 3600000
        if not ongoing:
            end = min(end, day + upper * 3600000)
    if request.get("since"):
        start = max(start, request["since"])
    return start, end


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


def without_locations(text, cameras, zone):
    for name in [c["name"] for c in cameras] + ([zone["name"]] if zone else []):
        text = re.sub(r"(?<!\w)" + re.escape(name.lower()) + r"(?!\w)", " ", text)
    return text


def subject(text, cameras, zone):
    text = without_locations(text, cameras, zone)
    text = re.sub(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b", "", text)
    text = text.replace("grey", "gray")
    color = next((c for c in COLORS if contains(text, c)), "")
    quoted = re.search(r'["“]([^"”]{1,60})["”]', text)
    if quoted:
        return quoted.group(1).strip(), color
    labels = [k for k in SINGULAR if contains(text, k)]
    if labels:
        return SINGULAR[labels[0]], color
    text = re.sub(CLOCK, "", text)
    words = [w for w in re.findall(r"[a-z][a-z-]+", text) if w not in ARTICLES and w not in COLORS]
    if not words:
        return "", color
    label = words[0]
    return (label[:-1] if len(label) > 4 and label.endswith("s") else label), color

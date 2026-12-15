"""Produce explicit queries and proposals. A question never changes a rule."""
import re
from language import amount, contains, date_limits, day_bits, subject, target, time_range


def clarify(message):
    return dict(intent="clarify", note=message)


def rule(text, cameras, zones, camera, zone, previous, ref):
    old = previous or {}
    if not camera and old.get("camera") in {v["id"] for v in cameras}:
        camera = old["camera"]
    if not zone and old.get("zone"):
        zone = next((z for z in zones if z["camera"] == camera and z["name"] == old["zone"]), None)
    label, color = subject(text, cameras, zone)
    repeat = re.search(r"\b(?:repeat|remind|every)\s+(?:every\s+)?(?:\d+|\w+)\s+(?:second|minute|hour)s?\b", text)
    clause = text.replace(repeat.group(), "") if repeat else text
    hold = amount(clause)
    if hold is not None and hold > 86400:
        return clarify("Choose a continuous duration of at most 24 hours.")
    if len(re.findall(r"\b(?:\d{1,2}:\d\d|\d{1,2}\s*[ap]m)\b", text)) and not time_range(text):
        return clarify("Use two times in 24-hour format, for example 09:00 to 17:00.")
    start, end = time_range(text) or (old.get("start", 0), old.get("end", 0))
    action = old.get("action", "notify")
    if re.search(r"\b(?:record|recording)\b", text):
        action = "both" if re.search(r"\b(notify|alert|tell)\b", text) else "record"
    elif re.search(r"\b(?:notify|alert|tell)\b", text):
        action = "notify"
    if old and re.search(r"\b(?:make it|instead|include|add|change it|exclude|repeat)\b", text):
        if label in ("change", "repeat", "remind", "exclude", "record", "alert", "am", "pm"):
            label = ""
    label = label or old.get("label", "")
    color = color or old.get("color", "")
    trigger = "change" if label == "change" else "object"
    if re.search(r"\b(offline|disconnects|disconnected)\b", text):
        trigger, label = "offline", ""
    elif not label and old.get("trigger"):
        trigger = old["trigger"]
    elif not label and not color and time_range(text) and not ref:
        trigger = "schedule"
    if repeat and amount(repeat.group()) > 86400:
        return clarify("Choose a repeat interval of at most 24 hours.")
    draft = dict(camera=camera or (cameras[0]["id"] if len(cameras) == 1 else ""),
                 zone=zone["name"] if zone else "", box=zone["box"] if zone else None,
                 trigger=trigger, label=label, color=color, minimum=old.get("minimum", 1),
                 duration=hold if hold is not None else old.get("duration", 0),
                 days=day_bits(text, old.get("days", 0)), start=start, end=end, action=action,
                 repeat=amount(repeat.group()) if repeat else old.get("repeat", 0),
                 reference=ref or old.get("reference", ""), similarity=old.get("similarity", 68))
    if "once" in text:
        draft["repeat"] = 0
    note = ["Draft only. Review the conditions and test against previous observations before activation."]
    if not draft["camera"]:
        note.append("Choose one camera.")
    if zone is None and re.search(r"\b(?:outside|inside|near|area|zone)\b", text):
        note.append("Choose a saved area or draw it in Vision.")
    if label in ("parcel", "toolbox") and not draft["reference"]:
        note.append("The standard detector lacks this class. Choose a supported class or use a reference and check its matches.")
    if draft["reference"]:
        note.append("A reference compares appearance. Review the match threshold.")
    return dict(intent="proposal", draft=draft, note=" ".join(note))


def interpret(request, prefs):
    text = " ".join(request["text"].lower().replace("’", "'").split())
    cameras, zones = request["cameras"], request["zones"]
    old = request.get("context") or {}
    anchor, draft = old.get("anchor"), old.get("draft")
    if not cameras:
        return clarify("Assign a camera to Intelligence first.")
    who, zone, problem = target(text, cameras, zones, request.get("camera"), request.get("zone"))
    if problem:
        return clarify(problem)
    ref = request.get("reference")
    proposing = request.get("propose") or re.search(r"\b(?:notify|alert|let me know|tell me if|create a rule|set a rule|start recording|record if)\b", text)
    editing = draft and re.search(r"\b(?:make it|change it|add|exclude|include|instead|repeat|also|weekends?|weekdays?|every day|minutes?|hours?)\b", text)
    if proposing or editing:
        return rule(text, cameras, zones, who, zone, draft if editing else None, ref)
    trail = re.search(r"\b(?:where did (?:it|they|he|she) go|what happened next|follow (?:it|them)|where else|what about (?:it|them))\b", text)
    jump = re.search(r"\b(before|after|earlier|later)\b", text)
    if jump and (amount(text) is not None or "that" in text or "then" in text):
        if not anchor:
            return clarify("Find a sample first, then ask for a time before or after it.")
        delta = amount(text) or 60
        if delta > 86400 * 90:
            return clarify("Choose an offset of up to 90 days.")
        stamp = anchor["stamp"] + delta * 1000 * (-1 if jump.group() in ("before", "earlier") else 1)
        if not 0 < stamp <= request["now"] + 1000:
            return clarify("That time is outside the available past.")
        named = any(contains(text, c["name"]) for c in cameras)
        return dict(intent="time", point=dict(camera=who if named else anchor["camera"], stamp=stamp),
                    note="Requested time relative to the selected sample. Check the recording for coverage.")
    if trail and not anchor:
        return clarify("Choose a matching observation first. I need its time and appearance.")
    start, end = date_limits(text, request, prefs)
    if start < 0 or start >= end:
        return clarify("Select an interval in the past with the end after the start.")
    label, color = subject(text, cameras, zone)
    state = ""
    for verb, variants in [("appeared", "appeared appear arrived arrive entered enter"), ("moved", "moved move"), ("lost", "lost disappeared disappear vanished vanish leave left")]:
        if any(contains(text, s) for s in variants.split()):
            state = verb
            break
    tip = ""
    if trail:
        start = anchor["stamp"] + 1
        who, zone = "", None
        color, label, ref = "", anchor.get("label", ""), anchor.get("signature")
        if label == "change":
            label = ""
        if not label and not ref:
            return clarify("The sample has no object features to follow. Select another observation.")
        if start >= end:
            return clarify("The selected observation is at the end of the search period. Extend the end time.")
        tip = "Later matches are suggestions only. Similarity cannot establish continuity or identity."
    elif re.search(r"\b(?:it|them|that one|same one|those|what about|how about|and yesterday|and today)\b", text) and anchor and not label:
        label, color = anchor.get("label", ""), color or anchor.get("color", "")
        if not who:
            who = anchor["camera"]
    if contains(text, "who") and not label:
        label = "person"
    if ref:
        if label and not trail:
            tip = "Comparing the reference with detected regions, independent of class or colour."
        if not trail:
            label, color = "", ""
    if label and len(label) > 60:
        return clarify("Use a shorter label.")
    if re.search(r"\b(?:live|now|currently|right now)\b", text) and not trail:
        start = max(start, request["now"] - 15000)
    if not zone and not trail and re.search(r"\b(?:inside|outside|at|on|near|in) (?:the |my )?[a-z]{2,}", text) and not who:
        tip = "I could not identify a saved area in the question. Results cover the whole image. Choose a specific area to narrow them."
    criteria = dict(since=start, until=end, limit=prefs["results"], label=label, color=color, state=state,
                    observations=not any((label, color, state, ref)), omitLost=state != "lost")
    if who:
        criteria["camera"] = who
    if zone:
        criteria["region"] = zone["box"]
    if ref:
        criteria.update(reference=ref, similarity=prefs["similarity"])
    return dict(intent="search", query=criteria, zone=zone["name"] if zone else "", tip=tip,
                count=bool(re.search(r"\b(?:how many|count)\b", text)))


def answer(request):
    rows = request["rows"]
    query = request["query"]
    notes = []
    if not request["coverage"]:
        notes.append("No indexed coverage in this part of the interval.")
    elif not rows:
        notes.append("No matching samples in this part of the index.")
        if query.get("label"):
            notes.append("The detector may lack that class. Try a reference image, another label or a colour.")
    else:
        items = rows[0]["objects"]
        subjects = [x for x in items if x["state"] not in ("lost", "changed")]
        changes = [x for x in items if x["state"] == "changed"]
        lost = [x for x in items if x["state"] == "lost"]
        if subjects:
            names = [s["label"] for s in subjects]
            counts = ", ".join(str(names.count(v)) + " " + v for v in dict.fromkeys(names))
            notes.append("Latest matching sample on this page · " + counts + ".")
        elif changes:
            notes.append("The latest match is a change in the image. Its cause is uncertain.")
        elif lost:
            notes.append("The tracker lost sight of the subject. A missed detection is possible.")
        else:
            notes.append("The latest sample contains no labelled detection.")
        if request.get("count"):
            notes.append("The count applies to one sample. The same subject may occur in other frames.")
    if request.get("tip"):
        notes.append(request["tip"])
    if request["more"]:
        notes.append("More samples are available. Search earlier to continue.")
    return dict(note=" ".join(notes))

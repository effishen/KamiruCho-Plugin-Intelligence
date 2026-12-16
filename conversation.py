"""Produce explicit queries and proposals. A question never changes a rule."""
import re
from language import (CLOCK, LOCATION, SINGULAR, amount, camera_names, contains, current_time, date_limits, day_bits, normalize,
                      ordering, subject, target, time_range, without_locations)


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
    if re.search(CLOCK, text) and not time_range(text):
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
        note.append("Choose a saved area or draw one in Areas.")
    if label in ("parcel", "toolbox") and not draft["reference"]:
        note.append("The standard detector lacks this class. Choose a supported class or use a reference and check its matches.")
    if draft["reference"]:
        note.append("A reference compares appearance. Review the match threshold.")
    return dict(intent="proposal", draft=draft, note=" ".join(note))


def unsupported(text, reference):
    """Avoid turning a relationship, identity or event into a different search."""
    if re.search(r"\b(?:sunrise|sunset|dusk|dawn|tomorrow|weekends?|weekdays?|[a-z]+days|months?)\b", text):
        return "Choose a date or a single time range, such as yesterday from 18:00 to 21:00."
    if re.search(r"\b(?:empty|absent|absence|nobody|no one|without|not|no (?:person|people|one|cars?)|unoccupied)\b", text):
        return "A missed detection can’t prove an area was empty. Search for sightings or movement and check the recording."
    if re.search(r"\b(?:did|do|will) i (?:(?:first|last) )?(?:walk|come|enter|pass|leave|return|arrive|get home)\b", text):
        return "I can’t determine which person is you. Search for people and review the recordings."
    if re.search(r"\b(?:my|our) (?:son|daughter|wife|husband|mother|father|mum|mom|dad|family|friend|neighbou?r)\b", text):
        return "I can find people but can’t recognise family members or identify individuals. Ask for a person and review the clips."
    if re.search(r"\b(?:how many times|number of times|how often|(?:how many|count) (?:different |distinct |unique )?(?:visits|trips|entries|exits|deliveries))\b", text):
        return "I count detections in one sample, so I can’t count separate visits. Search for sightings and review the clips."
    if re.search(r"\b(?:same|distinct|different|unique|identify (?:the|this|that)) (?:person|people|individuals?|visitors?|man|woman)\b", text):
        return "I can find people, but I can’t identify them or count unique visitors. Try “When was a person first seen?”"
    if re.search(r"\b(?:open(?:ed|ing)?|close[ds]?|shut|unlock(?:ed)?)\b", text) and re.search(r"\b(?:doors?|gates?|windows?)\b", text):
        return "I can’t verify whether a door, gate or window opened. Select a saved area and search for movement there."
    labels = {label for word, label in SINGULAR.items() if contains(text, word)}
    if "parcel" in labels and not reference:
        return "I can’t verify a delivery or detect parcels directly. Try a reference image or search for people near the delivery area."
    if len(labels - {"change"}) > 1 or re.search(r"\b(?:carry|carrying|carried|feeding|fed|feed|stole|steal|took|taking|picked up|dropped off)\b", text):
        return "I can search for one subject at a time. To check what someone did, search for a person or an object and review the recording."
    return ""


def light_change(text):
    """Distinguish a whole-scene transition from an object or a light colour."""
    if re.search(r"\b(?:traffic lights?|light (?:blue|green|grey|gray|red|yellow|orange|purple|pink))\b", text):
        return ""
    fixture = re.search(r"\b(?:lights?|lamps?|lighting)\b", text)
    brighter = re.search(r"\b(?:brighten(?:ed|ing|s)?|(?:get|got|become|became|turn(?:ed)?) (?:much )?(?:brighter|lighter|light|bright)|lit up)\b", text)
    darker = re.search(r"\b(?:darken(?:ed|ing|s)?|(?:get|got|become|became|go|went|turn(?:ed)?) (?:much )?(?:dark|darker|dimmer))\b", text)
    if fixture:
        event = r"(?:switch(?:ed|es|ing)?|turn(?:ed|s|ing)?|put|flip(?:ped|s)?|go|goes|went|come|comes|came|kick(?:ed|s)?)"
        item = r"(?:(?:the |a |all |my |our )?(?:\w+ ){0,2}(?:lights?|lamps?|lighting) )?"
        brighter = brighter or re.search(r"\b" + event + " " + item + r"(?:back )?on\b|\b(?:lights?|lamps?) (?:on|up)\b(?! (?:cam(?:era)?|kamiru))", text)
        darker = darker or re.search(r"\b" + event + " " + item + r"(?:back )?(?:off|out)\b|\b(?:lights?|lamps?) (?:off|out)\b|\bdim(?:med|ming)?\b", text)
    if (brighter and darker) or (fixture and re.search(r"\b(?:on and off|off and on|on or off|off or on)\b", text)):
        return "either"
    if brighter or darker:
        return "brighter" if brighter else "darker"
    if re.search(r"\b(?:lighting|light|brightness|illumination|exposure) (?:levels? )?(?:change[ds]?|shift[eds]*)\b|\bchanges? in (?:the )?(?:lighting|brightness|light)\b", text):
        return "either"
    if fixture and re.search(r"\b(?:on|off|out|switch|lights?|lamps?)\b", text):
        return "unclear"
    return ""


def interpret(request, prefs):
    text = " ".join(request["text"].lower().replace("’", "'").split())
    cameras, zones = request["cameras"], request["zones"]
    old = request.get("context") or {}
    anchor, draft = old.get("anchor"), old.get("draft")
    if not cameras:
        return clarify("Assign a camera to Intelligence first.")
    try:
        text = camera_names(text, cameras, zones)
    except ValueError:
        return clarify("Choose one assigned camera or use its exact name. I couldn’t match the number to a single camera.")
    who, zone, problem = target(text, cameras, zones, request.get("camera"), request.get("zone"))
    if problem:
        return clarify(problem)
    ref = request.get("reference")
    text = normalize(text)
    phrase = without_locations(text, cameras, zone)
    inquiry = re.search(r"\b(?:was|were|did|has|have|had|yesterday|earlier|last|ago|now|currently|today)\b", phrase)
    proposing = (request.get("propose") or
                 re.search(r"\b(?:notify|alert|create a rule|set a rule|start recording|record if)\b", phrase) or
                 (not inquiry and re.search(r"\b(?:let me know|tell me if)\b", phrase)))
    editing = draft and not inquiry and (
        re.match(r"^(?:and |please )?(?:make it|change it|add|exclude|include|repeat|also|weekends?|weekdays?|every day)\b", phrase)
        or re.search(r"\binstead\b", phrase)
        or re.fullmatch(r"[\w-]+\s+(?:seconds?|minutes?|hours?)[.!]?", phrase))
    light = light_change(phrase)
    if light and re.match(r"^(?:please )?(?:turn|switch|put|flip) ", phrase):
        return clarify("I can search for recorded lighting changes. I can’t operate the lights.")
    if light and (proposing or editing):
        return clarify("Lighting changes are available in recording searches. Light rules are not supported.")
    if light and re.search(r"\b(?:how long|how many times|how often|number of times|count)\b", phrase):
        return clarify("Several cameras can see one change in brightness. I can’t count switches or measure how long lights stayed on. Try “Show lighting changes”.")
    if light and re.search(
            r"\b(?:is|are|was|were) (?:(?:the|our|my|a|all|both) )?(?:(?!switching |turning )\w+ ){0,2}(?:lights?|lamps?) "
            r"(?:(?:still|already|ever) )?(?:on|off|out)\b(?! (?:cam(?:era)?|kamiru))", phrase):
        return clarify("A camera can show a change in brightness. I can’t confirm a switch position. Try “When did the lights turn on?”")
    if light and re.search(r"\bthat (?:day|morning|afternoon|evening|night)\b", phrase):
        return clarify("Which date should I search for lighting changes? Include the date in the question or use “last night”.")
    if proposing or editing:
        return rule(text, cameras, zones, who, zone, draft if editing else None, ref)
    trail = re.search(r"\b(?:where did (?:it|they|he|she) go|what happened next|follow (?:it|them)|where else|what about (?:it|them))\b", text)
    jump = re.search(r"\b(before|after|earlier|later)\b", phrase)
    if jump and not re.search(CLOCK, phrase) and (amount(phrase) is not None or re.search(r"\b(?:that|then)\b", phrase)):
        if not anchor:
            return clarify("Find a sample first, then ask for a time before or after it.")
        delta = amount(phrase) or 60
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
    order = ordering(phrase)
    if order is None:
        return clarify("Choose the first or the last sighting for this search.")
    oldest, recordings = order
    problem = unsupported(phrase, ref)
    if problem:
        return clarify(problem)
    try:
        start, end = date_limits(phrase, request, prefs)
    except (ValueError, OverflowError):
        return clarify("Use one date or time range. Include am or pm, or use a 24-hour time like 18:30.")
    if start < 0 or start >= end:
        return clarify("Select an interval in the past with the end after the start.")
    if light:
        if light == "unclear" or current_time(phrase):
            return clarify("I can look for changes in recorded brightness. Try “When did the lights turn on?” or “When did it get dark?”")
        if zone or ref:
            return clarify("Lighting searches compare the whole image. Clear the selected area or reference and try again.")
        if re.search(r"\b(?:who|person|people|someone|somebody|anyone|anybody)\b", phrase):
            tip = "Review the recording to check for people. I can’t tell who operated a light."
        elif LOCATION.search(phrase):
            tip = "Select a camera to narrow the location. The comparison covers its whole image."
        else:
            tip = ""
        criteria = dict(since=start, until=end, limit=prefs["results"], label="", color="", state="",
                        recordedOnly=True, lighting=light)
        if oldest:
            criteria["oldestFirst"] = True
        if who:
            criteria["camera"] = who
        return dict(intent="search", query=criteria, tip=tip)
    label, color = subject(LOCATION.sub(" ", text) if not zone else text, cameras, zone)
    state = ""
    for verb, variants in [("appeared", "appeared appear arrived arrive entered enter"), ("moved", "moved move"), ("lost", "lost disappeared disappear vanished vanish leave left")]:
        if any(contains(phrase, s) for s in variants.split()):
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
    if contains(phrase, "who") and label not in SINGULAR.values() and not ref:
        label = "person"
    if contains(phrase, "who") and label == "person":
        tip = "I can show person detections but can’t identify anyone."
    if ref:
        if label and not trail:
            tip = "Comparing the reference with detected regions, independent of class or colour."
        if not trail:
            label, color = "", ""
    if label and len(label) > 60:
        return clarify("Use a shorter label.")
    if current_time(phrase) and not trail:
        start = max(start, request["now"] - 15000)
    if not zone and not trail and LOCATION.search(phrase):
        tip = (tip + " No saved area matched this location. Results cover the whole image.").strip()
    if label == "person" and re.search(r"\b(?:walk(?:s|ed|ing)?|pass(?:es|ed|ing)?|came by)\b", phrase):
        tip = (tip + " Check the recording for movement. A person detection cannot confirm a path.").strip()
    if label == "person" and color and re.search(r"\b(?:wearing|wore|dressed)\b", phrase):
        tip = (tip + " The colour is estimated across the detected area and can include the background.").strip()
    criteria = dict(since=start, until=end, limit=prefs["results"], label=label, color=color, state=state,
                    observations=not any((label, color, state, ref)), omitLost=state != "lost")
    if label and label in SINGULAR.values():
        criteria["exactLabel"] = True
    if label == "person" and not re.search(
            r"\b(?:(?:include|including|show|even|with) (?:the )?(?:weak(?:er)?|uncertain|low[- ]confidence)|raw (?:person )?detections|all person detections)\b", phrase):
        criteria["likelyOnly"] = True
    if oldest:
        criteria["oldestFirst"] = True
    if recordings:
        criteria["recordedOnly"] = True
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
    oldest = query.get("oldestFirst")
    recorded = query.get("recordedOnly")
    heading = "First" if oldest else "Latest"
    if query.get("cursor"):
        heading = "Next" if oldest else "Previous"
    if not request["coverage"]:
        notes.append("No indexed recordings in this interval. Check Coverage or widen the search period."
                     if recorded else "No indexed coverage in this part of the interval.")
    elif query.get("lighting"):
        if rows:
            up = rows[0]["lighting"]["direction"] == "brighter"
            notes.append(heading + (" sustained brightening. The lights may have come on." if up else
                                    " sustained dimming. The lights may have gone off."))
            notes.append("Daylight, camera exposure and night mode can cause similar changes. Review the lead-in to confirm.")
        else:
            notes.append("No sustained lighting change matched. A brief flash, a small lamp or a gap in coverage can be missed.")
    elif not rows and query.get("likelyOnly"):
        notes.append("No likely person match in this part of the index. Try including uncertain detections. Sampling can miss people.")
    elif not rows:
        notes.append("No matching samples in this part of the recording index."
                     if recorded else "No matching samples in this part of the index.")
        if query.get("label") in ("toolbox", "parcel"):
            notes.append("The standard detector lacks this class. Try a reference image.")
        elif query.get("label"):
            notes.append("Sampling can miss events. Try a wider period or a reference image.")
    else:
        items = rows[0]["objects"]
        subjects = [x for x in items if x["state"] not in ("lost", "changed")]
        changes = [x for x in items if x["state"] == "changed"]
        lost = [x for x in items if x["state"] == "lost"]
        if subjects:
            names = [s["label"] for s in subjects]
            def describe(name):
                n = names.count(name)
                if n == 1:
                    return "1 " + name
                if name == "person":
                    return f"{n} people"
                return f"{name} × {n}"
            counts = ", ".join(describe(v) for v in dict.fromkeys(names))
            notes.append(heading + (" recorded match" if recorded else " matching sample") + " · " + counts + ".")
        elif changes:
            notes.append(heading + (" recorded" if recorded else "") + " image change. Its cause is uncertain.")
        elif lost:
            notes.append(heading + " loss of tracking. This can be a missed detection. Check the recording to confirm a departure.")
        else:
            notes.append(heading + " sample has no labelled detection.")
        if request.get("count"):
            notes.append("The count applies to one sample. The same subject may occur in other frames.")
        elif recorded and not query.get("cursor"):
            notes.append("Only indexed samples are searched. Events between samples can be missed.")
    if rows and query.get("likelyOnly"):
        notes.append("Likely sightings use a strong detection or a weaker one supported by movement in the same area.")
    elif rows and query.get("label") == "person":
        notes.append("Includes uncertain detections. A stationary object can be mistaken for a person.")
    if request.get("tip"):
        notes.append(request["tip"])
    if request["more"]:
        notes.append("Later samples are available." if oldest else "Earlier samples are available.")
    return dict(note=" ".join(notes))

# Changelog

## 0.1.0-dev.6 · Development preview

- Build a reproducible .kcp file with Python alone. Core checks the SHA-256 checksum and asks you to review the source and permissions. No publisher keys are required.
- Update to Core 0.1.0-dev.30 or later before installing this package. Worker permissions are unchanged.

## 0.1.0-dev.5 · Development preview

- Update to KamiruCho Core 0.1.0-dev.26 before installing this version. The existing recording and archive permissions apply.
- Ask when lights came on or went off. Review sustained brightness changes and open the timeline ten seconds before a result.
- Start person searches with likely sightings and choose whether to include uncertain detections. Check recorded movement for brief appearances with the local object detector.
- Understand dates with named months and compact times such as “between 730 and 8am on 12 June”.

## 0.1.0-dev.4 · Development preview

- Find a numbered camera by its registered name, including common abbreviations, leading zeros and number words. Ask for clarification when the number is unavailable, ambiguous or conflicts with the selected camera.
- Interpret questions about visitors as person searches. Explain when a location has no saved area and when a question calls for personal identification.
- Recognise “1st” in requests for the earliest sighting. Keep clock times, durations and floor numbers separate from camera numbers and result order.

## 0.1.0-dev.3 · Development preview

- Update to KamiruCho Core 0.1.0-dev.24 before installing this version. No new permissions are needed.
- Ask for the first, earliest, oldest or most recent recorded sighting across included cameras. Search in the requested order and continue through the matching recordings.
- Recognise local clock ranges, named days, parts of the day, relative dates and short durations. Keep the order of results separate from the time window.
- Match known object classes exactly and distinguish questions about past activity from requests to draft rules.
- Explain limits on identity, visits, deliveries and actions. A detection describes one sample. Review the footage before drawing conclusions.

## 0.1.0-dev.2 · Development preview

- Combine visual analysis, natural language search and local rules in a single signed package for Core 0.1.0-dev.22. Use **Intelligence** to access the five workspace tabs.
- Use one inclusion choice per camera. Index local clips in the background with Recording 0.1.0-dev.8 and request separate permission for archive analysis.
- Choose 1, 3, 7 or 14 days for search and history. Test rules on up to two weeks of observations without truncating long histories.
- Isolate live detection, recording analysis, search and rule evaluation in separate processes. No language model is required.

## 0.1.0-dev.1 · Development preview

- Interpret English questions with camera, area, time, class, colour and reference filters.
- Follow a selected sample, report uncertainty and preserve the context of a rule amendment.
- Use Core v0.1.0-dev.12 or later for the local search interface, playback and optional model requests.

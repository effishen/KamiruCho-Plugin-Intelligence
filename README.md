# KamiruCho Intelligence

Search activity, inspect footage, test rules and review alerts in [KamiruCho](https://github.com/effishen/KamiruCho). One package includes visual analysis, English questions and rule evaluation. All three work locally without a language model.

## Get started

1. Update Core to 0.1.0-dev.30 or later before installing this version. In the workspace run `./kamirucho.sh --prepare motion` for change analysis, or `./kamirucho.sh --prepare vision` to include object detection. The latter installs ONNX Runtime and downloads the pinned [YOLOX Nano model](https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0).
2. Open **Settings → Plugins** as an administrator. Find the package under **Discover** or choose the release file under **Add**. Review the source and permissions and install it.
3. Select **Set up Intelligence**. Choose **Local recordings only** or **Include archives**, then **Enable Intelligence**. Under **Intelligence → Coverage**, clear the checkbox for each camera you want to exclude. The same choice applies to live analysis, local recordings, archive searches and rules. New cameras are included automatically.
4. Use [Recording](https://github.com/effishen/KamiruCho-Plugin-Recording) 0.1.0-dev.11 or later for automatic indexing of saved clips. Live analysis and alerts can run independently.

The default live sampling rate is one frame per second. A missing or invalid object model leaves change detection available. Choose **Changes only** to switch off object detection. Restart Intelligence in **Settings → Plugins** to pick up a newly prepared model.

Use **Intelligence → Coverage → Manage plugin** to open **Settings → Plugins → Intelligence**. Select **Disable** and confirm **Disable Intelligence** to keep it off across restarts. Existing results, camera choices and recordings remain. **Stop** lasts until you restart the plugin or Core. To uninstall, use **Remove extension** and review which data will be kept or deleted.

## Recording coverage

Open **Intelligence → Coverage** to see how many eligible clips have been sampled. Local and archive counts are separate. You can pause each queue independently, scan for newly available clips and retry failures. An interrupted job resumes at the last completed clip. A full scan may take time, especially with a large catalogue or a network archive.

- Enabling Intelligence starts background analysis of existing and new local recordings on included cameras. It samples roughly once every four seconds on ordinary short clips. A progress reading of 100% means every clip counted in the latest scan was sampled. Short events between samples can be missed.
- With the local object detector available, a second pass checks clips showing localised movement for people. It samples twice a second for up to 30 seconds per clip and checks moving areas more closely. Routine indexing takes priority. **Coverage** shows the extra progress separately. Failed or paused checks leave the routine results searchable. Rules and history simulations keep their regular sampling schedule.
- The archive requires separate permission. Including it may read large amounts of data from the archive volume. Turning access off hides archive-only results and stops further archive analysis. This setting leaves the archive files and the recording policy alone.
- Set the default search period and the retention of live observations, outage history and alerts independently. Both default to 7 days, with choices of 1, 3, 7 and 14 days. Recording observations follow the lifetime of their source clip. A date filter can reach older indexed footage.
- For finer detail, select **Investigate** on a recording, then **Inspect this clip → Analyse clip**. This samples once per second for the first minute, replacing the automatic samples. You can also choose **Visual search → Reanalyse recordings** and find a group of up to 200 clips. Narrow the interval to reach earlier footage.

## Search

Choose an optional camera, area, date range or reference image. The default search period is seven days. For older clips, select a longer interval or open **Time range**.

- **Which camera first saw a bicycle yesterday?** searches indexed recordings from the beginning of the requested day. Select **Later samples** to continue forward.
- **When was the dog last seen?** searches indexed recordings from the end of the period. Select **Earlier samples** to continue backward.
- **When did the lights turn on?** finds sustained changes in brightness across the whole image. Try **When did the room first get dark yesterday?** for the opposite direction or **Show lighting changes** for both.
- **Show people between 7 pm and 8 pm yesterday** searches both recorded and live observations. A live observation may have no saved clip.

Use the registered name or the camera selector. For a uniquely named **Camera 12**, you can also say **cam12**, **camera twelve** or **camera #12**. Numbered Kamiru names work the same way. The number comes from the name and stays the same when you rearrange Live. If a number matches several cameras or none, choose a camera by name.

**Who was at the front door?** looks for people. A matching saved area narrows the search. Without one, check the whole-image notice and choose a camera or draw an area. The built-in detector cannot identify people.

The answer shows the matching camera and local time. Select **Open recording** to review the sample or **Edit question** to refine the search. The earliest detection depends on the search period, camera selection, recording availability, archive permission and indexing progress. Check **Coverage** if earlier recordings are still being processed.

Person searches start with likely matches. A score of 75% or more qualifies. A score from 45% to below 75% requires local movement overlapping the person. The configured detector threshold still applies. Scores are estimates. A stationary person can be missed and a fixed object can be misclassified. Choose **Include uncertain detections** to inspect all indexed matches or **Show likely sightings** to restore the filter. Select **Review 10 seconds earlier** to see what happened before a match on the shared timeline.

Lighting searches use saved scene summaries from indexed recordings. Nearby changes in the same direction on different cameras are grouped within 12 seconds. Select a group to jump to it or choose an individual camera result. The time marks a sampled transition, with several seconds of uncertainty. Daylight, exposure and a change of night mode can produce similar results. Small lamps and short flashes may be missed. The search cannot tell who operated a switch.

Select a detection before asking **Where did it go?** or **Show me five minutes before that**. Clear the conversation to remove the panel history and reset the search.

Offline parsing recognises common object, colour, motion, duration and time phrases, ISO dates, month names and clock times. A date such as **12 June** uses its most recent occurrence. You can say **between 730 and 8am**. Include am or pm or use a 24-hour time. A named weekday refers to its latest occurrence. “Last night” covers 6 pm to 6 am. A time given with “at” covers one minute. “Around” extends five minutes on either side. Check the interpreted filters above the results. Dates use the browser offset. Set manual bounds across time changes. Results cover sampled observations. A count applies to one sample. A missing detection or a similar appearance cannot establish what happened.

Choose **Draft rule** to turn a request into editable fields. For example, ask to be notified when a person stays in an area on weekdays, then adjust the duration and days. The draft stays inactive. Test it in Rules before activation. A named item can be outside the detector's classes. Try a reference and review the proposed matches.

## Visual search

- Select a camera or right-click its picture in Live and choose **Investigate**. Draw a rectangle to save a named area. Filter observations by camera, time, area, colour, class or movement. Select a result to review the original recording when available.
- **Use as reference** compares a crop with detected regions. You can also choose a detection or select a local JPEG or PNG. The server receives a resized image for this search. The photo stays out of the index.
- Place numbered cameras on the **Floor plan** and set the direction and field of view manually. **Compare** two results from different cameras. Mark a possible match, confirm it or record that the subjects differ.

The local index stores metadata such as times, bounding boxes, colour features, tracks, change scores and model versions. Core keeps current previews in memory. Protect the index as carefully as the recordings. Saved areas, the sketch and up to 250 reviews persist separately.

The detector recognises [80 object classes](detector.py). Motion, colour and similarity matches can be misleading. A lost track can mean a missed detection. Check each conclusion against the video.

## Rules and alerts

1. Open **Rules → New rule**, use **Create rule** on a live camera or **Review in Rules** on a draft. Give the rule a name and adjust the trigger, camera, hours, duration and action.
2. Select **Test history**. Check coverage, matches, gaps, suppression and sample alert times. Historical tests have no side effects. A large range is evaluated in batches, up to 14 days per test.
3. Choose **Save paused** to return later or **Enable rule** to activate it. You need a fresh test if you change the condition or the 15-minute test approval expires.

- **Schedule only** uses server time. Equal start and end times mean all day. An overnight period starts on the selected day and continues into the following morning. Adjacent periods form one continuous event.
- **Camera offline** monitors incoming video using a shared camera connection. Core waits for the configured grace period before starting any additional continuous timer. History covers monitored intervals only.
- **Image changes** uses the visual samples of the chosen camera. Select a saved area to restrict matches.
- **Object present** uses sampled object detections. Use an exact class name and minimum count. To match a stationary appearance instead, save an area in Visual search, select it here and choose **Use current area** when the item is present. You can also supply a local image. A reference replaces the object and colour filters. A reference without an area compares detected regions.

Area coordinates are copied when you select them. Check the area again after moving a camera. Use **Reanalyse recordings** in Visual search to add old area samples. Appearance is approximate and does not prove identity. The timer measures consecutive matching samples. A gap interrupts it. No samples means there is no evidence to evaluate.

## Actions and limits

Local notifications appear under the bell and in **Alerts**. All administrators share the inbox. Opening a timestamp looks for a local recording. For **Trigger recording** or **Notify and record**, first arm the same camera in [Recording](https://github.com/effishen/KamiruCho-Plugin-Recording) using Event mode. A recording request needs an available source and storage. Check the resulting clip. A failed request appears in the inbox.

A zero repeat interval sends one action per continuous event. Another action requires an observed end to the condition. Otherwise use 5 to 86,400 seconds. Offline time, service restarts and missing samples do not establish an end. Core keeps the last dispatch time across restarts. The continuous timer starts again with fresh evidence.

Core supports 48 saved rules and up to four active fixed references per camera. History tests cover up to 14 days. Live actions and historical counts may differ with sampling, missed data and recording availability. The action history holds 20–500 items, including read entries. Excluding a camera pauses its rules. Removing the plugin with data retention keeps paused rules. Remove without retention to erase its rules, monitor history and notifications. Recordings have a separate retention policy.

## AI Models

With [KamiruCho Core 0.1.0-dev.26 or later](https://github.com/effishen/KamiruCho#ai-models), enable Intelligence in **Coverage** and open the last tab, **AI Models**. The built-in engine is the default for search results, alert explanations and camera stills. Detection, indexing and rules run locally without a model account.

- Select **Add model → Local server**. Enter a private IPv4 address and port or the API base URL of an OpenAI-compatible server. Supply an API key only if required. The list of models loads automatically. You can also enter a model ID by hand.
- Prefer HTTPS with TLS 1.3. Use a trusted certificate or confirm the server's SHA-256 public key pin independently. HTTP on a private LAN needs explicit approval before lookup. Anyone with access to that traffic could read or change questions, images, replies or the API key.
- For reviewed text only, the Core launcher offers `./kamirucho.sh --prepare ai` to install Claude Code and Codex. Choose **Claude Code** or **ChatGPT via Codex** and follow the sign-in instructions. Each program has a separate private account directory. Sign out under **Cloud sign-ins** to disconnect an account and remove its saved models.
- Save up to four models and choose a default for each activity. Removing a model returns its activities to the built-in engine. Removing Intelligence erases saved profiles and server keys. Sign out before removal if you also want to disconnect a CLI account.
- Check the destination and text before sending an explanation. Only a local model with explicit image access can receive a single previewed still. AI Models never sends clips or audio. Kamiru API permissions for app-initiated questions about crops are separate. See the [app permission guide](https://github.com/effishen/KamiruCho/blob/main/KAMIRU_API.md).

## Build

Use Python 3.11 or later from a clean checkout. The output file must be new.

```sh
python3 -IB package.py KamiruCho-Plugin-Intelligence.kcp
```

The builder reports the file SHA-256 for comparison with the release asset. Only install packages from sources you trust. A checksum detects corruption and cannot identify the publisher. See [Extension API 1](https://github.com/effishen/KamiruCho/blob/main/EXTENSIONS.md).

GNU General Public License v3.0 only. See [LICENSE](LICENSE). This plugin uses the [YOLOX model format](https://github.com/Megvii-BaseDetection/YOLOX/tree/main/demo/ONNXRuntime). The upstream project by Megvii is [Apache-2.0 licensed](https://github.com/Megvii-BaseDetection/YOLOX/blob/main/LICENSE). Weights and external runtimes are obtained separately and retain their own terms.

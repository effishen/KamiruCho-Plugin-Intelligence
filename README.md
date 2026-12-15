# KamiruCho Intelligence

Search local camera observations, follow a result through time and draft rules in English. The plugin runs without a language model. You can optionally ask a private model for an additional interpretation.

## Set up

1. Use [KamiruCho](https://github.com/effishen/KamiruCho) v0.1.0-dev.12 or a compatible later Core. Run `./kamirucho.sh --prepare extensions`.
2. Open **Plugins → Add**. Review the signed package, install it and select cameras under **Assignments**. Enable **Intelligence** in **Installed**.
3. For indexed search, enable [Vision](https://github.com/effishen/KamiruCho-Plugin-Vision) for the same cameras. Give frequently used areas distinctive names. [Recording](https://github.com/effishen/KamiruCho-Plugin-Recording) supplies playback where available.

## Ask locally

Choose an optional camera, area, date range or reference image. Ask **When was the dog last seen?** or **What changed today?**. Select a timestamp to review coverage. Select a detection before asking **Where did it go?** or **Show me five minutes before that**. Clear the conversation to remove the panel history and reset the search.

Offline parsing recognizes common object, colour, motion, duration and time phrases, ISO dates and 24-hour ranges. Check the interpreted filters above the results. Dates use the browser offset. Set manual bounds across time changes. Results cover sampled observations. A count applies to one sample. A missing detection or a similar appearance cannot establish what happened.

Choose **Draft rule** to turn a request into editable fields. For example, ask to be notified when a person stays in an area on weekdays, then adjust the duration and days. The draft stays inactive. Test it in Automation before activation. A named item can be outside the detector's classes. Try a reference and review the proposed matches.

## Optional model servers

In **Optional model servers**, configure a server you control that accepts [Chat Completions](https://developers.openai.com/api/reference/resources/chat) requests. Enter a model ID and a base URL ending in `/v1`. Use a private IPv4 address with an explicit port of 443 or 1024–65535. Use TLS 1.3 for the LAN. Loopback also permits HTTP on high ports.

Core checks normal HTTPS trust by default. For a privately issued certificate, obtain the server's public key hash independently from its administrator. Supply its base64 SHA-256 SPKI digest to pin that key in place of normal certificate verification. Keep keys on the intended endpoint only.

- Saving settings does not contact the server. **Send test greeting** sends a fixed greeting request.
- Enter a prompt or review and edit the text added by **Insert last result**. **Send text only** sends that prompt and the system instruction.
- For an image-capable model, separately allow stills on its profile. **Preview still** opens a single current frame. **Send this still** sends that frame and the prompt. Previews expire after 45 seconds. The destination may retain submitted content. Never include sensitive information unless the destination is trusted.
- The model has no control of the system. Check any response against the original observations. Core never submits clips or audio through this interface. Removing Intelligence erases the saved model profiles and keys, including when other settings are kept.

## Build

Use Python 3.11 or later and OpenSSL 3.5. See [Extension API 1](https://github.com/effishen/KamiruCho/blob/main/EXTENSIONS.md) for signing keys and package limits.

```sh
python3 -IB package.py "$KEYS" KamiruCho-Plugin-Intelligence.kcp
```

GNU General Public License v3.0 only. See [LICENSE](LICENSE).

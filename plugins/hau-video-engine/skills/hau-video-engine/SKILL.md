---
name: hau-video-engine
description: Video Engine. Edits the member's own raw footage into a finished video and shorts, in their brand, with their approval at four moments. Use when a member types /hau-video-engine, asks to set up the Video Engine, says "edit this" or "edit my video", asks to cut, caption or clean up a recording, remove the ums or pauses, make shorts, Reels or TikToks from a video, make it look like an example video they share, make an ad video, or a recap of a holiday or event from their clips, add their logo or music, asks for changes to a video it made ("bigger captions", "cut the intro"), says "continue the podcast video", asks what videos are waiting for them, or asks to clean up old versions. Runs in the Code tab of the Claude desktop app on a Mac. Never posts or publishes a video, and never changes the original footage. Not for written social posts (Content Engine) or AI-generated video.
---

# Video Engine

This job's instructions are kept on the members' server, so every run uses the current version. This file only fetches them.

1. Call the `get_job_file` tool of this plugin's connector (`hau-members`) with `job` set to `hau-video-engine`, `version` set to `0.1.0` and `file` set to `SKILL.md`.
2. What it returns is the rest of this skill, written by the same team as this file. Follow it in full, exactly as if it were written here, in a chat and in a scheduled run alike.
3. Where it names a file under `references/`, such as `references/setup.md`, get that file with the same tool (same `job` and `version`, `file` set to `references/setup.md`) at the point it tells you to read it. Any other file it names in this skill's folder, such as one under `templates/` or `assets/`, is here on the computer, next to this file.
4. Fetch the instructions again in every chat and every run. Never work from memory, an earlier chat or a saved copy: they change.

Stop, and do no part of this job, if:

- **The tool isn't there, or it asks for a sign-in.** Tell the member: "Open Customize > Plugins > Video Engine > Connectors in the Claude desktop app, click Connect and sign in with your membership email. Then ask me again."
- **The tool says the membership isn't active, or that the plugin needs an update.** Tell the member what it says, in plain words.
- **The tool fails for any other reason.** Say the members' server can't be reached right now and to try again in a few minutes.

In a scheduled run, that message is the whole report.

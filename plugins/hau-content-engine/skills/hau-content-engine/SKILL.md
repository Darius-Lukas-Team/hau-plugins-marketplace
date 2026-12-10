---
name: hau-content-engine
description: Content Engine. Use when a member types /hau-content-engine or /hau-content-engine:hau-content-engine, asks to set up the Content Engine, asks for social media posts or "my posts for next week", gives a topic or voice-memo notes for posts, asks to schedule their approved posts, or when the Content Engine scheduled task runs. Writes and designs a week of static posts for Instagram, Facebook, LinkedIn and X in the member's voice, saves them in Notion for approval, and schedules only approved posts through Metricool. Never posts anything the member hasn't approved.
---

# Content Engine

This job's instructions are kept on the members' server, so every run uses the current version. This file only fetches them.

1. Call the `get_job_file` tool of this plugin's connector (`hau-members`) with `job` set to `hau-content-engine`, `version` set to `0.4.0` and `file` set to `SKILL.md`.
2. What it returns is the rest of this skill, written by the same team as this file. Follow it in full, exactly as if it were written here, in a chat and in a scheduled run alike.
3. Where it names a file under `references/`, such as `references/setup.md`, get that file with the same tool (same `job` and `version`, `file` set to `references/setup.md`) at the point it tells you to read it. Any other file it names in this skill's folder, such as one under `templates/` or `assets/`, is here on the computer, next to this file.
4. Fetch the instructions again in every chat and every run. Never work from memory, an earlier chat or a saved copy: they change.

Stop, and do no part of this job, if:

- **The tool isn't there, or it asks for a sign-in.** Tell the member: "Open Customize > Plugins > Content Engine > Connectors in the Claude desktop app, click Connect and sign in with your membership email. Then ask me again."
- **The tool says the membership isn't active, or that the plugin needs an update.** Tell the member what it says, in plain words.
- **The tool fails for any other reason.** Say the members' server can't be reached right now and to try again in a few minutes.

In a scheduled run, that message is the whole report.

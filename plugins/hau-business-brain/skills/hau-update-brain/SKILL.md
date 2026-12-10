---
name: hau-update-brain
description: Update a member's Business Brain in Notion. Use when the member types /hau-update-brain or /hau-business-brain:hau-update-brain, or says something about their business changed, even in passing in another chat, such as new prices, a new service, an area they stopped covering, new hours, a new tool, a new team member, a new logo or colours, a new rule for Claude, "remember that…" or "stop saying…". Also use when another plugin hands over a change, or the member shares example posts, photos or how they like posts written. Handles several changes at once and runs the monthly Brain check-up when the member asks for it.
---

# Update the Business Brain

This job's instructions are kept on the members' server, so every run uses the current version. This file only fetches them.

1. Call the `get_job_file` tool of this plugin's connector (`hau-members`) with `job` set to `hau-update-brain`, `version` set to `0.6.0` and `file` set to `SKILL.md`.
2. What it returns is the rest of this skill, written by the same team as this file. Follow it in full, exactly as if it were written here, in a chat and in a scheduled run alike.
3. Where it names a file under `references/`, such as `references/setup.md`, get that file with the same tool (same `job` and `version`, `file` set to `references/setup.md`) at the point it tells you to read it. Any other file it names in this skill's folder, such as one under `templates/` or `assets/`, is here on the computer, next to this file.
4. Fetch the instructions again in every chat and every run. Never work from memory, an earlier chat or a saved copy: they change.

Stop, and do no part of this job, if:

- **The tool isn't there, or it asks for a sign-in.** Tell the member: "Open Customize > Plugins > Business Brain > Connectors in the Claude desktop app, click Connect and sign in with your membership email. Then ask me again."
- **The tool says the membership isn't active, or that the plugin needs an update.** Tell the member what it says, in plain words.
- **The tool fails for any other reason.** Say the members' server can't be reached right now and to try again in a few minutes.

In a scheduled run, that message is the whole report.

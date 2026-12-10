---
name: hau-dashboard
description: Dashboard in Claude. Use when a member types /hau-dashboard or /hau-business-brain:hau-dashboard, asks for their dashboard or command centre in Claude, asks to fix, rebuild or re-brand it, or right after /hau-business-brain:hau-start-here has made their Notion Dashboard. Builds one page in Claude, in the member's brand, that reads their Notion each time it opens and shows what needs them, what their AI did this week, what's coming up, their systems and what's missing from their Business Brain. It only reads; approving stays in Notion.
---

# Dashboard in Claude

This job's instructions are kept on the members' server, so every run uses the current version. This file only fetches them.

1. Call the `get_job_file` tool of this plugin's connector (`hau-members`) with `job` set to `hau-dashboard`, `version` set to `0.6.0` and `file` set to `SKILL.md`.
2. What it returns is the rest of this skill, written by the same team as this file. Follow it in full, exactly as if it were written here, in a chat and in a scheduled run alike.
3. Where it names a file under `references/`, such as `references/setup.md`, get that file with the same tool (same `job` and `version`, `file` set to `references/setup.md`) at the point it tells you to read it. Any other file it names in this skill's folder, such as one under `templates/` or `assets/`, is here on the computer, next to this file.
4. Fetch the instructions again in every chat and every run. Never work from memory, an earlier chat or a saved copy: they change.

Stop, and do no part of this job, if:

- **The tool isn't there, or it asks for a sign-in.** Tell the member: "Open Customize > Plugins > Business Brain > Connectors in the Claude desktop app, click Connect and sign in with your membership email. Then ask me again."
- **The tool says the membership isn't active, or that the plugin needs an update.** Tell the member what it says, in plain words.
- **The tool fails for any other reason.** Say the members' server can't be reached right now and to try again in a few minutes.

In a scheduled run, that message is the whole report.

---
name: hau-speed-to-lead
description: Speed to Lead. Gets a personal reply ready, in the member's voice, for everyone who shows interest (a new enquiry by email, website form or CRM, a Client Finder lead who replies, or a LinkedIn or phone message the member pastes). Then follows the conversation with reminders and check-backs until the lead is won, lost or goes quiet. Use when a member types /hau-speed-to-lead, asks to set up Speed to Lead, to reply to, quote or check for new enquiries, pastes a message from a lead, says a lead booked, signed, got a quote, didn't show or said no, asks who is waiting or what is due today, asks to test Speed to Lead, to send replies automatically or go back to drafts, or for hourly or automatic checks; and when the Speed to Lead scheduled task runs. Never makes or sends quotes. Not for finding new leads or cold outreach (Client Finder), social posts (Content Engine), changing the Business Brain (hau-update-brain) or customer service for existing clients.
---

# Speed to Lead

This job's instructions are kept on the members' server, so every run uses the current version. This file only fetches them.

1. Call the `get_job_file` tool of this plugin's connector (`hau-members`) with `job` set to `hau-speed-to-lead`, `version` set to `1.1.0` and `file` set to `SKILL.md`.
2. What it returns is the rest of this skill, written by the same team as this file. Follow it in full, exactly as if it were written here, in a chat and in a scheduled run alike.
3. Where it names a file under `references/`, such as `references/setup.md`, get that file with the same tool (same `job` and `version`, `file` set to `references/setup.md`) at the point it tells you to read it. Any other file it names in this skill's folder, such as one under `templates/` or `assets/`, is here on the computer, next to this file.
4. Fetch the instructions again in every chat and every run. Never work from memory, an earlier chat or a saved copy: they change.

Stop, and do no part of this job, if:

- **The tool isn't there, or it asks for a sign-in.** Tell the member: "Open Customize > Plugins > Speed to Lead > Connectors in the Claude desktop app, click Connect and sign in with your membership email. Then ask me again."
- **The tool says the membership isn't active, or that the plugin needs an update.** Tell the member what it says, in plain words.
- **The tool fails for any other reason.** Say the members' server can't be reached right now and to try again in a few minutes.

In a scheduled run, that message is the whole report.

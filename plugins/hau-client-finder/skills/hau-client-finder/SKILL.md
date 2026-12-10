---
name: hau-client-finder
description: Client Finder. Finds new clients or referral partners for the member's business, with a real reason to get in touch, and writes first messages in their voice. Use when a member types /hau-client-finder, or asks to set up the Client Finder, to find clients, leads, prospects or referral partners, for more leads, for a first message or a follow-up to a lead, to redo a lead's message, when a lead says no or asks for their details to be deleted, to send or email their approved leads, who they may cold email (sole traders, another country), which mailbox their outreach goes out from, to add their leads to their CRM (HubSpot, GoHighLevel or any other), for a weekly or automatic run, or where their lead list is; and when the Client Finder scheduled task runs. Nothing is sent without the member's approval in Notion. Not for social posts (Content Engine), replies to new enquiries (Speed to Lead) or changing the Business Brain (hau-update-brain).
---

# Client Finder

This job's instructions are kept on the members' server, so every run uses the current version. This file only fetches them.

1. Call the `get_job_file` tool of this plugin's connector (`hau-members`) with `job` set to `hau-client-finder`, `version` set to `1.3.0` and `file` set to `SKILL.md`.
2. What it returns is the rest of this skill, written by the same team as this file. Follow it in full, exactly as if it were written here, in a chat and in a scheduled run alike.
3. Where it names a file under `references/`, such as `references/setup.md`, get that file with the same tool (same `job` and `version`, `file` set to `references/setup.md`) at the point it tells you to read it. Any other file it names in this skill's folder, such as one under `templates/` or `assets/`, is here on the computer, next to this file.
4. Fetch the instructions again in every chat and every run. Never work from memory, an earlier chat or a saved copy: they change.

Stop, and do no part of this job, if:

- **The tool isn't there, or it asks for a sign-in.** Tell the member: "Open Customize > Plugins > Client Finder > Connectors in the Claude desktop app, click Connect and sign in with your membership email. Then ask me again."
- **The tool says the membership isn't active, or that the plugin needs an update.** Tell the member what it says, in plain words.
- **The tool fails for any other reason.** Say the members' server can't be reached right now and to try again in a few minutes.

In a scheduled run, that message is the whole report.

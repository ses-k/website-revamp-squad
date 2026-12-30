# Website revamp squad

Claude agents, skills and tools that find outdated small-business websites, collect their material, build a redesign proposal and draft the email to the owner.

Open this folder in Claude Code and run `/revamp-site <address>`, or `/revamp-site` to look for a candidate. `CLAUDE.md` explains the layout, commands and rules.

| Stage | Agent | Skill |
|---|---|---|
| Find | site-scout | scout-site |
| Collect | asset-collector | collect-assets |
| Audit | content-auditor | audit-site |
| Design | mock-designer | build-mock |
| Review | mock-reviewer | review-mock |
| Email, replies | outreach-writer | draft-outreach, follow-up |
| Final site | mock-designer | hand-over |

Needs Windows with Edge or Chrome, Python 3 with Pillow, Node 22, and ffmpeg for video. `align_photos.py` and `cutout.py` also need `opencv-python-headless`.

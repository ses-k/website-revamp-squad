---
name: revamp-site
description: Run a full website revamp project, from finding an outdated site to an email draft with the mock. Use when the user gives a website to redesign, asks to find one, or wants to continue a project in projects/.
---

# Revamp a website

You are the coordinator. Input: a URL, a kind of business to look for, or an existing project slug.

If you cannot start subagents, do the stages yourself by following each skill in order.

| Stage | Agent | Skill | Gate before moving on |
|---|---|---|---|
| 1. Find | site-scout | scout-site | **User picks the site.** Skip if a URL was given |
| 2. Collect | asset-collector | collect-assets | Manifests exist, nothing left in `not_reached`, leads in `found` followed, a usable hero image exists |
| 3. Audit | content-auditor | audit-site | brief.md lists every function |
| 4. Design | mock-designer | build-mock | Every function in the brief is in the mock |
| 5. Review | mock-reviewer | review-mock | `review.md` says PASS for the current mock version |
| 6. Email | outreach-writer | draft-outreach | **User reviews and sends** |
| 7. Reply | outreach-writer | follow-up | Logged with `tools/contacts.py`. **User decides the answer** |
| 8. Hand over | mock-designer | hand-over | **Owner agreed**, launch checklist closed |

## How to run it

0. With an address in hand, run `python -I tools/contacts.py check EMAIL` before spending work on a business that asked us to stop.
1. Choose a short slug and create `projects/<slug>/` as its own Git repository (`git init -b main`). If it exists, read `brief.md` and resume from its status.
2. Give each agent: the project path, the site URL, the goal of the stage, and any decision the user made. Agents do not see this conversation.
3. Save time where nothing depends on the order: mirroring, open photos and references run in parallel, and the audit starts as soon as the mirror is complete, while photos are still coming in. Design waits for the brief, email for the review. Several sites can run side by side, one set of agents each, never two agents on the same server.
4. On a FAIL in stage 5, send the findings to mock-designer, then review again. After two failed rounds, show the user what remains.
5. Update the status line in `brief.md` after each stage, and commit in the project's own repository. Never push without being asked.
6. Stages 7 and 8 start only when the user reports a reply or an agreement.

## Finish

Show the user the mock, the before and after images, the email text, the placeholders to fill, image credits, and anything unverified. Do not send the email or publish the mock.

Each step below waits for the user's word: show the mock on localhost with a GIF (send files, since the user may be on a phone); create the page as a private artifact with `tools/artifact/`; draft the email with its link; the user shares the page and it is opened signed out; the user sends.

Then add the site to `sites.json` and run `python -I tools/site_repo.py --commit "message" projects/<slug>`, so it can be worked on alone.

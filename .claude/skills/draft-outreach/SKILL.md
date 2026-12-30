---
name: draft-outreach
description: Write the email that presents a revamp mock to a business owner and package it as an unsent draft. Use after a mock passes review.
---

# Draft the outreach email

First run `python -I tools/contacts.py check EMAIL`. If it says NO, stop and tell the user.

Write `projects/<slug>/email/email.md`: a `To:` line, a `Subject:` line, a blank line, then plain text in the owner's language.

- Under 200 words. Who you are, what you noticed, what you made, what is attached, one easy question.
- Mention something true and specific about the business. Be kind about the current site: someone may be proud of it.
- Say that the mock is unofficial, and that everything they have today is kept.
- Say which photos need their approval or better originals.
- No fake urgency, no invented results such as "you are losing 40% of customers", no price unless the user gave one.
- Say they can ask not to be contacted again. Leave `[placeholders]` for the sender's name and contacts.

## Package

1. `preview.pdf`: before and after, the full page, and mobile. Take images with `tools/screenshot.py`, then `python -I tools/make_preview.py preview.pdf "Label=image.png" ...`. Screenshot the mock through its `file:///` address: the preview server can drop images under parallel requests. Look at every page before attaching it. This is what most owners will open.
2. The mock itself: a link if the user approved publishing it (for example a Claude artifact, which only its owner can make public). Otherwise one HTML file: `python -I tools/bundle_mock.py MOCK_DIR proposta.html`. Do not attach a zip: Gmail rejects zips containing `.js`.
3. `demo.gif`, a smooth walkthrough showing how to use the mock. The user wants it as close to 60 fps as possible; GIF tops out at 50: `node tools/film.mjs URL OUT_DIR 1100 690 --steps steps.json --fps 50 --gif demo.gif`. Smooth GIFs are large (roughly 0.4 MB per second), so show 10 to 12 seconds of the best moments and aim for under 5 MB. Recording that takes about a minute; run it in the background. Example steps, to be shortened: `examples/gif-steps.json`.
4. `python -I tools/make_draft.py projects/<slug> projects/<slug>/email/preview.pdf projects/<slug>/email/demo.gif`. Keep it under 10 MB. It runs `check_email.py` first and makes no draft when the review is missing or out of date, a placeholder is left, the address is not in the brief, the text is too long, or the owner was already contacted. Fix the cause; do not build the draft another way. For a copy to the user's own inbox, put their address in `To:` and add `--test`; put the owner's address back afterwards.

Claude artifacts start private. The user shares the artifact, someone opens it signed out, and only then pass `--links-opened`. **Never send.** Remind the user that rules on unsolicited business email vary by country, and to send it once, individually.

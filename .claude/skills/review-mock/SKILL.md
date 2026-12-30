---
name: review-mock
description: Test a revamp mock before it is shown to anyone and record the result in review.md. Use after building or changing a mock.
---

# Review the mock

1. **Run the automatic check:** `node tools/check_mock.mjs projects/<slug>`. It covers the notice, `noindex`, outside requests, script errors, broken images, sideways scroll at 375/768/1440, contrast, labels, alt text, image origins, credits, and that forms send nothing. Details are in `review-auto.json`. Look yourself at anything marked LOOK.
2. **Functions:** serve the `mocks` preview and exercise every item on the brief's list, in every language. Submit forms empty, invalid and valid.
3. **Look:** screenshots at 375, 768 and 1440 px: `python -I tools/screenshot.py <url> <out.png> 1440 900`. With motion, look at frames through the whole scroll with `tools/film.mjs`.
4. **Keyboard:** reach and use everything with the keyboard only, focus always visible, dialogs close with Escape.
5. **Facts:** compare every name, number, hour and claim with the brief. Anything unsourced is a failure.
6. **Rights:** open a few entries of `imageOrigins` and confirm they are right. A declared origin is a claim, not proof.

Any failure in the automatic check or in 2, 5 or 6 means FAIL. Do not edit the mock.

## Record it

Write `projects/<slug>/review.md`, replacing the previous one. The first lines are read by a script; copy the version from the check's output:

    Result: PASS
    Mock version: <16 characters>
    Reviewed: <date>

Then a line for each check above with what you did and saw, findings by severity (file, steps, evidence), and **Not checked** with the reason. No email draft can be made without a PASS for the current version, and any change to the mock needs a new review. Never write PASS for a check that did not run.

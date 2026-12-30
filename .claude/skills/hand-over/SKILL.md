---
name: hand-over
description: Turn an approved mock into the real website files and a launch checklist. Use only after the owner has agreed and the user asks for the final site.
---

# Hand over the site

Start only when the user confirms the owner agreed. Record who agreed, when and to what in `brief.md`.

Work in `projects/<slug>/site/`, a copy of `mock/`. The mock stays as it was approved.

## Before the site can be real

Each item needs an answer from the owner. Keep them as a checklist in `projects/<slug>/launch.md`, and leave open items visibly open.

- [ ] Every point under "To confirm with the owner" in the brief
- [ ] Texts, names and hours approved; suggestions accepted or removed
- [ ] Rights: written permission for their photos, originals where ours are small, open-licence credits kept or photos replaced
- [ ] Forms: where enquiries go and which service handles them. Test with the owner's agreement
- [ ] Privacy and cookie text reviewed by the owner or their adviser; it matches what the site really does
- [ ] Domain, hosting and email: who has access. Email on the same domain must keep working
- [ ] A full copy of the current site is kept (`assets/original-site` on the studio computer; Git has only its `manifest.json`)

## Build

1. Remove the proposal notice and `noindex` only in `site/`, and only once the owner approved going live.
2. Real titles, descriptions, `lang`, canonical address, sitemap, favicon, share image, and `LocalBusiness` data using facts from the brief.
3. **Old addresses:** list every page in the mirror's `manifest.json` and map each to its new place in `redirects.csv` (`old,new`). Search engines and printed material still point there. Nothing may end in a 404.
4. Test like a mock (`review-mock`), except that the notice and `noindex` checks are expected to fail in `site/`, and forms are tested against the owner's chosen service.

## Deliver

`site/`, `redirects.csv`, `launch.md`, and `GUIDE.md`: one page in the owner's language on how to change hours, texts and photos, and who to call.

Never publish, change DNS, or enter anyone's passwords. The user or the owner does that. After launch, check that pages, redirects and forms work, and record it.

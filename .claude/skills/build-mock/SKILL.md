---
name: build-mock
description: Design and build a redesign mock in plain HTML, CSS and JavaScript. Use when brief.md and assets are ready, or to change an existing mock.
---

# Build the mock

## Design

- Look at the photos before choosing anything. Take colours from the place (a door, a sign, a product) and a typeface close to its own lettering.
- One strong real photo in the first screen, with what the business does, where it is, and one main action.
- Avoid the generic look: identical bordered cards, gradients, icon rows, slogans that would fit any shop.
- Write plainly in the business's language, using facts from the brief. Translate every string if the site has more than one language.

## Build

- `mock/index.html`, `style.css`, `app.js`, `img/`, `fonts/`. No framework, no build step, nothing loaded from another server.
- Convert images to WebP with Pillow at the size shown. Never enlarge a small photo to fill a screen; ask the owner for the original.
- Self-host open-licence fonts as woff2.
- Every item on the brief's function list must work. Replace dead browser features with what works today and keep the intent.
- New ideas are welcome if they present existing facts better. Label them as suggestions.

## Always

- List in `projects/<slug>/image-sources.json` every image that is not simply a resized photo from the current site: `{"hero-*": {"from": "assets/commons/File.jpg"}, "gear.webp": {"own": "drawn by us"}}`. Then run `node tools/check_mock.mjs projects/<slug>` and fix what fails before handing over to review.
- Notice at the top that this is a proposal, `noindex`, and forms that validate but send nothing and say so.
- Photo credits with author and licence in the footer.
- Works at 375 px, by keyboard, and with reduced motion. Text contrast at least 4.5:1. Alt text on meaningful images.

## Extra tools

- `tools/align_photos.py`: line up two photos of one place so one dissolves into the other
- `tools/cutout.py`: lift a product off a plain background
- `tools/film.mjs`: scroll the page in a real browser, capture frames at any size, or record a video

`examples/scroll-effects.js` has working patterns: pinned scroll scene, close-up that follows the pointer, WebGL material, morphing dialogs.

## Motion

- One signature moment drawn from the business, then small supporting effects. Each should show something about the product.
- Keep it in a separate layer: the page must be complete with reduced motion or without the effects.
- Hover needs a touch equivalent. Animate only transform, opacity and clip-path, in one frame loop that stops when idle.
- Look at frames through the whole scroll, on desktop and phone. Blank or half-covered frames only show up there.
- The user likes ambitious effects in the style of Apple or Nord product pages, as long as they work on phones. Not wanted: numbering labels that add nothing, and objects flying around as a gimmick.

Before installing anything else, tell the user what and why.

---
name: collect-assets
description: Collect everything public about a business, such as its whole website, images, video, audio, documents, open-licence photos and references, with source and licence. Use when building the asset library for a revamp.
---

# Collect assets

The goal is completeness: every page, image, video, sound and document. Choosing comes later.

1. **Mirror the site**, in the background: `python -I tools/scrape_site.py <url> projects/<slug>/assets/original-site`. It covers subdomains, sitemaps, CDN media, full-size versions of thumbnails, and files lost from the site but kept by the Wayback Machine. Run it again to continue; finished files are kept. Small sites get `--workers 1`: one went down during our crawl with 5. If links loop or a calendar never ends, stop and set `--max-files`; do not start again without it.
2. **Read the result** in `manifest.json`:
   - `not_reached`: run again. `errors`: 404s are dead links on the site; look into anything else.
   - `found`: emails, phones, social pages and embedded videos. Follow each lead: a business's own channel often has the best material.
   - `archive`: says whether the Wayback Machine answered. If it is blocked on this network, report it; the user can run the same command elsewhere.
   - Images built by scripts may be missing. If a page shows something the mirror lacks, open it in the browser, find the file's address, and fetch that page's address with the same tool.
3. **Other sites of the business:** a second domain gets its own folder, `assets/original-site-<name>`.
4. **Video:** files on the site are downloaded. YouTube and Vimeo videos are not: list their addresses in the brief, embed or link them, and ask the owner for the originals.
5. **Openly licensed photos:** `python -I tools/commons_category.py "Category:<name>" projects/<slug>/assets/commons --depth 2`, then again with search words instead of a category: the business, the street, the building, the town, the craft. Files we may not use are skipped.
6. **References:** search widely for press, tourism, blog, social and directory pages, in every language that fits. List them in `assets/web-references/pages.txt`, then `python -I tools/collect_images.py projects/<slug>/assets/web-references/pages.txt projects/<slug>/assets/web-references --match "<name words>"`. Start a line with `all ` to keep every large image on that page. It adds to the same folder.
7. **Look at everything:** `python -I tools/contact_sheet.py <folder> <scratchpad>/sheet.jpg`, then read the image. Note or remove unrelated photos.

Thorough does not mean forcing. The tool backs off when a server is overloaded, because pushing on loses files. If a site refuses (403 on everything), report it: no logins, disguises, proxies or CAPTCHA solving.

| Folder | Use in the mock |
|---|---|
| original-site | Yes, it is the business's own |
| commons | Yes, with author and licence credited. Avoid photos where people are recognisable |
| web-references | No. Colour, light and detail inspiration only |

---
name: scout-site
description: Find live but outdated business websites that publish a contact email. Use when looking for a redesign candidate.
---

# Scout for a site

Search engines rarely surface old sites, so test domains directly.

1. List 50 to 150 small businesses of the requested kind and country. Good sources: historic shop directories, trade associations, municipal and tourism listings.
2. Put their domains in a text file in the scratchpad and run `python -I tools/scout.py domains.txt`.
3. Open the top five and check each one:
   - Live: pages load, and the business appears to be operating.
   - Contact: an email on its own site. Note the page.
   - Dated: fixed width, tables, image menus, no mobile layout, Internet Explorer effects.
   - Suitable: a clear identity, worthwhile images, and a small enough scope.
4. Look for risks: a recent agency credit, a new site on another domain, a business that closed.

Skip businesses we already wrote to (`python -I tools/contacts.py list`), sites of private individuals, and sites whose only problem is taste.

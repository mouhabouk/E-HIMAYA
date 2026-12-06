# Awareness booklets

Printed booklets offered for download in the citizen app (emergency centre) and in the institutions' space of the
portal (Yamen, 2026-12-06; additions/47-community-booklet).

| Key | Booklet | Pages |
|---|---|---|
| `community` | «شركاء في الوقاية»: community and institutional participation, with the «سلامتي» unit | 35 |
| `facilitator` | «دليل الميسّر»: the facilitator's role, tasks, session plans, programmes and forms | 21 |

The method follows the WHO Eastern Mediterranean office's «Community-based initiatives training manual» (Cairo, 2012);
the text is written anew for prevention and safety, and the booklets say they are not a WHO publication.

* Sources: `community.html`, `facilitator.html`, `style.css` (design system: royal blue, IBM Plex Sans Arabic, A5).
* Build: `node scripts/booklets/build.js` writes `services/api/app/modules/content/booklets/*.pdf`.
* Served by `GET /api/v1/booklets` and `GET /api/v1/booklets/{community,facilitator}`
  (`services/api/app/modules/content/booklets.py`). Each booklet is a button of the catalogue page
  `citizen_booklets`, under the axis `idea.awareness_booklets`: the administrator hides one booklet or both for a role,
  an account or everyone from the permissions page.
* A new booklet: its HTML here, its key in `build.js`, its entry in `BOOKLETS` (booklets.py), its button in the
  catalogue, and its line in the buttons table.

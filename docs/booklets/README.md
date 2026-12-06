# Awareness booklets

Printed booklets offered for download in the citizen app (emergency centre) and in the institutions' space of the
portal (Yamen, 2026-12-06; additions/47-community-booklet).

| Key | Booklet | Pages |
|---|---|---|
| `community` | «شركاء في الوقاية»: community and institutional participation, what to do in an accident (unit 4), the «سلامتي» unit | 53 |
| `facilitator` | «دليل الميسّر»: the facilitator's role, tasks, session plans, programmes and forms | 21 |

The method follows the WHO Eastern Mediterranean office's «Community-based initiatives training manual» (Cairo, 2012);
the text is written anew for prevention and safety, and the booklets say they are not a WHO publication.

* Sources: `community.html`, `facilitator.html`, `style.css` (design system: royal blue, IBM Plex Sans Arabic, A5).
* Unit 4 («عند وقوع حادث: ماذا أفعل؟») is generated, never edited by hand: `python3 scripts/booklets/advice.py` writes it
  between the `advice:begin`/`advice:end` marks from the system's own advice, `services/api/seed/safety_tips.json` (by
  hazard) and `apps/mobile/assets/emergency_guide.json` (first aid, the emergency centre of the app). An item the doctor
  has not validated yet carries the amber [SIM] badge; `--check` fails when the booklet lags behind its sources.
* Build, two editions from the same HTML: `node scripts/booklets/build.js` writes the printed PDFs and
  `python3 scripts/booklets/word.py` (python-docx, beautifulsoup4) the Word files, right to left, with the design
  system's colours and IBM Plex Sans Arabic embedded, both in `services/api/app/modules/content/booklets/`.
* Served by `GET /api/v1/booklets` and `GET /api/v1/booklets/{community,facilitator}` (`?format=docx` for Word)
  (`services/api/app/modules/content/booklets.py`). Each booklet is a button of the catalogue page
  `citizen_booklets`, under the axis `idea.awareness_booklets`: the administrator hides one booklet or both for a role,
  an account or everyone from the permissions page.
* A new booklet: its HTML here, its key in `build.js`, its entry in `BOOKLETS` (booklets.py), its button in the
  catalogue, and its line in the buttons table.

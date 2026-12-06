# End-of-phase update (standing rule)

**Rule (Yamen, 2026-10-24):** at the end of every phase, not after each element, the following five deliverables are
brought up to date together with the phase report and `docs/versions.md`:

| Deliverable | Output | Source to edit and how to rebuild |
|---|---|---|
| Design reference (colours and codes, icons, frames and shapes, fonts, sources and download links) | `docs/design-reference.html` | `python3 docs/deliverables/design-reference.py` from the repo root; it reads the tokens in `apps/mobile/lib/core/ui/tokens.dart`, the icons in `apps/dashboard/src/components/Icon.tsx` and the mobile `Icons.*` in use |
| UML diagrams (context, interactions, architecture, use case, class, sequence, state) | `e-Himaya_Diagrammes_UML.docx` / `.pdf` and `e-Himaya_UML_sources.zip` in the project files (`diagrams/`) | `docs/deliverables/uml/src/*.puml` (PlantUML), then `node docs/deliverables/uml/build.js <out.docx>` with the PNGs in `out/` next to it |
| Project description, written to serve as the specification (cahier des charges): requirements with ID, priority, status and phase; NFR; technical requirements; acceptance criteria; decisions; roadmap | `e-Himaya_Description_V<n>.docx` / `.pdf` in the project files (`spec/`) | `docs/deliverables/description/content.js`, then `node docs/deliverables/description/build.js <out.docx>`; bump the version, keep the previous one |
| Specification chapters | same document as above | requirement statuses move from "approved" to "done" when the phase delivers them |
| Presentation for senior officials (Arabic, 15 slides with «every body a partner», speaker notes) | `e-Himaya_Presentation.pptx` / `.pdf` in the project files (`presentation/`) | `docs/deliverables/presentation/`: `npm install pptxgenjs sharp`, `node prep.js` (icons in `icons/` from Material Symbols, screenshots from `docs/phase-ui/`), then `node build.js <out.pptx>`; update the progress, quality and roadmap slides |

Checklist at the end of a phase:

1. New or changed requirements: statuses, phase column, counts (API operations, tests, migrations), roadmap row.
2. New flows, entities or actors: the matching use-case, class and sequence diagrams; a new diagram when a flow is new.
3. New colours, icons, components or fonts: the design reference regenerated.
4. Presentation: phases done, test counts, measured figures, roadmap and what is needed from the Office.
5. The version history line in each document says what changed and in which phase.
6. Files copied to the project files and linked in the phase report.
7. A new tool, version, setting or service: the install guides `docs/install-guide.md` and `docs/install-guide-wsl.md` (and their copies in `guide/`),
   and deferred items moved in or out of `docs/backlog.md`.
8. The system map of the «تطوير النظام» menu regenerated: `python3 -I scripts/repo_map.py . services/api/app/modules/devtools/repo_map.json`
   (`docs/dev/repo-map.md`).
9. The living references rebuilt in one run (Yamen, 2026-11-13): `scripts/refresh-all.sh <out>` on a migrated
   local database. It writes the request tracker, the mind maps of each phase, the UI reference workbook
   (`ehimaya-ui-reference.xlsx`), the relational model (DBML, draw.io, PNG, Word and PDF, also written back to
   `docs/data-model/`), the spider web of surfaces, screens, server modules and tables, and the flowchart atlas
   in six chapters (Yamen's order: the citizen app; the central room, the command board and the staff app; inspections,
   prevention and the portal; fleet and personnel; the mother system; positioning, smoke detection and the rest), with
   every screen, tab and window of the dashboard, the portal and both apps, and one «الترابط» card per chapter, plus the same atlas as a
   book (`atlas/atlas.pdf`, scripts/atlas/pdf.py: cover, contents with page numbers, one page per card). Republish each one to its artifact and copy them to
   `tracking/`, `guides/`, `database/model/` and `atlas/` in the project files. New `docs/versions.md` items join
   the tracker and the mind maps on their own; a request that changes status is edited in
   `scripts/tracking/requests.py`, and the texts of the atlas are in `scripts/atlas/content.py` (dashboard), `apps_content.py` and
   `apps_catalog.py` (portal and apps) and `chapters.py` (chapters and links). Standing rule: these references are
   rebuilt automatically at every phase end, so they follow development without hand edits.
   The menu (4 blocks, 20 systems) has one source, `apps/dashboard/src/menu/menu.json`: the workbook's «القائمة»
   sheet, the atlas groups, the web's screens and the menu's mind maps read it, and the run stops first if the menu
   and the screens drifted apart (`scripts/menu/check.py`, also in CI). After editing it, `python3 scripts/menu/sync.py`.

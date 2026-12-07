#!/usr/bin/env bash
# Rebuilds every living reference of the project in one run (Yamen, 2026-11-13), so they follow the work:
#
#   requests-tracker.html     the request tracker (scripts/tracking/build.py)
#   mindmaps.html             one mind map per phase (scripts/tracking/mindmap.py)
#   mindmaps-deck.html        the same mind maps as a presentation, written by the same run
#   mindmaps.pptx, mindmaps-day.pptx, fonts/
#                             the same deck in PowerPoint, native shapes and animations, in the style of the algorithm
#                             page: night and day with a switch, and the day set alone; with the font files to
#                             install (scripts/tracking/mindmap-pptx.mjs, last step)
#   ehimaya-ui-reference.xlsx the workbook of every element of every surface (scripts/ui_reference/build.py)
#   model/                    the relational model: DBML, draw.io, PNG, Word (docs/deliverables/data-model)
#   web.html                  the spider web surfaces → screens → server modules → tables (scripts/atlas/web.py)
#   atlas/                    the flowchart atlas in chapters: the dashboard, the portal and both apps with every tab and
#                             window, and the links between each app and the dashboard (scripts/atlas/run.sh), and the
#                             same atlas as a printed book, atlas/atlas.pdf (scripts/atlas/pdf.py)
#   atlas.pptx, atlas-day.pptx
#                             the atlas as a deck in the same template: each card's flowchart playing step by step
#                             beside its functional card, its screenshot on click (scripts/atlas/atlas-pptx.mjs)
#   approved-guide.html, approved-guide.pdf
#                             the approved guide to build and run the system from zero: the install steps, the phases,
#                             every tool with its version, licence, cost and download link, then the commands of the install
#                             guides (scripts/guide/build.py)
#   operator-guides/          the six operator guides of the national platform, each in PDF and Word: procedures from day
#                             one to the platform in service, the system (glossary and one card per component), the
#                             commands of every phase, and troubleshooting (§19 of the install guide, taken as it is),
#                             the committee demonstration on a personal laptop, and the DMZ deployment (§20)
#                             (scripts/operator_guides/build.py, sources in docs/operator-guides/)
#   user-guides/             the user guides, each in PDF and Word: one per role of the code (27) and one per party
#                             that uses the system (citizen, institution, inspector, commander, committees, operations
#                             room, partners, services, administration, oversight); each role's screens, tabs and buttons
#                             are read from the permissions catalogue, with the atlas screenshots when the atlas ran
#                             (scripts/user_guides/build.py, sources in docs/user-guides/)
#   sim-guide.html            the guide to the [SIM] data and how each item becomes real, with what is still [SIM] in
#                             the database (scripts/sim_guide/build.py); docs/sql/sim-guide.md is rewritten with it
#
# The menu's 4 blocks and 20 systems come from one file, apps/dashboard/src/menu/menu.json (Yamen 2026-11-13): the
# workbook's «القائمة» sheet, the atlas's groups, the web's screens and the menu's mind maps all read it, so a change
# there shows everywhere on the next run. The run stops first if the menu and the screens drifted apart.
#
#   scripts/refresh-all.sh <out-dir> [--no-atlas]
#
# The atlas alone also builds on GitHub (Actions → Atlas → Run workflow, .github/workflows/atlas.yml), where its two-hour
# run is not cut short; its book and decks are in the run's artifact e-himaya-atlas.
#
# Needs what the API tests need (a migrated local database in DATABASE_URL and MIGRATION_DATABASE_URL,
# services/api/.venv), plus openpyxl, Graphviz, docs/deliverables/node_modules and, for the atlas,
# apps/dashboard/node_modules, apps/portal/node_modules and Playwright's Chromium; Flutter (on PATH or in FLUTTER) for the
# two mobile apps, whose screens are skipped otherwise. The tables, schemas and relations are counted on that
# database. The DBML and draw.io files are also written back to docs/data-model/ so the repository keeps them.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=$(mkdir -p "${1:?usage: refresh-all.sh <out-dir> [--no-atlas]}" && cd "$1" && pwd)
ATLAS=${2:-}
PY="$ROOT/services/api/.venv/bin/python"
DB=${MIGRATION_DATABASE_URL:-${DATABASE_URL:?DATABASE_URL is needed}}
DB=${DB/+asyncpg/}

# Tools checked first, with the one-line fix (docs/install-guide-wsl.md §9, «دعم تقني: أدوات المراجع الحية»).
missing=""
command -v dot >/dev/null || missing="$missing graphviz"
command -v node >/dev/null || missing="$missing node(nvm install 22)"
command -v soffice >/dev/null || echo "note: LibreOffice missing, the Word files will not be turned into PDF (sudo apt install -y libreoffice-writer-nogui)"
command -v pandoc >/dev/null || echo "note: pandoc missing, the operator guides (PDF and Word) are skipped (sudo apt install -y pandoc)"
command -v plantuml >/dev/null || echo "note: PlantUML missing, the UML diagrams (docs/deliverables/uml) cannot be rendered (sudo apt install -y plantuml default-jre-headless)"
if [ -n "$missing" ]; then
  echo "missing:$missing — see docs/install-guide-wsl.md §9 «دعم تقني»: sudo apt install -y graphviz plantuml default-jre-headless libreoffice-writer-nogui" >&2
  exit 1
fi

echo "0/6 menu: one source, every screen reached"
python3 "$ROOT/scripts/menu/sync.py" --check
python3 "$ROOT/scripts/menu/check.py"
echo "0/6 [SIM] guide: every simulated source of the migrations is in the guide"
python3 "$ROOT/scripts/sim_guide/build.py" --check

echo "0/6 operator guides: every install script, service and § is known to them"
python3 "$ROOT/scripts/operator_guides/build.py" --check

echo "0/6 user guides: every role of the code has its guide"
python3 "$ROOT/scripts/user_guides/build.py" --check

echo "1/6 backend dump"
(cd "$ROOT/services/api" && "$PY" ../../scripts/ui_reference/backend_dump.py >"$OUT/backend.json")

echo "2/6 request tracker and mind maps"
python3 "$ROOT/scripts/tracking/build.py" "$OUT/requests-tracker.html"
python3 "$ROOT/scripts/tracking/mindmap.py" "$OUT/mindmaps.html"

echo "3/6 UI reference workbook"
python3 "$ROOT/scripts/ui_reference/build.py" --backend "$OUT/backend.json" --out "$OUT/ehimaya-ui-reference.xlsx"

echo "4/6 relational model"
mkdir -p "$OUT/model"
python3 "$ROOT/docs/deliverables/data-model/extract.py" "$DB" "$OUT/model"
(cd "$ROOT/docs/deliverables" && [ -d node_modules ] || npm install --no-audit --no-fund >/dev/null)
node "$ROOT/docs/deliverables/data-model/build.js" "$OUT/model" "$OUT/model/e-Himaya_Modele_Relationnel.docx"
command -v soffice >/dev/null && (cd "$OUT/model" && soffice --headless --convert-to pdf e-Himaya_Modele_Relationnel.docx >/dev/null 2>&1 || true)
cp "$OUT/model/e-Himaya_Database.dbml" "$OUT/model/e-Himaya_Database.drawio" "$ROOT/docs/data-model/"

echo "5/6 spider web"
python3 "$ROOT/scripts/atlas/web.py" --xlsx "$OUT/ehimaya-ui-reference.xlsx" --backend "$OUT/backend.json" --out "$OUT/web.html"

echo "5b/6 [SIM] data guide"
python3 "$ROOT/scripts/sim_guide/build.py" --html "$OUT/sim-guide.html"

echo "5c/6 approved guide, from Ubuntu to the system in service"
python3 "$ROOT/scripts/guide/build.py" "$OUT" --pdf

echo "5d/6 operator guides: procedures, system, commands, troubleshooting (PDF and Word)"
python3 "$ROOT/scripts/operator_guides/build.py" "$OUT"

if [ "$ATLAS" != "--no-atlas" ]; then
  echo "6/6 flowchart atlas"
  "$ROOT/scripts/atlas/run.sh" "$OUT/atlas"
else
  echo "6/6 flowchart atlas skipped"
fi
echo "7/7 mind maps deck in PowerPoint, with the atlas screenshots on the element cards when the atlas ran"
node "$ROOT/scripts/tracking/mindmap-pptx.mjs" "$OUT/mindmaps-deck.html" "$OUT/mindmaps.pptx" "$OUT/atlas/shots"
DECK_SETS=day node "$ROOT/scripts/tracking/mindmap-pptx.mjs" "$OUT/mindmaps-deck.html" "$OUT/mindmaps-day.pptx" "$OUT/atlas/shots"
if [ -f "$OUT/atlas/index.html" ]; then
  echo "7b/7 flowchart atlas deck in PowerPoint (night and day, and the day set alone)"
  node "$ROOT/scripts/atlas/atlas-pptx.mjs" "$OUT/atlas" "$OUT/atlas.pptx"
  DECK_SETS=day node "$ROOT/scripts/atlas/atlas-pptx.mjs" "$OUT/atlas" "$OUT/atlas-day.pptx"
fi
echo "8/8 user guides: one per role and one per party (PDF and Word), screens from the permissions catalogue"
(cd "$ROOT/services/api" && "$PY" ../../scripts/user_guides/screens.py)
python3 "$ROOT/scripts/user_guides/build.py" "$OUT" --shots "$OUT/atlas/shots"
echo "done → $OUT"

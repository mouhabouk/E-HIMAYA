"""Build the Word (.docx) edition of the awareness booklets from their HTML source.

The PDF (scripts/booklets/build.js) and the Word file come from the same HTML in docs/booklets/, so the two editions
never differ. The Word file is right-to-left, uses the design system's colours, and embeds IBM Plex Sans Arabic so it
opens with the same font on a computer that does not have it.

    python3 scripts/booklets/word.py            # writes services/api/app/modules/content/booklets/{key}.docx
"""

from __future__ import annotations

import re
import sys
import uuid
import zipfile
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "docs" / "booklets"
OUT = ROOT / "services" / "api" / "app" / "modules" / "content" / "booklets"
FONTS = ROOT / "apps" / "mobile" / "assets" / "fonts"
FONT = "IBM Plex Sans Arabic"
KEYS = ("community", "facilitator")

BRAND, INK, MUTED, LINE, TINT = "1F3FA0", "182038", "5B6478", "E3E7EF", "E8EDFA"
RED, GREEN, AMBER, GOLD = "B3121A", "166B2E", "7A4B00", "C9A24A"
PILL = {"": (TINT, BRAND), "red": ("FDE8E8", RED), "green": ("E6F4EA", GREEN), "amber": ("FFF3D6", AMBER)}
BOX = {  # class -> (fill, border, title colour)
    "goals": ("F2F5FC", BRAND, BRAND),
    "key": ("F2F9F4", "2E9E57", GREEN),
    "app": (TINT, BRAND, BRAND),
    "act": ("FFF8E6", "E0A800", AMBER),
    "warn": ("FDF1F1", "D7141A", RED),
    "simbox": ("FFF9E8", "F0D48A", AMBER),
}


def rgb(hex_: str) -> RGBColor:
    return RGBColor.from_string(hex_)


def classes(el: Tag) -> list[str]:
    return el.get("class") or []


# ---------- low-level XML helpers ----------


def set_bidi(paragraph) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    if ppr.find(qn("w:bidi")) is None:
        ppr.insert(0, OxmlElement("w:bidi"))


def shade(element, fill: str) -> None:
    """Background of a run (w:rPr) or a cell (w:tcPr)."""
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    element.append(shd)


def cell_borders(cell, color: str, size: int = 6, sides=("top", "start", "bottom", "end")) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for side in ("top", "start", "bottom", "end"):
        b = OxmlElement(f"w:{side}")
        if side in sides:
            b.set(qn("w:val"), "single")
            b.set(qn("w:sz"), str(size))
            b.set(qn("w:color"), color)
        else:
            b.set(qn("w:val"), "nil")
        borders.append(b)
    tcpr.append(borders)


def cell_fill(cell, fill: str) -> None:
    shade(cell._tc.get_or_add_tcPr(), fill)


def cell_margins(cell, mm: float = 2.2) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for side in ("top", "start", "bottom", "end"):
        m = OxmlElement(f"w:{side}")
        m.set(qn("w:w"), str(int(mm * 56.7)))
        m.set(qn("w:type"), "dxa")
        mar.append(m)
    tcpr.append(mar)


def rtl_table(table) -> None:
    tblpr = table._tbl.tblPr
    tblpr.append(OxmlElement("w:bidiVisual"))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER


def keep_with_next(paragraph) -> None:
    paragraph.paragraph_format.keep_with_next = True


def bottom_rule(paragraph, color: str, size: int = 8) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    b.set(qn("w:val"), "single")
    b.set(qn("w:sz"), str(size))
    b.set(qn("w:space"), "1")
    b.set(qn("w:color"), color)
    pbdr.append(b)
    ppr.append(pbdr)


# ---------- runs ----------


def add_run(paragraph, text: str, *, bold=False, italic=False, color=None, size=None, fill=None):
    if not text:
        return None
    run = paragraph.add_run(text)
    run.bold = bold or None
    run.italic = italic or None
    rpr = run._r.get_or_add_rPr()
    rpr.append(OxmlElement("w:rtl"))
    if bold:
        rpr.append(OxmlElement("w:bCs"))
    if italic:
        rpr.append(OxmlElement("w:iCs"))
    if color:
        run.font.color.rgb = rgb(color)
    if size:
        run.font.size = Pt(size)
        szcs = OxmlElement("w:szCs")
        szcs.set(qn("w:val"), str(int(size * 2)))
        rpr.append(szcs)
    if fill:
        shade(rpr, fill)
    return run


def inline(paragraph, node, style: dict) -> None:
    """Write the inline content of `node` into `paragraph`."""
    for child in node.children:
        if isinstance(child, NavigableString):
            if child.__class__.__name__ == "Comment":
                continue
            text = re.sub(r"\s+", " ", str(child))
            add_run(paragraph, text, **style)
            continue
        if not isinstance(child, Tag):
            continue
        name, cls = child.name, classes(child)
        s = dict(style)
        if name == "br":
            paragraph.add_run().add_break()
            continue
        if name in ("strong", "b"):
            s["bold"] = True
        elif name in ("em", "i"):
            s["italic"] = name == "em"
            if name == "i":  # arrows of a cycle
                s.update(bold=True, color=GOLD)
        elif "small" in cls:
            s.update(color=MUTED, size=9.5)
        elif "sim" in cls:
            add_run(
                paragraph,
                " " + child.get_text(strip=True) + " ",
                bold=True,
                color=INK,
                fill="F5B400",
                size=s.get("size"),
            )
            continue
        elif "pill" in cls:
            tone = next((c for c in cls if c in PILL), "")
            fill, color = PILL[tone]
            add_run(
                paragraph,
                " " + child.get_text(" ", strip=True) + " ",
                bold=True,
                color=color,
                fill=fill,
                size=s.get("size"),
            )
            add_run(paragraph, " ")
            continue
        inline(paragraph, child, s)


def trim(paragraph) -> None:
    runs = paragraph.runs
    if runs and runs[0].text:
        runs[0].text = runs[0].text.lstrip()
    if runs and runs[-1].text:
        runs[-1].text = runs[-1].text.rstrip()


# ---------- blocks ----------

BLOCK = {"p", "div", "ul", "ol", "table", "h1", "h2", "h3", "h4", "section", "img", "li"}


def is_block(el) -> bool:
    return isinstance(el, Tag) and el.name in BLOCK


class Writer:
    def __init__(self, doc: Document, base: Path):
        self.doc = doc
        self.base = base
        self.first_page = True

    # A container is the document or a table cell; both have add_paragraph/add_table.
    def para(self, container, *, align=None, space_after=3, size=None):
        p = container.add_paragraph()
        set_bidi(p)
        pf = p.paragraph_format
        pf.space_after = Pt(space_after)
        pf.space_before = Pt(0)
        if align:
            p.alignment = align
        return p

    def text_para(self, container, node, style=None, **kw):
        p = self.para(container, **kw)
        inline(p, node, style or {})
        trim(p)
        return p

    def blocks(self, container, node) -> None:
        pending = []  # loose inline nodes between blocks

        def flush():
            if any((isinstance(n, NavigableString) and n.strip()) or isinstance(n, Tag) for n in pending):
                wrapper = BeautifulSoup("<span></span>", "html.parser").span
                for n in pending:
                    wrapper.append(n.__copy__() if isinstance(n, NavigableString) else n)
                self.text_para(container, wrapper)
            pending.clear()

        for child in list(node.children):
            if isinstance(child, Tag) and is_block(child):
                flush()
                self.block(container, child)
            elif isinstance(child, (NavigableString, Tag)):
                if child.__class__.__name__ == "Comment":
                    continue
                pending.append(child)
        flush()

    def block(self, c, el: Tag) -> None:
        name, cls = el.name, classes(el)
        if name == "section":
            return self.section(el)
        if name == "img":
            return self.image(c, el)
        if name == "h1":
            p = self.text_para(
                c, el, {"bold": True, "color": BRAND, "size": 26}, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8
            )
            return
        if name == "h2":
            p = self.text_para(c, el, {"bold": True, "color": INK, "size": 16}, space_after=2)
            return keep_with_next(p)
        if name == "h3":
            p = self.text_para(c, el, {"bold": True, "color": BRAND, "size": 12.5}, space_after=3)
            p.paragraph_format.space_before = Pt(9)
            return keep_with_next(p)
        if name == "h4":
            color = BRAND if ("topic" in cls or self.in_card) else INK
            p = self.text_para(
                c, el, {"bold": True, "color": color, "size": 11.5 if "topic" in cls else 11}, space_after=3
            )
            p.paragraph_format.space_before = Pt(7 if "topic" in cls else 4)
            if "topic" in cls:
                bottom_rule(p, TINT, 12)
            return keep_with_next(p)
        if name == "p":
            style = {}
            if "call" in cls:
                style = {"color": RED}
            elif "no" in cls:
                style = {"color": MUTED}
            elif "small" in cls:
                style = {"color": MUTED, "size": 9.5}
            return self.text_para(c, el, style)
        if name in ("ul", "ol"):
            return self.listing(c, el)
        if name == "table":
            return self.table(c, el)
        if name == "div":
            return self.div(c, el, cls)
        self.blocks(c, el)

    in_card = False
    title: dict | None = None

    def contents(self, cell, el: Tag, title: dict) -> None:
        """The children of a box, its «t» line in the box's title style; then drop the cell's first empty line."""
        before, self.title = self.title, title
        self.blocks(cell, el)
        self.title = before
        self.tidy(cell)

    def section(self, el: Tag) -> None:
        cls = classes(el)
        if not self.first_page:
            self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            set_bidi(self.doc.paragraphs[-1])
        self.first_page = False
        if "cover" in cls:
            return self.cover(el)
        self.blocks(self.doc, el)

    def cover(self, el: Tag) -> None:
        d = self.doc
        for _ in range(3):
            self.para(d)
        for child in el.find_all(recursive=False):
            cls = classes(child)
            if child.name == "img":
                self.image(d, child, width=Cm(4.5))
            elif child.name == "h1":
                self.block(d, child)
            elif "series" in cls:
                self.text_para(
                    d, child, {"bold": True, "color": GOLD, "size": 11}, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10
                )
            elif "sub" in cls:
                self.text_para(d, child, {"color": INK, "size": 13}, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=30)
            else:
                self.text_para(d, child, {"color": MUTED, "size": 10}, align=WD_ALIGN_PARAGRAPH.CENTER)

    def image(self, c, el: Tag, width=None) -> None:
        src = self.base / el.get("src", "")
        if not src.is_file():
            return
        p = self.para(c, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
        p.add_run().add_picture(str(src), width=width or Cm(3))

    def listing(self, c, el: Tag) -> None:
        ordered = el.name == "ol"
        check = "check" in classes(el)
        for i, li in enumerate(el.find_all("li", recursive=False), 1):
            p = self.para(c, space_after=2)
            pf = p.paragraph_format
            pf.left_indent = Cm(0.6)  # bidi paragraphs mirror this to the right
            pf.first_line_indent = Cm(-0.45)
            mark = "☐" if check else (f"{i}." if ordered else "•")
            add_run(p, mark + " ", bold=True, color=BRAND)
            nested = [x for x in li.children if isinstance(x, Tag) and x.name in ("ul", "ol")]
            head = li.__copy__()
            for x in head.find_all(["ul", "ol"], recursive=False):
                x.decompose()
            inline(p, head, {})
            trim(p)
            for sub in nested:
                self.listing(c, sub)

    def box(self, c, fill: str, border: str, *, sides=("top", "start", "bottom", "end"), size=6, cols=1, keep=True):
        t = c.add_table(rows=1, cols=cols)
        rtl_table(t)
        if keep:
            t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for cell in t.rows[0].cells:
            cell_fill(cell, fill)
            cell_borders(cell, border, size, sides)
            cell_margins(cell)
        return t

    @staticmethod
    def tidy(cell) -> None:
        """A new cell starts with one empty paragraph: drop it once the cell holds something else."""
        ps = cell.paragraphs
        if len(ps) > 1 and not ps[0].text and not ps[0]._p.xpath(".//w:drawing"):
            ps[0]._p.getparent().remove(ps[0]._p)
        elif ps:
            set_bidi(ps[0])

    def after_table(self, c) -> None:
        p = self.para(c, space_after=0)
        p.paragraph_format.line_spacing = Pt(6)

    def div(self, c, el: Tag, cls: list[str]) -> None:
        if "chapter-head" in cls:
            t = self.box(c, TINT, BRAND, sides=("start",), size=36)
            cell = t.rows[0].cells[0]
            n = el.find(class_="n")
            if n:
                self.text_para(cell, n, {"bold": True, "color": BRAND, "size": 9.5}, space_after=0)
            h2 = el.find("h2")
            if h2:
                self.block(cell, h2)
            self.tidy(cell)
            return self.after_table(c)
        if "box" in cls or "card" in cls:
            tone = next((k for k in cls if k in BOX), "goals")
            fill, border, title = BOX[tone] if "box" in cls else ("FFFFFF", BRAND, BRAND)
            keep = len(el.get_text()) < 900  # a long box may break across pages
            t = self.box(c, fill, border, size=12 if "card" in cls else 6, keep=keep)
            cell = t.rows[0].cells[0]
            self.in_card = "card" in cls
            self.contents(cell, el, {"bold": True, "color": title})
            self.in_card = False
            if "center" in el.get("style", ""):
                for p in cell.paragraphs:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            return self.after_table(c)
        if "advice" in cls:
            t = self.box(c, "FFFFFF", LINE)
            cell = t.rows[0].cells[0]
            h4 = el.find("h4")
            if h4:
                self.text_para(cell, h4, {"bold": True, "color": INK, "size": 11}, space_after=2)
            cols = el.find(class_="advice-cols")
            if cols:
                inner = cell.add_table(rows=1, cols=2)
                rtl_table(inner)
                for cell2, part in zip(inner.rows[0].cells, cols.find_all("div", recursive=False), strict=False):
                    do = "do" in classes(part)
                    cell_fill(cell2, "F2F9F4" if do else "FDF1F1")
                    cell_borders(cell2, "FFFFFF", 12)
                    cell_margins(cell2, 1.6)
                    self.contents(cell2, part, {"bold": True, "color": GREEN if do else RED})
                self.para(cell, space_after=0).paragraph_format.line_spacing = Pt(2)
            self.tidy(cell)
            return self.after_table(c)
        if "aid" in cls:
            t = self.box(c, "FFFFFF", LINE, sides=("start",), size=18)
            cell = t.rows[0].cells[0]
            self.contents(cell, el, {"bold": True, "size": 10.5})
            return self.after_table(c)
        if "cycle" in cls:
            p = self.para(c, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
            for child in el.children:
                if isinstance(child, Tag) and child.name == "span":
                    add_run(p, " " + child.get_text(strip=True) + " ", bold=True, color="FFFFFF", fill=BRAND)
                elif isinstance(child, Tag):
                    add_run(p, " " + child.get_text(strip=True) + " ", bold=True, color=GOLD)
            return
        if "blank" in cls:
            p = self.para(c, space_after=4)
            bottom_rule(p, "9AA3B5", 6)
            return
        if "t" in cls:
            return self.text_para(c, el, self.title or {"bold": True}, space_after=2)
        if "back" in cls:
            for _ in range(3):
                self.para(c)
            for child in el.children:
                if isinstance(child, Tag) and child.name == "img":
                    self.image(c, child, width=Cm(3))
                elif isinstance(child, Tag):
                    self.text_para(
                        c,
                        child,
                        {"bold": child.get("style", "").find("700") >= 0, "color": BRAND},
                        align=WD_ALIGN_PARAGRAPH.CENTER,
                    )
            return
        if any(is_block(x) for x in el.children):
            return self.blocks(c, el)
        self.text_para(c, el)

    def table(self, c, el: Tag) -> None:
        rows = el.find_all("tr")
        ncols = max(len(r.find_all(["td", "th"], recursive=False)) for r in rows)
        t = c.add_table(rows=0, cols=ncols)
        rtl_table(t)
        form = "form" in classes(el)
        for tr in rows:
            cells = tr.find_all(["td", "th"], recursive=False)
            row = t.add_row()
            if form:
                row.height = Cm(0.8)
            for cell, td in zip(row.cells, cells, strict=False):
                header = td.name == "th"
                cell_borders(cell, "C9D0DE", 4)
                cell_margins(cell, 1.3)
                if header:
                    cell_fill(cell, TINT)
                p = cell.paragraphs[0]
                set_bidi(p)
                p.paragraph_format.space_after = Pt(0)
                if any(is_block(x) for x in td.children):
                    self.blocks(cell, td)
                    self.tidy(cell)
                else:
                    inline(p, td, {"bold": True, "color": BRAND, "size": 10} if header else {"size": 10})
                    trim(p)
            if rows.index(tr) == 0 and all(x.name == "th" for x in cells):
                trpr = row._tr.get_or_add_trPr()
                trpr.append(OxmlElement("w:tblHeader"))
        self.widths(t, rows, ncols)
        self.after_table(c)

    @staticmethod
    def widths(t, rows, ncols) -> None:
        """Columns as wide as their text needs (a label column stays narrow), over the page's 120 mm."""
        need = [0.0] * ncols
        for tr in rows:
            for i, td in enumerate(tr.find_all(["td", "th"], recursive=False)[:ncols]):
                need[i] = max(need[i], len(td.get_text(" ", strip=True)))
        weight = [max(n, 6) ** 0.6 for n in need]
        total = sum(weight)
        t.autofit = False
        grid = t._tbl.tblGrid.findall(qn("w:gridCol"))
        for i, col in enumerate(t.columns):
            w = Mm(120 * weight[i] / total)
            grid[i].set(qn("w:w"), str(int(w.twips)))
            for cell in col.cells:
                cell.width = w


# ---------- document set-up ----------


def setup(doc: Document, title: str) -> None:
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(148), Mm(210)  # A5, as the printed booklet
    for side in ("left_margin", "right_margin"):
        setattr(sec, side, Mm(14))
    sec.top_margin, sec.bottom_margin = Mm(14), Mm(16)
    sectpr = sec._sectPr
    sectpr.append(OxmlElement("w:bidi"))

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = rgb(INK)
    rpr = normal.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(attr), FONT)
    szcs = OxmlElement("w:szCs")
    szcs.set(qn("w:val"), "21")
    rpr.append(szcs)
    lang = OxmlElement("w:lang")
    lang.set(qn("w:bidi"), "ar-TN")
    rpr.append(lang)
    normal.paragraph_format.line_spacing = 1.2
    tg = doc.styles["Table Grid"] if "Table Grid" in [s.name for s in doc.styles] else None
    del tg

    # Page number in the footer, centred.
    footer = sec.footer.paragraphs[0]
    set_bidi(footer)
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = add_run(footer, " ", color=MUTED, size=9)
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), kind)
            run._r.append(fc)
        else:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = text
            run._r.append(it)
    doc.core_properties.title = title
    doc.core_properties.author = "ء-حماية"
    doc.core_properties.language = "ar-TN"
    stamp = __import__("datetime").datetime(2026, 12, 1)
    doc.core_properties.created = doc.core_properties.modified = stamp
    doc.core_properties.last_modified_by = "ء-حماية"
    doc.core_properties.revision = 1


# ---------- embedded fonts ----------

EMBED = {"embedRegular": "IBMPlexSansArabic-Regular.ttf", "embedBold": "IBMPlexSansArabic-Bold.ttf"}


def obfuscate(data: bytes, key: str) -> bytes:
    """ECMA-376 font obfuscation: XOR the first 32 bytes with the GUID key, reversed."""
    hexes = key.strip("{}").replace("-", "")
    k = bytes.fromhex(hexes)[::-1]
    head = bytes(b ^ k[i % 16] for i, b in enumerate(data[:32]))
    return head + data[32:]


def embed_fonts(path: Path) -> None:
    """Add IBM Plex Sans Arabic to the package, so Word shows the booklet's own font everywhere."""
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    rels, entries = [], []
    for i, (tag, ttf) in enumerate(EMBED.items(), 1):
        key = "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, f"e-himaya/{ttf}")).upper() + "}"
        files[f"word/fonts/font{i}.odttf"] = obfuscate((FONTS / ttf).read_bytes(), key)
        rels.append(
            f'<Relationship Id="rIdFont{i}" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/font" '
            f'Target="fonts/font{i}.odttf"/>'
        )
        entries.append(f'<w:{tag} r:id="rIdFont{i}" w:fontKey="{key}"/>')
    ns = (
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    )
    files["word/fontTable.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:fonts {ns}>'
        f'<w:font w:name="{FONT}"><w:charset w:val="B2"/><w:family w:val="swiss"/><w:pitch w:val="variable"/>'
        f"{''.join(entries)}</w:font></w:fonts>"
    ).encode()
    files["word/_rels/fontTable.xml.rels"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(rels)
        + "</Relationships>"
    ).encode()
    ct = files["[Content_Types].xml"].decode()
    if 'Extension="odttf"' not in ct:
        ct = ct.replace(
            "<Default ",
            '<Default Extension="odttf" '
            'ContentType="application/vnd.openxmlformats-officedocument.obfuscatedFont"/><Default ',
            1,
        )
    files["[Content_Types].xml"] = ct.encode()
    settings = files["word/settings.xml"].decode()
    if "w:embedTrueTypeFonts" not in settings:
        settings = re.sub(r"(<w:settings[^>]*>)", r"\1<w:embedTrueTypeFonts/>", settings, count=1)
    files["word/settings.xml"] = settings.encode()
    doc_rels = files["word/_rels/document.xml.rels"].decode()
    if "fontTable.xml" not in doc_rels:
        doc_rels = doc_rels.replace(
            "</Relationships>",
            '<Relationship Id="rIdFontTable" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/fontTable" '
            'Target="fontTable.xml"/></Relationships>',
        )
        files["word/_rels/document.xml.rels"] = doc_rels.encode()
    if "word/fontTable.xml" not in ct:
        ct = ct.replace(
            "</Types>",
            '<Override PartName="/word/fontTable.xml" ContentType="application/'
            'vnd.openxmlformats-officedocument.wordprocessingml.fontTable+xml"/></Types>',
        )
        files["[Content_Types].xml"] = ct.encode()
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 6, 0, 0, 0))  # stable bytes from one build to the next
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    tmp.replace(path)


def build(key: str) -> Path:
    html = (SRC / f"{key}.html").read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else key
    doc = Document()
    setup(doc, title)
    body = doc.element.body
    body.remove(body[0]) if len(body) and body[0].tag == qn("w:p") else None
    Writer(doc, SRC).blocks(doc, soup.body)
    out = OUT / f"{key}.docx"
    doc.save(out)
    embed_fonts(out)
    return out


def main(argv: list[str]) -> None:
    for key in argv or KEYS:
        print(build(key).relative_to(ROOT))


if __name__ == "__main__":
    main(sys.argv[1:])

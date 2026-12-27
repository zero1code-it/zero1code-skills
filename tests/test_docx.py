"""Needs: pip install python-docx lxml. Run: python -m unittest discover -s tests"""
import copy
import importlib.util
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "docx" / "scripts"
# each skill has its own helpers.py: load by path under a unique name so the three test modules do not clash
_spec = importlib.util.spec_from_file_location("zero1_docx_helpers", SCRIPTS / "helpers.py")
h = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h)


def run(script, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8")


def texts(paragraph, accepted):
    out = []
    for el in paragraph._p.iter(qn("w:t"), qn("w:delText")):
        in_ins = any(a.tag == qn("w:ins") for a in el.iterancestors())
        in_del = any(a.tag == qn("w:del") for a in el.iterancestors())
        if (accepted and not in_del) or (not accepted and not in_ins):
            out.append(el.text or "")
    return "".join(out)


def add_field(paragraph, instruction, placeholder="1"):
    def mark(kind):
        r = paragraph.add_run()
        c = OxmlElement("w:fldChar")
        c.set(qn("w:fldCharType"), kind)
        r._r.append(c)
    mark("begin")
    r = paragraph.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instruction} "
    r._r.append(it)
    mark("separate")
    paragraph.add_run(placeholder)
    mark("end")


class DocxScripts(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_helpers_build_a_document_that_passes_the_check(self):
        doc = Document()
        h.a4(doc)
        h.set_base_font(doc, "Calibri", 11)
        h.set_language(doc, "it-IT")
        doc.add_heading("Relazione", 1)
        h.add_toc(doc)
        h.update_fields_on_open(doc)
        doc.add_heading("Dati", 2)
        h.add_table(doc, ["Voce", "Importo"], [["A", "10,00"], ["B", "20,00"]], widths_mm=[100, 40], align_right=[1])
        p = doc.add_paragraph("Vedi ")
        h.add_hyperlink(p, "https://example.com", "il sito")
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "green").save(buf, "PNG")
        buf.seek(0)
        img = self.tmp / "g.png"
        img.write_bytes(buf.getvalue())
        h.add_image(doc, img, 30, "quadrato verde")
        h.add_page_number_footer(doc.sections[0])
        h.page_break(doc)
        doc.add_section()
        h.landscape(doc.sections[-1])
        path = self.tmp / "h.docx"
        doc.save(path)
        again = Document(path)
        self.assertEqual(round(again.sections[0].page_width.mm), 210)
        self.assertGreater(again.sections[-1].page_width, again.sections[-1].page_height)
        self.assertTrue(again.element.xpath("//w:hyperlink"))
        self.assertTrue(again.settings.element.xpath("//w:updateFields"))
        self.assertTrue(again.styles.element.xpath("//w:lang[@w:val='it-IT']"))
        r = run("describe.py", path, "--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("TOC", r.stdout)
        self.assertIn("NUMPAGES", r.stdout)

    def test_describe_check_passes_on_a_clean_document_and_flags_a_bad_one(self):
        doc = Document()
        s = doc.sections[0]
        s.page_width, s.page_height = Mm(210), Mm(297)
        doc.add_heading("Titolo", 1)
        doc.add_heading("Sezione", 2)
        add_field(doc.sections[0].footer.paragraphs[0], "PAGE")
        t = doc.add_table(rows=2, cols=2)
        t.style = "Table Grid"
        trpr = t.rows[0]._tr.get_or_add_trPr()
        h = OxmlElement("w:tblHeader")
        h.set(qn("w:val"), "true")
        trpr.append(h)
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "blue").save(buf, "PNG")
        buf.seek(0)
        pic = doc.add_paragraph().add_run().add_picture(buf, width=Mm(20))
        pic._inline.docPr.set("descr", "quadrato blu")
        doc.add_comment(runs=[doc.paragraphs[0].runs[0]], text="rivedere", author="Ann", initials="A")
        good = self.tmp / "good.docx"
        doc.save(good)
        r = run("describe.py", good, "--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Ann: rivedere", r.stdout)
        self.assertIn("PAGE", r.stdout)

        bad = Document()
        bad.add_heading("T", 1)
        bad.add_heading("Salto", 3)
        bad.add_paragraph("Testo {{nome}} da compilare")
        bad.add_table(rows=1, cols=1)
        path = self.tmp / "bad.docx"
        bad.save(path)
        r = run("describe.py", path, "--check")
        self.assertEqual(r.returncode, 1)
        for needle in ("jumps from H1 to H3", "placeholder", "repeating header"):
            self.assertIn(needle, r.stdout)

    def test_track_replace_across_runs_keeps_both_versions(self):
        doc = Document()
        p = doc.add_paragraph()
        p.add_run("Hello ").bold = True
        p.add_run("wonderful world, hello again")
        src, dst = self.tmp / "in.docx", self.tmp / "out.docx"
        doc.save(src)
        r = run("track.py", src, dst, "--author", "Rev", "--partial", "replace", "lo wonder", "XX")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = Document(dst)
        para = out.paragraphs[0]
        self.assertEqual(texts(para, accepted=True), "HelXXful world, hello again")
        self.assertEqual(texts(para, accepted=False), "Hello wonderful world, hello again")
        self.assertEqual(len(out.element.xpath("//w:ins[@w:author='Rev']")), 1)
        self.assertEqual(len(out.element.xpath("//w:del[@w:author='Rev']")), 1)
        # the inserted run keeps the bold of the first replaced run
        self.assertTrue(out.element.xpath("//w:ins/w:r/w:rPr/w:b"))

    def test_track_delete_insert_all_occurrences_and_no_match(self):
        doc = Document()
        doc.add_paragraph("cat and cat")
        src = self.tmp / "in.docx"
        doc.save(src)
        dst = self.tmp / "o1.docx"
        self.assertEqual(run("track.py", src, dst, "--author", "A", "delete", "cat").returncode, 0)
        self.assertEqual(texts(Document(dst).paragraphs[0], True), " and ")
        dst2 = self.tmp / "o2.docx"
        self.assertEqual(run("track.py", src, dst2, "--author", "A", "insert-after", "and", "!").returncode, 0)
        self.assertEqual(texts(Document(dst2).paragraphs[0], True), "cat and! cat")
        self.assertEqual(run("track.py", src, self.tmp / "o3.docx", "--author", "A", "replace", "dog", "x").returncode, 1)

    def test_render_without_libreoffice_fails_with_a_clear_message(self):
        r = run("render.py", self.tmp / "missing.docx")
        if r.returncode == 0:
            self.skipTest("LibreOffice present")
        self.assertIn("LibreOffice", r.stdout + r.stderr)

    def test_track_changes_text_in_runs_with_breaks_and_tabs(self):
        doc = Document()
        p = doc.add_paragraph()
        r = p.add_run("alfa")
        r._r.insert(0, OxmlElement("w:lastRenderedPageBreak"))
        r.add_tab()
        r.add_text("beta")
        r.add_break()
        r.add_text("gamma")
        src, dst = self.tmp / "in.docx", self.tmp / "out.docx"
        doc.save(src)
        for word in ("alfa", "beta", "gamma"):
            dst = self.tmp / f"out-{word}.docx"
            r = run("track.py", src, dst, "--author", "A", "replace", word, "X")
            self.assertEqual(r.returncode, 0, word + r.stdout + r.stderr)
            self.assertIn("1 tracked change", r.stdout)
        out = Document(dst)
        self.assertEqual(texts(out.paragraphs[0], True), "alfabetaX")
        self.assertEqual(len(out.element.xpath("//w:r/w:tab")), 1)
        self.assertEqual(len(out.element.xpath("//w:r/w:br")), 1)

    def test_track_says_how_many_occurrences_it_could_not_change(self):
        doc = Document()
        doc.add_paragraph("cane e ")
        h.add_hyperlink(doc.paragraphs[0], "https://example.com", "cane")
        src = self.tmp / "in.docx"
        doc.save(src)
        r = run("track.py", src, self.tmp / "o.docx", "--author", "A", "replace", "cane", "gatto")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("1 of 2 occurrence", r.stderr)
        r = run("track.py", src, self.tmp / "o2.docx", "--author", "A", "--first", "replace", "cane", "gatto")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_dotx_template_opens_through_the_helper(self):
        doc = Document()
        doc.add_paragraph("Modello")
        buf = io.BytesIO()
        doc.save(buf)
        dotx = self.tmp / "m.dotx"
        with zipfile.ZipFile(buf) as zin, zipfile.ZipFile(dotx, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "[Content_Types].xml":
                    data = data.replace(b"wordprocessingml.document.main", b"wordprocessingml.template.main")
                zout.writestr(item, data)
        with self.assertRaises(ValueError):
            Document(dotx)
        out = h.open_template(dotx)
        self.assertEqual(out.paragraphs[0].text, "Modello")
        out.save(self.tmp / "out.docx")
        self.assertEqual(Document(self.tmp / "out.docx").paragraphs[0].text, "Modello")

    def test_check_reads_headers_and_footers_and_does_not_mistake_alt_text_for_a_file_name(self):
        doc = Document()
        s = doc.sections[0]
        s.header.paragraphs[0].text = "Cliente {{nome}}"
        s.footer.paragraphs[0].text = "TODO indirizzo"
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "red").save(buf, "PNG")
        buf.seek(0)
        pic = doc.add_paragraph().add_run().add_picture(buf, width=Mm(20))
        pic._inline.docPr.set("descr", "Schema esportato in svg")
        path = self.tmp / "hf.docx"
        doc.save(path)
        r = run("describe.py", path, "--check")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("header", r.stdout.split("== check")[1])
        self.assertIn("footer", r.stdout.split("== check")[1])
        self.assertNotIn("alt text", r.stdout)

def chart_part(doc, categories, values):
    """A minimal native chart referenced from the body (python-docx cannot create one)."""
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.opc.packuri import PackURI
    from docx.opc.part import Part
    from docx.oxml import parse_xml

    c = "http://schemas.openxmlformats.org/drawingml/2006/chart"
    r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

    def ref(tag, kind, col, items):
        points = "".join(f'<c:pt idx="{i}"><c:v>{v}</c:v></c:pt>' for i, v in enumerate(items))
        return (f"<c:{tag}><c:{kind}Ref><c:f>Foglio1!${col}$2:${col}${len(items) + 1}</c:f><c:{kind}Cache>"
                f'<c:ptCount val="{len(items)}"/>{points}</c:{kind}Cache></c:{kind}Ref></c:{tag}>')

    xml = (f'<c:chartSpace xmlns:c="{c}"><c:chart><c:plotArea><c:barChart><c:ser>{ref("cat", "str", "A", categories)}'
           f'{ref("val", "num", "B", values)}</c:ser></c:barChart></c:plotArea></c:chart></c:chartSpace>')
    part = Part(PackURI("/word/charts/chart1.xml"),
                "application/vnd.openxmlformats-officedocument.drawingml.chart+xml", xml.encode(), doc.part.package)
    rid = doc.part.relate_to(part, RT.CHART)
    drawing = parse_xml(f'<w:drawing xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                        f'<c:chart xmlns:c="{c}" xmlns:r="{r}" r:id="{rid}"/></w:drawing>')
    doc.add_paragraph().add_run()._r.append(drawing)
    return part


def problems(path):
    r = run("describe.py", path, "--check")
    return r.returncode, r.stdout.split("== check")[-1]


class DocxDesign(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_themed_offer_has_cover_toc_tables_and_signatures_that_hold_together(self):
        d = h.new_document()
        h.cover(d, "Offerta", "Sottotitolo", "Ditta", [("Cliente", "Rossi")])
        h.add_header(d, "Ditta")
        h.add_toc(d, title="Sommario")
        h.heading(d, "Offerta economica")
        h.para(d, "Importi in euro.")
        table = h.add_table(d, ["Voce", "Importo"], [["A", h.euro(1234.5)], ["Totale", h.euro(1234.5)]])
        h.para(d, "Dopo la tabella.")
        h.heading(d, "Accettazione")
        h.para(d, "Firmare qui.")
        h.signature_block(d, ["Cliente", ("Fornitore", "A. Bianchi")])
        path = h.save(d, self.tmp / "o.docx")
        self.assertEqual(problems(path)[0], 0, problems(path)[1])
        out = Document(path)
        by_text = {p.text: p for p in out.paragraphs}
        self.assertTrue(out.sections[0].different_first_page_header_footer)
        self.assertNotIn("Heading", by_text["Sommario"].style.name)
        self.assertTrue(by_text["Sommario"].paragraph_format.page_break_before)
        self.assertTrue(by_text["Offerta economica"].paragraph_format.page_break_before)  # own page for the TOC
        self.assertTrue(by_text["Importi in euro."].paragraph_format.keep_with_next)
        self.assertTrue(by_text["Firmare qui."].paragraph_format.keep_with_next)
        self.assertEqual(by_text["Dopo la tabella."].paragraph_format.space_before.pt, 10)
        self.assertEqual(table.rows[1].cells[1].text, "1.234,50 €")
        self.assertEqual(table.rows[1].cells[1].paragraphs[0].alignment, 2)
        self.assertTrue(table.rows[-1].cells[0].paragraphs[0].runs[0].bold)
        self.assertEqual(len(table._tbl.xpath("./w:tr/w:trPr/w:cantSplit")), 3)
        self.assertTrue(table._tbl.xpath("./w:tblPr/w:tblCellMar"))
        self.assertEqual(table._tbl.xpath("string(./w:tblPr/w:tblBorders/w:insideV/@w:val)"), "nil")

    def test_letter_and_minutes_have_no_cover_and_pass_the_check(self):
        d = h.new_document("verde")
        h.letter(d, ["Studio"], ["Spett.le Cliente"], h.date_it(), "Rinnovo", ["Testo."], ["Il responsabile"])
        path = h.save(d, self.tmp / "l.docx")
        self.assertEqual(problems(path)[0], 0, problems(path)[1])
        out = Document(path)
        self.assertFalse(out.sections[0].different_first_page_header_footer)
        self.assertIn("Oggetto: Rinnovo", [p.text for p in out.paragraphs])
        d = h.new_document()
        h.title_block(d, "Verbale", meta={"Data": "1 marzo 2027"})
        h.callout(d, "Approvato.", "Decisione")
        h.add_table(d, ["Azione"], [["x"]], caption="Azioni")
        path = h.save(d, self.tmp / "v.docx")
        self.assertEqual(problems(path)[0], 0, problems(path)[1])

    def test_brand_colour_is_darkened_until_readable(self):
        t = h.theme("istituzionale", "#FFD000")
        self.assertGreaterEqual(h.contrast(t["primary"], "FFFFFF"), 4.5)
        self.assertIn("darkened", t["note"])
        self.assertEqual(h.theme("grafite", "102030")["primary"], "102030")
        for values in h.THEMES.values():
            for key in ("primary", "text", "muted"):
                self.assertGreaterEqual(h.contrast(values[key], "FFFFFF"), 4.5)

    def test_missing_styles_are_created_and_italian_ids_are_found(self):
        d = Document()
        for name in ("List Bullet", "List Number", "Heading 1", "Caption"):
            d.styles[name].delete()
        italian = d.styles.add_style("Elenco puntato", 1)
        self.assertEqual(h.style(d, "List Bullet").name, italian.name)
        h.numbered(d, ["a", "b"])
        h.numbered(d, ["c"])
        h.heading(d, "Titolo")
        ids = [p._p.pPr.numPr.numId.val for p in d.paragraphs if p._p.pPr.numPr is not None]
        self.assertEqual(ids[0], ids[1])
        self.assertNotEqual(ids[1], ids[2])  # each list restarts
        self.assertEqual(len(d.paragraphs), 4)  # no orphan left by a missing style
        d.save(self.tmp / "s.docx")
        self.assertIn("H1 Titolo", run("describe.py", self.tmp / "s.docx").stdout)

    def test_replace_and_set_text_keep_footnotes_drawings_links_and_fields(self):
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "red").save(buf, "PNG")
        buf.seek(0)
        d = Document()
        p = d.add_paragraph()
        first = p.add_run("Rate: tre ra")
        first.bold = True
        first.add_picture(buf, width=Mm(5))
        note = OxmlElement("w:footnoteReference")
        note.set(qn("w:id"), "1")
        p.add_run()._r.append(note)
        p.add_run("te legate alle fasi. ")
        h.add_hyperlink(p, "https://example.com", "tre rate")
        p.add_run(" ")
        add_field(p, "REF x", "tre rate")
        d.sections[0].header.paragraphs[0].text = "Piano: tre rate"
        self.assertEqual(h.replace_text(d, "tre rate", "quattro rate"), 3)
        self.assertEqual(d.sections[0].header.paragraphs[0].text, "Piano: quattro rate")
        xml = p._p
        self.assertEqual(len(xml.xpath(".//w:drawing")), 1)
        self.assertEqual(len(xml.xpath(".//w:footnoteReference")), 1)
        self.assertEqual(xml.xpath("string(.//w:hyperlink)"), "quattro rate")
        self.assertEqual("".join(t.text for t in xml.xpath(".//w:t")),
                         "Rate: quattro rate legate alle fasi. quattro rate tre rate")  # field result untouched
        self.assertTrue(first.bold)
        h.set_text(p, "Nuovo")
        self.assertEqual(len(xml.xpath(".//w:drawing")), 1)
        self.assertEqual(len(xml.xpath(".//w:footnoteReference")), 1)
        h.set_text(first, "X")
        self.assertEqual(len(xml.xpath(".//w:drawing")), 1)

    def test_check_flags_visual_defects(self):
        d = Document()
        d.add_heading("Sommario", 1)
        h.add_toc(d)
        d.add_paragraph("• finto elenco")
        h.color(d.add_paragraph().add_run("chiarissimo"), "EEEEEE")
        d.add_paragraph("Firmare qui.")
        t = d.add_table(rows=1, cols=1)
        t.cell(0, 0).text = "Firma"
        h.repeat_header(t.rows[0])
        d.save(self.tmp / "bad.docx")
        code, out = problems(self.tmp / "bad.docx")
        self.assertEqual(code, 1)
        for needle in ("lists itself", "typed bullet", "low contrast", "signature block"):
            self.assertIn(needle, out)

    def test_tables_in_a_users_document_keep_its_table_style(self):
        d = Document()
        d.add_table(rows=1, cols=1).style = "Light List"
        t = h.add_table(d, ["A"], [["1"]])
        self.assertEqual(t.style.name, "Light List")
        self.assertFalse(t._tbl.xpath(".//w:shd"))

    def test_update_chart_rewrites_the_cached_data(self):
        d = Document()
        part = chart_part(d, ["a", "b"], [1, 2])
        warning = h.update_chart(d, 0, ["x", "y", "z"], [[3, 4, 5]])
        self.assertIn("workbook not updated", warning)  # this synthetic chart embeds none
        for needle in (b"$B$2:$B$4", b'ptCount val="3"', b">z<", b">5<"):
            self.assertIn(needle, part.blob)
        with self.assertRaises(ValueError):
            h.update_chart(d, 0, ["x"], [[1], [2]])

    def test_bar_chart_writes_a_png(self):
        h.bar_chart(self.tmp / "c.png", ["a", "una etichetta molto lunga"], [-1, 2])
        with Image.open(self.tmp / "c.png") as image:
            self.assertEqual(image.format, "PNG")
            colours = {c for _, c in image.getcolors(1 << 20)}
        for key in ("primary", "negative"):
            self.assertIn(tuple(bytes.fromhex(h.THEMES["istituzionale"][key])), colours)
        self.assertNotIn("matplotlib", (SCRIPTS / "helpers.py").read_text(encoding="utf-8"))

    def test_update_toc_never_overwrites_and_says_when_word_is_missing(self):
        path = self.tmp / "t.docx"
        Document().save(path)
        other = self.tmp / "altro.docx"
        other.write_bytes(b"dell'utente")
        for target in (path, other):
            r = run("render.py", path, "--update-toc", target)
            self.assertEqual(r.returncode, 1)
            self.assertIn("already exists", r.stderr)
        self.assertEqual(other.read_bytes(), b"dell'utente")
        r = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), str(path), "--update-toc",
                            str(self.tmp / "o.docx")], capture_output=True, text=True,
                           env=dict(os.environ, Z1_NO_WORD="1"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("update_fields_on_open", r.stderr)

    def test_word_fills_the_toc_when_present(self):
        spec = importlib.util.spec_from_file_location("zero1_docx_render", SCRIPTS / "render.py")
        render = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(render)
        if not render.has_word():
            self.skipTest("Microsoft Word not installed")
        d = h.new_document()
        h.add_toc(d, title="Sommario")
        h.heading(d, "Capitolo unico")
        h.save(d, self.tmp / "in.docx")
        r = run("render.py", self.tmp / "in.docx", "--update-toc", self.tmp / "out.docx")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sum("Capitolo unico" in "".join(t.text or "" for t in p.iter(qn("w:t")))
                             for p in Document(self.tmp / "out.docx").element.body.iter(qn("w:p"))), 2)


def load(name):
    spec = importlib.util.spec_from_file_location(f"zero1_docx_{name}", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hostile(path, url):
    """A document that points outside in every way: template, linked image, INCLUDEPICTURE, DDEAUTO."""
    d = Document()
    d.add_paragraph("Testo")
    for instruction in (f'INCLUDEPICTURE "{url}/campo.png" \\d', "DDEAUTO cmd x"):
        add_field(d.add_paragraph(), instruction, "risultato")
    add_field(d.add_paragraph(), "PAGE", "1")
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(buf, "PNG")
    buf.seek(0)
    pic = d.add_paragraph().add_run().add_picture(buf, width=Mm(10))
    blip = pic._inline.xpath(".//a:blip")[0]
    office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
    blip.set(qn("r:link"), d.part.relate_to(url + "/immagine.png", office + "image", is_external=True))
    del blip.attrib[qn("r:embed")]
    template = OxmlElement("w:attachedTemplate")
    template.set(qn("r:id"), d.part._settings_part.relate_to(url + "/modello.dotm", office + "attachedTemplate",
                                                       is_external=True))
    d.settings.element.insert(0, template)
    d.save(path)


def element(tag, **attrs):
    el = OxmlElement(tag)
    for key, value in attrs.items():
        el.set(qn("w:" + key), value)
    return el


def paragraphs(path):
    return [texts(p, accepted=True) for p in Document(path).paragraphs]


class DocxReview(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.count = 0

    def new(self):
        self.count += 1
        return self.tmp / f"f{self.count}.docx"

    def saved(self, doc):
        path = self.new()
        doc.save(path)
        return path

    def track(self, src, *args):
        dst = self.new()
        r = run("track.py", src, dst, "--author", "A", *args)
        return r, dst

    def test_safe_copy_removes_everything_that_reaches_outside(self):
        render = load("render")
        src, dst = self.tmp / "in.docx", self.tmp / "copy.docx"
        hostile(src, "http://127.0.0.1:9")
        notes = render.safe_copy(src, dst)
        for needle in ("external image", "external template", "field INCLUDEPICTURE", "field DDEAUTO"):
            self.assertIn(needle, notes)
        with zipfile.ZipFile(dst) as z:
            everything = b"".join(z.read(n) for n in z.namelist())
        for needle in (b"127.0.0.1", b"DDEAUTO", b"INCLUDEPICTURE"):
            self.assertNotIn(needle, everything)
        self.assertIn(b" PAGE ", everything)
        self.assertIn(b"risultato", everything)
        (self.tmp / "no.docx").write_bytes(b"{\\rtf1}")
        with self.assertRaises(ValueError):
            render.safe_copy(self.tmp / "no.docx", self.tmp / "no2.docx")

    def test_render_with_word_makes_no_request(self):
        import http.server
        import threading

        render = load("render")
        if not render.has_word() or render.low_integrity():
            self.skipTest("Microsoft Word not usable here")
        hits = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                self.send_error(404)
            do_HEAD = do_OPTIONS = do_PROPFIND = do_GET

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            src = self.tmp / "in.docx"
            hostile(src, f"http://127.0.0.1:{server.server_port}")
            r = run("render.py", src, "--out", self.tmp / "png", "--engine", "word")
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("not loaded for safety", r.stdout)
        self.assertEqual(hits, [])

    def test_render_sandbox_folders_and_contact_sheets(self):
        render = load("render")
        render.low_integrity = lambda: True
        render.find_soffice = lambda *a: None
        path = self.saved(Document())
        args = type("A", (), {"engine": "auto", "out": None, "pages": "", "dpi": 40, "montage": True})()
        with self.assertRaises(SystemExit) as stop:
            render.render(path, args)
        self.assertIn("sandbox", str(stop.exception))
        mine = self.tmp / "dati"
        mine.mkdir()
        (mine / "t-01.png").write_bytes(b"dell'utente")
        with self.assertRaises(SystemExit):
            render.preview_folder(mine, "t")
        self.assertTrue((mine / "t-01.png").exists())
        ours = render.preview_folder(self.tmp / "nuova", "a[1]")
        for name in ("a[1]-01.png", "a1-01.png"):
            (ours / name).write_bytes(b"x")
        render.preview_folder(ours, "a[1]")
        self.assertEqual([p.name for p in ours.glob("*.png")], ["a1-01.png"])
        pages = [ours / f"p{i}.png" for i in range(14)]
        for page in pages:
            Image.new("RGB", (10, 14), "white").save(page)
        sheets = render.montage(pages, ours, "doc")
        self.assertEqual([p.name for p in sheets], ["doc-montage.png", "doc-montage-2.png", "doc-montage-3.png"])

    def test_track_never_jumps_over_hyperlinks_revisions_or_controls(self):
        for tag in ("w:ins", "w:hyperlink", "w:sdt", "w:del"):
            doc = Document()
            p = doc.add_paragraph()
            p.add_run("entro ")
            wrapper = OxmlElement(tag)
            inner = OxmlElement("w:sdtContent") if tag == "w:sdt" else wrapper
            if inner is not wrapper:
                wrapper.append(inner)
            extra = p.add_run("non oltre ")
            if tag == "w:del":
                extra._r[0].tag = qn("w:delText")
            inner.append(extra._r)
            p._p.append(wrapper)
            p.add_run("30 giorni")
            r, out = self.track(self.saved(doc), "replace", "entro 30 giorni", "entro 60 giorni")
            self.assertEqual(r.returncode, 1, tag)
            self.assertFalse(out.exists(), tag)  # nothing changed: no file

    def test_track_leaves_field_results_and_keeps_bookmarks_filled(self):
        doc = Document()
        add_field(doc.add_paragraph(), "REF x", "30 giorni")
        r, out = self.track(self.saved(doc), "replace", "30 giorni", "60 giorni")
        self.assertEqual(r.returncode, 1)
        self.assertFalse(out.exists())
        doc = Document()
        p = doc.add_paragraph()
        p.add_run("entro ")
        p._p.append(element("w:bookmarkStart", id="0", name="termine"))
        p.add_run("30 giorni")
        p._p.append(element("w:bookmarkEnd", id="0"))
        r, out = self.track(self.saved(doc), "replace", "entro 30 giorni", "entro 60 giorni")
        self.assertEqual(r.returncode, 0, r.stderr)
        inside, node = [], Document(out).element.xpath("//w:bookmarkStart")[0].getnext()
        while node.tag != qn("w:bookmarkEnd"):
            inside += [t.text for t in node.iter(qn("w:t"))]
            node = node.getnext()
        self.assertEqual("".join(inside), "entro 60 giorni")

    def test_writers_refuse_to_overwrite_and_to_touch_signed_files(self):
        d = Document()
        d.add_paragraph("cane")
        src = self.saved(d)
        before = src.read_bytes()
        for script, args in (("track.py", [src, src, "--author", "A", "replace", "cane", "gatto"]),
                             ("revisions.py", ["accept", src, src]),
                             ("comments.py", [src, src, "--author", "A", "add", "cane", "x"])):
            r = run(script, *args)
            self.assertEqual(r.returncode, 1, script)
            self.assertIn("new file", r.stderr)
        self.assertEqual(src.read_bytes(), before)
        with zipfile.ZipFile(src, "a") as z:
            z.writestr("_xmlsignatures/sig1.xml", "<Signature/>")
        for script, args in (("track.py", [src, self.new(), "--author", "A", "replace", "cane", "gatto"]),
                             ("revisions.py", ["accept", src, self.new()]),
                             ("comments.py", [src, self.new(), "--author", "A", "add", "cane", "x"])):
            r = run(script, *args)
            self.assertEqual(r.returncode, 1, script)
            self.assertIn("signed", r.stderr)
        self.assertIn("SIGNED", run("describe.py", src).stdout)
        with self.assertRaises(FileExistsError):
            h.save(Document(), src)

    def test_replace_text_stops_at_equations_hyphens_insertions_and_toc_results(self):
        math = "http://schemas.openxmlformats.org/officeDocument/2006/math"
        d = Document()
        p = d.add_paragraph("entro ")
        p._p.append(p._p.makeelement(f"{{{math}}}oMath", {}))
        p.add_run("30")
        q = d.add_paragraph()
        q.add_run("e")._r.append(OxmlElement("w:noBreakHyphen"))
        q.add_run("mail")
        s = d.add_paragraph("entro ")
        ins = OxmlElement("w:ins")
        ins.append(s.add_run("non oltre ")._r)
        s._p.append(ins)
        s.add_run("30")
        first = d.add_paragraph()
        for kind in ("begin", "separate"):
            first.add_run()._r.append(element("w:fldChar", fldCharType=kind))
        second = d.add_paragraph("voce di sommario")
        second.add_run()._r.append(element("w:fldChar", fldCharType="end"))
        for old in ("entro 30", "email", "non oltre", "voce"):
            self.assertEqual(h.replace_text(d, old, "X"), 0, old)

    def test_tracked_paragraph_delete_and_insert_accept_and_reject_cleanly(self):
        d = Document()
        d.sections[0].header.paragraphs[0].text = "Bozza del 2026"
        for line in ("Primo", "Da togliere", "Ultimo"):
            d.add_paragraph(line)
        src = self.saved(d)
        r, one = self.track(src, "delete", "Da togliere")
        self.assertEqual(r.returncode, 0, r.stderr)
        r, two = self.track(one, "insert-paragraph", "Ultimo", "Aggiunto\nAncora")
        self.assertEqual(r.returncode, 0, r.stderr)
        r, three = self.track(two, "replace", "Bozza", "Versione")
        self.assertEqual(r.returncode, 0, r.stderr)
        clean, back = self.new(), self.new()
        for command, out in (("accept", clean), ("reject", back)):
            r = run("revisions.py", command, three, out)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse(Document(out).element.xpath("//w:ins | //w:del"))
        self.assertEqual(paragraphs(clean), ["Primo", "Ultimo", "Aggiunto", "Ancora"])
        self.assertEqual(paragraphs(back), ["Primo", "Da togliere", "Ultimo"])
        self.assertEqual(Document(clean).sections[0].header.paragraphs[0].text, "Versione del 2026")
        self.assertEqual(Document(back).sections[0].header.paragraphs[0].text, "Bozza del 2026")
        r = run("revisions.py", "verify", src, three)
        self.assertEqual(r.returncode, 0, r.stdout)
        edited = Document(three)
        edited.paragraphs[0].runs[0].text = "Primo di nascosto"
        r = run("revisions.py", "verify", src, self.saved(edited))
        self.assertEqual(r.returncode, 1)
        self.assertIn("nascosto", r.stdout)

    def test_formatting_and_row_revisions_and_unknown_types(self):
        d = Document()
        run_ = d.add_paragraph().add_run("grassetto")
        run_.bold = True
        change = element("w:rPrChange", id="1", author="A")
        change.append(OxmlElement("w:rPr"))
        run_._r.rPr.append(change)
        table = d.add_table(rows=2, cols=1)
        table.cell(0, 0).text, table.cell(1, 0).text = "resta", "nuova"
        table.rows[1]._tr.get_or_add_trPr().append(element("w:ins", id="2", author="A"))
        src = self.saved(d)
        for command, bold, rows in (("accept", True, 2), ("reject", None, 1)):
            out = self.new()
            self.assertEqual(run("revisions.py", command, src, out).returncode, 0)
            result = Document(out)
            self.assertEqual(result.paragraphs[0].runs[0].bold, bold)
            self.assertEqual(len(result.tables[0].rows), rows)
            self.assertFalse(result.element.xpath("//w:rPrChange"))
        table.cell(0, 0)._tc.get_or_add_tcPr().append(element("w:cellIns", id="3", author="A"))
        out = self.new()
        r = run("revisions.py", "accept", self.saved(d), out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("cellIns", r.stderr)
        self.assertFalse(out.exists())

    def test_comments_on_a_phrase_with_reply_and_resolved(self):
        d = Document()
        p = d.add_paragraph()
        p.add_run("Pagamento entro 30 gi").bold = True
        p.add_run("orni dalla fattura.")
        src, one, two, three = self.saved(d), self.new(), self.new(), self.new()
        r = run("comments.py", src, one, "--author", "Anna Bianchi", "add", "30 giorni", "Verificare.")
        self.assertEqual(r.returncode, 0, r.stderr)
        xml = Document(one).paragraphs[0]._p
        start = xml.xpath("./w:commentRangeStart")[0]
        covered, node = "", start.getnext()
        while node.tag != qn("w:commentRangeEnd"):
            covered += "".join(t.text for t in node.iter(qn("w:t")))
            node = node.getnext()
        self.assertEqual(covered, "30 giorni")
        self.assertEqual(Document(one).paragraphs[0].text, "Pagamento entro 30 giorni dalla fattura.")
        self.assertEqual(run("comments.py", one, two, "--author", "Luca", "reply", "0", "Confermato.").returncode, 0)
        r = run("comments.py", two, three, "resolve", "0")
        self.assertEqual(r.returncode, 0, r.stderr)
        with zipfile.ZipFile(three) as z:
            extended = z.read("word/commentsExtended.xml")
        self.assertIn(b"paraIdParent", extended)
        self.assertIn(b'done="1"', extended)
        self.assertEqual([c.text for c in Document(three).comments], ["Verificare.", "Confermato."])
        code, out = problems(three)
        self.assertEqual(code, 0, out)

    def test_check_finds_package_damage_and_losses_against_the_original(self):
        d = h.new_document()
        h.para(d, "Testo")
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "red").save(buf, "PNG")
        buf.seek(0)
        d.add_picture(buf, width=Mm(10))._inline.docPr.set("descr", "quadrato")
        good = self.saved(d)
        self.assertEqual(problems(good)[0], 0, problems(good)[1])
        with zipfile.ZipFile(good) as z:
            self.assertIn(b'w:percent="100"', z.read("word/settings.xml"))
        bad = self.new()
        with zipfile.ZipFile(good) as zin, zipfile.ZipFile(bad, "w") as zout:
            for item in zin.infolist():
                if not item.filename.startswith("word/media/"):
                    zout.writestr(item, zin.read(item))
            zout.writestr("word/strano.dat", b"x")
        r = run("describe.py", bad, "--check")
        self.assertIn("broken relationship", r.stdout + r.stderr)
        self.assertIn("no content type", r.stdout + r.stderr)
        d = Document()
        d.add_paragraph("senza immagine")
        d.add_paragraph().add_run()._r.append(element("w:commentReference", id="7"))
        r = run("describe.py", self.saved(d), "--check", "--against", good)
        self.assertIn("lost compared", r.stdout)
        self.assertIn("comment reference 7", r.stdout)


def rewrite_zip(src, dst, change):
    """Copy a package through change(name, data) -> (name, data)."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
        for item in zin.infolist():
            zout.writestr(*change(item.filename, zin.read(item)))
    return dst


def control(paragraph, text, properties=()):
    sdt, pr, content = OxmlElement("w:sdt"), OxmlElement("w:sdtPr"), OxmlElement("w:sdtContent")
    for tag in properties:
        pr.append(OxmlElement(tag))
    content.append(paragraph.add_run(text)._r)
    sdt.extend([pr, content])
    paragraph._p.append(sdt)


class DocxSecondReview(DocxReview.__bases__[0]):
    setUp, new, saved, track = DocxReview.setUp, DocxReview.new, DocxReview.saved, DocxReview.track

    def body(self, *lines):
        d = Document()
        for line in lines:
            d.add_paragraph(line)
        return d

    def test_uppercase_rels_cannot_reach_out(self):
        src = self.tmp / "h.docx"
        hostile(src, "http://127.0.0.1:9")
        upper = rewrite_zip(src, self.new(), lambda n, data: (n[:-4] + "RELS" if n.endswith(".rels") else n, data))
        out = self.new()
        self.assertIn("external image", load("render").safe_copy(upper, out))
        with zipfile.ZipFile(out) as z:
            self.assertNotIn(b"127.0.0.1", b"".join(z.read(n) for n in z.namelist()))

    def test_programs_are_never_taken_from_the_current_folder(self):
        render = load("render")
        folder = self.tmp / "zip"
        folder.mkdir()
        (folder / "soffice.exe").write_bytes(b"x")
        (folder / "soffice").write_bytes(b"x")
        render.SOFFICE_PATHS = ()
        previous, env = os.getcwd(), dict(os.environ)
        try:
            os.chdir(folder)
            os.environ.pop("NoDefaultCurrentDirectoryInExePath", None)
            os.environ["PATH"] = os.pathsep.join(["", ".", str(folder)])
            self.assertIsNone(render.find_soffice(folder / "doc.docx"))
        finally:
            os.chdir(previous)
            os.environ.clear()
            os.environ.update(env)
        if os.name == "nt":
            self.assertTrue(Path(render.powershell()).is_absolute() and Path(render.powershell()).is_file())
            self.assertNotIn('Popen(["powershell"', (SCRIPTS / "render.py").read_text(encoding="utf-8"))

    def test_only_a_word_started_by_us_is_taken_at_the_deadline(self):
        render = load("render")
        auto = r'"C:\x\WINWORD.EXE" /Automation -Embedding'
        self.assertEqual(render.started_by_us({1: auto}, {1: auto, 2: auto, 3: r'"C:\x\WINWORD.EXE" a.docx'}), [2])
        if os.name == "nt":
            self.assertIsInstance(render.word_processes(), dict)

    def test_verify_sees_every_kind_of_untracked_change(self):
        d = self.body("Prezzo ")
        p = d.paragraphs[0]
        ins = element("w:ins", id="1", author="B", date="2026-01-01T00:00:00Z")
        ins.append(p.add_run("10%")._r)
        p._p.append(ins)
        d.add_paragraph("non rimborsabile")
        d.core_properties.title = "Alfa"
        base = self.saved(d)

        def changed(edit):
            doc = Document(base)
            edit(doc)
            r = run("revisions.py", "verify", base, self.saved(doc))
            return r.returncode, r.stdout

        def vanish(doc):
            doc.paragraphs[1].runs[0].font.hidden = True

        def inside_others(doc):
            doc.element.xpath("//w:ins//w:t")[0].text = "1%"

        def drop_others(doc):
            node = doc.element.xpath("//w:ins")[0]
            node.getparent().remove(node)

        def title(doc):
            doc.core_properties.title = "Gamma"

        def numbering(doc):
            doc.paragraphs[1].style = "List Number"

        def symbol(doc):
            doc.paragraphs[1].runs[0]._r.append(element("w:sym", font="Wingdings", char="F0FE"))

        self.assertEqual(changed(lambda doc: None)[0], 0)
        for edit in (vanish, inside_others, drop_others, title, numbering, symbol):
            code, out = changed(edit)
            self.assertEqual(code, 1, f"{edit.__name__}: {out}")
        renamed = rewrite_zip(base, self.new(), lambda n, data: (
            n.replace("word/document.xml", "word/document2.xml").replace("_rels/document.xml", "_rels/document2.xml"),
            data.replace(b"word/document.xml", b"word/document2.xml")))
        edited = rewrite_zip(renamed, self.new(), lambda n, data: (n, data.replace(b"rimborsabile", b"rinnovabile")))
        self.assertEqual(run("revisions.py", "verify", renamed, renamed).returncode, 0)
        self.assertEqual(run("revisions.py", "verify", renamed, edited).returncode, 1)

    def test_tracked_work_and_added_comments_still_verify_clean(self):
        d = self.body("Il termine è di 30 giorni.", "Riga da togliere", "Fine")
        d.sections[0].header.paragraphs[0].text = "bozza"
        src = self.saved(d)
        _, one = self.track(src, "replace", "30 giorni", "60\tgiorni\ncirca")
        _, two = self.track(one, "delete", "Riga da togliere")
        _, three = self.track(two, "insert-paragraph", "Fine", "Nuovo")
        _, four = self.track(three, "replace", "bozza", "finale")
        five = self.new()
        self.assertEqual(run("comments.py", four, five, "--author", "A", "add", "termine", "ok").returncode, 0)
        r = run("revisions.py", "verify", src, five)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(Document(one).element.xpath("//w:ins/w:r/w:br"))

    def test_strict_files_are_refused_not_silently_passed(self):
        src = self.saved(self.body("x"))
        strict = rewrite_zip(src, self.new(), lambda n, data: (n, data.replace(
            b"http://schemas.openxmlformats.org/wordprocessingml/2006/main",
            b"http://purl.oclc.org/ooxml/wordprocessingml/main")))
        out = self.new()
        for args in (("accept", strict, out), ("reject", strict, out), ("verify", strict, strict)):
            r = run("revisions.py", *args)
            self.assertEqual(r.returncode, 1, args[0])
            self.assertIn("Strict", r.stderr)
        self.assertFalse(out.exists())

    def test_replace_leaves_pieces_of_numbers_and_reports_what_stays(self):
        d = self.body("Entro 130 giorni.", "Entro 30 giorni.", "Art. 40 Foro", "Art. 4 Pagamenti", "vedi Art. 4.1")
        src = self.saved(d)
        r, out = self.track(src, "replace", "30 giorni", "60 giorni")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("NOT changed", r.stdout)
        self.assertIn("[30 giorni -> 60 giorni]", r.stdout)
        self.assertEqual(paragraphs(out)[:2], ["Entro 130 giorni.", "Entro 60 giorni."])
        _, out = self.track(src, "insert-after", "Art. 4", " (rinnovo)")
        self.assertEqual(paragraphs(out)[2:], ["Art. 40 Foro", "Art. 4 (rinnovo) Pagamenti", "vedi Art. 4.1"])
        r, out = self.track(src, "insert-paragraph", "Art. 4", "Comma")
        self.assertEqual(paragraphs(out).count("Comma"), 1, r.stdout + r.stderr)
        r, out = self.track(src, "insert-paragraph", "Entro", "Comma")
        self.assertEqual(r.returncode, 1)
        self.assertFalse(out.exists())
        self.assertEqual(self.track(self.saved(self.body("a e a")), "insert-paragraph", "a", "n")[0].returncode, 0)
        doc = Document(src)
        result = h.replace_text(doc, "30 giorni", "60 giorni")
        self.assertEqual((int(result), len(result.left)), (1, 1))
        self.assertEqual(doc.paragraphs[0].text, "Entro 130 giorni.")
        self.assertEqual(h.replace_text(doc, "30 giorni", "x", partial=True), 1)
        out = self.new()
        r = run("comments.py", src, out, "--author", "A", "add", "Art. 4 ", "x")
        self.assertIn("Art. 4 Pagamenti", [p.text for p in Document(out).paragraphs
                                           if p._p.xpath("./w:commentRangeStart")])

    def test_footnotes_comments_and_links_left_behind_are_counted(self):
        d = self.body("Entro 30 giorni.")
        d.add_comment(runs=d.paragraphs[0].runs, text="Confermare i 30 giorni", author="B")
        h.add_hyperlink(d.paragraphs[0], "mailto:a@old.example", "scrivi")
        src = self.saved(d)
        r, _ = self.track(src, "replace", "30 giorni", "60 giorni")
        self.assertEqual(r.returncode, 1)
        self.assertIn("comments.xml", r.stdout)
        result = h.replace_text(Document(src), "a@old.example", "b@new.example")
        self.assertTrue(any("link target" in line for line in result.left), result.left)

    def test_bound_controls_are_left_and_placeholders_are_released(self):
        d = self.body("Titolo: ")
        control(d.paragraphs[0], "Offerta Alfa", ["w:dataBinding"])
        result = h.replace_text(d, "Offerta Alfa", "Offerta Beta")
        self.assertEqual(int(result), 0)
        self.assertTrue(result.left)
        with self.assertRaises(ValueError):
            h.set_text(d.paragraphs[0], "x")
        d = self.body("Cliente: ")
        control(d.paragraphs[0], "Fare clic qui", ["w:showingPlcHdr"])
        src = self.saved(d)
        self.assertIn("placeholder", problems(src)[1])
        self.assertEqual(h.replace_text(d, "Fare clic qui", "ACME Srl"), 1)
        self.assertFalse(d.element.xpath("//w:showingPlcHdr"))

    def test_set_text_refuses_tracked_changes(self):
        d = self.body("Prezzo ")
        ins = element("w:ins", id="1", author="B")
        ins.append(d.paragraphs[0].add_run("vecchio ")._r)
        d.paragraphs[0]._p.append(ins)
        with self.assertRaises(ValueError):
            h.set_text(d.paragraphs[0], "Prezzo 200")

    def test_texts_with_quotes_come_from_utf8_files(self):
        src = self.saved(self.body('60 giorni (il "Termine")'))
        for name, value in (("old.txt", '(il "Termine")'), ("new.txt", '(la "Scadenza")')):
            (self.tmp / name).write_text(value + "\n", encoding="utf-8-sig")
        out = self.new()
        r = run("track.py", src, out, "--author", "A", "replace", "--text-file", self.tmp / "old.txt",
                "--new-file", self.tmp / "new.txt")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(paragraphs(out), ['60 giorni (la "Scadenza")'])
        noted = self.new()
        r = run("comments.py", out, noted, "--author", "A", "add", "--phrase-file", self.tmp / "new.txt",
                "--text-file", self.tmp / "old.txt")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([c.text for c in Document(noted).comments], ['(il "Termine")'])

    def test_replies_and_page_break_hints_in_comments(self):
        d = self.body("Pagamento entro ")
        d.paragraphs[0].add_run("30 giorni")._r.insert(0, OxmlElement("w:lastRenderedPageBreak"))
        one, two, three = self.new(), self.new(), self.new()
        r = run("comments.py", self.saved(d), one, "--author", "A", "add", "entro 30 giorni", "x")
        self.assertEqual(r.returncode, 0, r.stderr)
        run("comments.py", one, two, "--author", "B", "reply", "0", "y")
        r = run("comments.py", two, three, "resolve", "1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("resolve 0", r.stderr)

    def test_placeholders_anywhere_and_lost_text(self):
        d = self.body("Penale del 10% per ogni settimana di ritardo.", "Clausola finale.")
        t = d.add_table(rows=1, cols=1)
        inner = t.cell(0, 0).add_table(rows=1, cols=1)
        inner.cell(0, 0).text = "{{importo}}"
        control(d.add_paragraph(), "[INSERIRE NOME]")
        for marker in ("Data XX/XX/2026", "Importo [\u25cf]", "<<DATA>>", "Codice ______"):
            d.add_paragraph(marker)
        d.add_paragraph("Firma ______________")
        src = self.saved(d)
        out = problems(src)[1]
        self.assertEqual(out.count("placeholder"), 6, out)
        edited = Document(src)
        first = edited.paragraphs[0]._p
        first.getparent().remove(first)
        r = run("describe.py", self.saved(edited), "--against", src)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Penale del 10%", r.stdout)



def add_code(paragraph, code, shown="x", plain=False):
    """A complex field; plain=True writes the code as ordinary text, which Word accepts too."""
    def run_with(tag, **attrs):
        r = OxmlElement("w:r")
        el = element(tag, **{k: v for k, v in attrs.items()})
        r.append(el)
        paragraph._p.append(r)
        return el
    run_with("w:fldChar", fldCharType="begin")
    run_with("w:t" if plain else "w:instrText").text = code
    run_with("w:fldChar", fldCharType="separate")
    run_with("w:t").text = shown
    run_with("w:fldChar", fldCharType="end")


class DocxThirdReview(DocxSecondReview.__bases__[0]):
    setUp, new, saved, track = DocxReview.setUp, DocxReview.new, DocxReview.saved, DocxReview.track
    body = DocxSecondReview.body

    def verify(self, a, b):
        r = run("revisions.py", "verify", a, b)
        return r.returncode, r.stdout + r.stderr

    def edited(self, path, edit):
        doc = Document(path)
        edit(doc)
        return self.saved(doc)

    def test_printed_context_is_the_place_really_changed(self):
        src = self.saved(self.body("Penale: 130 giorni per A; 30 giorni per B."))
        r, _ = self.track(src, "replace", "30 giorni", "60 giorni")
        self.assertIn("per A; [30 giorni -> 60 giorni] per B", r.stdout)
        r, _ = self.track(src, "--first", "delete", "30 giorni")
        self.assertIn("per A; [30 giorni] per B", r.stdout)
        src = self.saved(self.body("Vedi Art. 40 e Art. 4 qui."))
        for mode in ("insert-after", "insert-paragraph"):
            r, _ = self.track(src, mode, "Art. 4", "nuovo")
            self.assertIn("e [Art. 4", r.stdout, mode)

    def test_verify_accepts_others_moves_and_format_changes_but_not_untracked_ones(self):
        d = self.body("penale vale", "spostato", "resto del testo")
        r1 = d.paragraphs[0].runs[0]._r
        change = element("w:rPrChange", id="7", author="Bob", date="2026-01-01T00:00:00Z")
        change.append(OxmlElement("w:rPr"))
        rpr = r1.get_or_add_rPr()
        rpr.append(OxmlElement("w:i"))
        rpr.append(change)
        p = d.paragraphs[1]._p
        for tag, start in (("w:moveFrom", "w:moveFromRangeStart"), ("w:moveTo", "w:moveToRangeStart")):
            mark = element(start, id="20", name="m", author="Bob", date="2026-01-01T00:00:00Z")
            wrap = element(tag, id="21" if tag == "w:moveFrom" else "22", author="Bob", date="2026-01-01T00:00:00Z")
            run_ = OxmlElement("w:r")
            text = OxmlElement("w:t")
            text.text = "spostato "
            run_.append(text)
            wrap.append(run_)
            p.append(mark)
            p.append(wrap)
            p.append(element(start.replace("Start", "End"), id="20"))
        src = self.saved(d)
        r, out = self.track(src, "replace", "penale", "multa")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.verify(src, out)[0], 0, self.verify(src, out)[1])

        def untracked_text(doc):
            doc.element.xpath("//w:t[contains(., 'resto')]")[0].text = "altro testo"

        def copied_change_with_bold(doc):
            target = doc.paragraphs[2].runs[0]._r
            target.insert(0, copy.deepcopy(doc.paragraphs[0]._p.xpath(".//w:rPr[w:rPrChange]")[0]))

        def untracked_in_moved(doc):
            doc.element.xpath("//w:moveTo//w:t")[0].text = "cambiato "

        for edit in (untracked_text, copied_change_with_bold, untracked_in_moved):
            code, text = self.verify(src, self.edited(out, edit))
            self.assertEqual(code, 1, f"{edit.__name__}: {text}")

    def test_verify_joins_a_revision_split_by_an_edit_inside_it(self):
        d = self.body("")
        ins = element("w:ins", id="3", author="Bob", date="2026-01-01T00:00:00Z")
        ins.append(d.paragraphs[0].add_run("uno due")._r)
        d.paragraphs[0]._p.append(ins)
        src = self.saved(d)

        def split(doc, tail="due", mine=True):
            first = doc.element.xpath("//w:ins")[0]
            second = copy.deepcopy(first)
            next(first.iter(qn("w:t"))).text = "uno "
            next(first.iter(qn("w:t"))).set(qn("xml:space"), "preserve")
            next(second.iter(qn("w:t"))).text = tail
            first.addnext(second)
            if mine:
                own = element("w:ins", id="99", author="A", date="2026-01-02T00:00:00Z")
                run_ = copy.deepcopy(second[0])
                run_.xpath("./w:t")[0].text = "e "
                own.append(run_)
                first.addnext(own)

        self.assertEqual(self.verify(src, self.edited(src, split))[0], 0)
        self.assertEqual(self.verify(src, self.edited(src, lambda d: split(d, "tre")))[0], 1)

    def test_update_toc_restores_every_link(self):
        render = load("render")
        d = self.body("Vedi ")
        h.add_hyperlink(d.paragraphs[0], "allegati/relativo.pdf", "allegato")
        h.add_hyperlink(d.paragraphs[0], "https://example.invalid/a#b", "sito")
        src = self.saved(d)
        links, copy_ = {}, self.new()
        render.safe_copy(src, copy_, links)
        self.assertEqual(sorted(links.values()), ["allegati/relativo.pdf", "https://example.invalid/a#b"])
        filled = self.new()
        shutil.copyfile(copy_, filled)
        render.restore_links(filled, src, links, "z1-docx-abc")
        self.assertEqual(render.link_targets(filled), render.link_targets(src))
        broken = rewrite_zip(copy_, self.new(), lambda n, data: (
            n, data.replace(b"https://z1-link.invalid/0", b"file:///C:/Temp/z1-docx-abc/allegati/relativo.pdf")))
        with self.assertRaises(ValueError):
            render.restore_links(broken, src, links, "z1-docx-abc")
        if render.has_word() and not render.low_integrity():
            target = self.new()
            r = run("render.py", src, "--update-toc", target)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(render.link_targets(target), render.link_targets(src))
            with zipfile.ZipFile(target) as z:
                data = b"".join(z.read(n) for n in z.namelist())
            self.assertNotIn(b"z1-docx-", data)
            self.assertNotIn(b"z1-link", data)

    def test_only_local_fields_stay_alive(self):
        d = self.body("a")
        p = d.paragraphs[0]
        url = '"http://127.0.0.1:9/x"'
        add_code(p, "INCLUDEPICTURE" + url)
        add_code(p, "INCLUDETEXT " + url, plain=True)
        add_code(p, "RD" + url)
        add_code(p, '"INCLUDEPICTURE" ' + url)
        add_code(p, "ASK name prompt")
        add_code(p, "PAGE ")
        add_code(p, "= 2+2 ")
        p._p.append(element("w:fldSimple", instr="IMPORT" + url))
        out = self.new()
        load("render").safe_copy(self.saved(d), out)
        with zipfile.ZipFile(out) as z:
            xml = z.read("word/document.xml").decode()
        self.assertNotIn("127.0.0.1", xml)
        self.assertNotIn("ASK", xml)
        self.assertIn("PAGE ", xml)
        self.assertIn("= 2+2", xml)

    def test_headers_stay_on_sections_after_a_cover(self):
        d = h.new_document()
        h.cover(d, "Titolo")
        d.add_section()
        h.save(d, self.new())
        self.assertFalse(d.sections[1].different_first_page_header_footer)
        self.assertTrue(d.sections[0].different_first_page_header_footer)

    def test_insert_paragraph_after_headings_and_section_ends(self):
        d = Document()
        d.add_heading("Art. 3 Foro", 1)
        d.add_paragraph("Ultimo comma.")
        d.add_section()
        d.add_paragraph("Allegato")
        # as Word writes it: the section break belongs to the last paragraph that has text
        holder, comma = d.paragraphs[2]._p, d.paragraphs[1]._p
        comma.get_or_add_pPr().append(holder.xpath("./w:pPr/w:sectPr")[0])
        holder.getparent().remove(holder)
        src = self.saved(d)
        for anchor, extra in (("Art. 3", ()), ("Ultimo comma.", ()), ("Ultimo comma.", ("--style", "Heading 2"))):
            out, clean = self.new(), self.new()
            r = run("track.py", src, out, "--author", "A", "insert-paragraph", anchor, "Nuovo", *extra)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(self.verify(src, out)[0], 0, self.verify(src, out)[1])
            self.assertEqual(run("revisions.py", "reject", out, clean).returncode, 0)
            self.assertEqual(paragraphs(clean), paragraphs(src))
            back = Document(clean)
            self.assertEqual([p.style.name for p in back.paragraphs], [p.style.name for p in Document(src).paragraphs])
            self.assertEqual(len(back.sections), 2)
            new = next(p for p in Document(out).paragraphs if p._p.xpath("./w:ins//w:t[.='Nuovo']"))
            self.assertEqual(new.style.name, "Heading 2" if extra else "Normal")
            accepted = self.new()
            run("revisions.py", "accept", out, accepted)
            self.assertEqual(len(Document(accepted).sections), 2)
            if anchor == "Ultimo comma.":  # the new paragraph stays in the anchor's section
                body = Document(accepted).element.body
                order = ["".join(t.text or "" for t in p.iter(qn("w:t"))) for p in body.iter(qn("w:p"))]
                self.assertTrue(body.xpath("./w:p[w:pPr/w:sectPr]//w:t[.='Nuovo']"), order)

    def test_describe_counts_tracked_text_and_sections_without_a_page_size(self):
        d = self.body("a")
        for i in range(3):
            ins = element("w:ins", id=str(i + 1), author="A")
            p = d.add_paragraph()
            ins.append(p.add_run("comma")._r)
            p._p.append(ins)
        sect = d.sections[0]._sectPr
        for child in list(sect):
            sect.remove(child)
        r = run("describe.py", self.saved(d), "--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_helpers_do_not_alter_text_silently(self):
        d = self.body("Importo:\t100 euro", "riga")
        h.set_text(d.paragraphs[0], "Importo:\t200 euro")
        self.assertEqual(d.paragraphs[0].text, "Importo:\t200 euro")
        self.assertEqual(h.replace_text(d, "riga", "riga A\nriga B\tfine"), 1)
        self.assertEqual(d.paragraphs[1].text, "riga A\nriga B\tfine")
        self.assertFalse(any("\n" in (t.text or "") for t in d.element.iter(qn("w:t"))))
        before = len(d.paragraphs)
        with self.assertRaises(ValueError):
            h.add_table(d, ["a", "b"], [["1", "2", "3"]], caption="c")
        self.assertEqual((len(d.paragraphs), len(d.tables)), (before, 0))


W_NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        'xmlns:v="urn:schemas-microsoft-com:vml" xmlns:x="urn:esca"')
SIGNED_BY = 'w:author="Altro" w:date="2026-01-01T00:00:00Z"'


def marker(kind, extra=""):
    return f'<w:r><w:fldChar {extra} w:fldCharType="{kind}"/></w:r>'


def code_run(text, tag="w:instrText"):
    return f'<w:r><{tag} xml:space="preserve">{text}</{tag}></w:r>'


def whole_field(middle, begin="", shown="res"):
    return (f'<w:p>{marker("begin", begin)}{middle}{marker("separate")}<w:r><w:t>{shown}</w:t></w:r>'
            f'{marker("end")}</w:p>')


class DocxFourthReview(DocxThirdReview.__bases__[0]):
    setUp, new, saved, track = DocxReview.setUp, DocxReview.new, DocxReview.saved, DocxReview.track
    body, verify = DocxSecondReview.body, DocxThirdReview.verify

    def xml(self, body):
        """A package whose body is exactly this XML."""
        from docx.oxml import parse_xml
        d = Document()
        root = d.element.body
        for child in list(root)[:-1]:
            root.remove(child)
        for child in list(parse_xml(f"<w:body {W_NS}>{body}</w:body>")):
            root[-1].addprevious(child)
        return self.saved(d)

    def part_text(self, path, name="word/document.xml"):
        with zipfile.ZipFile(path) as z:
            return z.read(name).decode()

    def test_decoys_cannot_keep_an_outbound_field_alive(self):
        render = load("render")
        link = ' LINK htmlfile "http://127.0.0.1:9/a.htm" "" \\a \\h '
        cases = {
            "foreign element": whole_field(code_run(" PAGE ", "x:instrText") + code_run(link)),
            "foreign attribute": whole_field(code_run(link), begin='x:fldCharType="none"'),
            "false end": whole_field(code_run(" PAGE ", "x:instrText")
                                     + '<w:r><x:fldChar x:fldCharType="end"/></w:r>' + code_run(link)),
            "unsupported branch": whole_field(
                '<w:r><mc:AlternateContent><mc:Choice Requires="x"><w:instrText> PAGE </w:instrText></mc:Choice>'
                '<mc:Fallback/></mc:AlternateContent></w:r>' + code_run(link)),
            "deleted code": whole_field(f'<w:del w:id="7" {SIGNED_BY}>{code_run(" PAGE ", "w:delInstrText")}</w:del>'
                                        + code_run(link)),
            "moved code": whole_field(f'<w:moveFrom w:id="8" {SIGNED_BY}>{code_run(" PAGE ")}</w:moveFrom>'
                                      + code_run(link)),
            "foreign instr": f'<w:p><w:fldSimple x:instr=" PAGE " w:instr=\'{link}\'><w:r><w:t>res</w:t></w:r>'
                             "</w:fldSimple></w:p>",
            "comment in code": whole_field(f"<w:r><w:instrText> PA<!-- -->GE </w:instrText></w:r>"),
        }
        for name, body in cases.items():
            for links in (None, {}):
                out = self.new()
                render.safe_copy(self.xml(body), out, links)
                text = self.part_text(out)
                self.assertNotIn("127.0.0.1", text, name)
                self.assertIn("res", text, name)
        deep = rewrite_zip(self.xml("<w:p/>"), self.new(), lambda n, data: (n, data))
        with zipfile.ZipFile(deep, "a") as z:
            z.writestr("word/header1.dat", f"<a {W_NS}>" + "<x:n>" * 300 + "</x:n>" * 300 + "</a>")
        with self.assertRaises(ValueError):
            render.safe_copy(deep, self.new())

    def test_fields_and_text_boxes_as_word_writes_them(self):
        ins = f'<w:ins w:id="5" {SIGNED_BY}>'
        tracked = (f'<w:p>{ins}{marker("begin")}{code_run(" QUOTE a ")}</w:ins>{marker("separate")}'
                   f'<w:ins w:id="6" {SIGNED_BY}><w:r><w:t>a</w:t></w:r>{marker("end")}</w:ins></w:p>')
        self.assertEqual(load("render").safe_copy(self.xml(tracked), self.new(), {}), set())
        inner = "<w:txbxContent><w:p><w:r><w:t>Casella IBAN</w:t></w:r></w:p></w:txbxContent>"
        box = ('<w:p><w:r><mc:AlternateContent><mc:Choice Requires="w"><w:pict><v:shape id="a"><v:textbox>'
               f'{inner}</v:textbox></v:shape></w:pict></mc:Choice><mc:Fallback><w:pict><v:shape id="b"><v:textbox>'
               f"{inner}</v:textbox></v:shape></w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>")
        src = self.xml(box)
        r, out = self.track(src, "insert-paragraph", "IBAN", "Riga")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.part_text(out).count(">Riga<"), 2)
        self.assertEqual(self.verify(src, out)[0], 0, self.verify(src, out)[1])

    def test_every_helper_the_skill_names_is_importable(self):
        text = (SCRIPTS.parent / "SKILL.md").read_text(encoding="utf-8")
        names = {n for n in re.findall(r"\b([a-z_]+)\(", text) if hasattr(h, n)}
        self.assertIn("portrait", names)
        self.assertEqual(names - set(h.__all__), {"open_template"} - set(h.__all__))

    def test_addresses_never_reach_the_copy_that_is_opened(self):
        src = self.xml('<w:p><w:r><w:pict><v:shape id="s" href="allegati/a.pdf"><v:imagedata '
                       'src="\\\\host\\share\\a.png"/></v:shape></w:pict></w:r></w:p>')
        d = Document(src)
        h.add_hyperlink(d.paragraphs[0], "\\\\host\\share\\x.docx", "rete")
        h.add_hyperlink(d.paragraphs[0], "allegati/relativo.pdf", "allegato")
        out = self.new()
        load("render").safe_copy(self.saved(d), out)
        with zipfile.ZipFile(out) as z:
            data = b"".join(z.read(n) for n in z.namelist())
        for text in (b"host", b"allegati", b"AppData", b"z1-docx"):
            self.assertNotIn(text, data)

    def test_preview_keeps_saved_values_of_user_and_path_fields(self):
        render = load("render")
        d = self.body("a")
        for code, shown in (("FILENAME \\p", "S:\\Arch\\c.docx"), ("USERNAME", "Anna"), ("USERINITIALS", "AB"),
                            ('HYPERLINK "allegati/x.pdf"', "vedi")):
            add_code(d.paragraphs[0], code, shown)
        src = self.saved(d)
        preview, work = self.new(), self.new()
        self.assertEqual(render.safe_copy(src, preview), set())
        text = self.part_text(preview)
        self.assertNotIn("instrText", text)
        self.assertIn("S:\\Arch\\c.docx", text)
        render.safe_copy(src, work, {})
        self.assertEqual(self.part_text(work).count("<w:instrText"), 4)

    def test_insert_paragraph_at_the_end_of_a_cell_marks_the_anchor(self):
        d = self.body("Prima.")
        table = d.add_table(rows=2, cols=2)
        for cell, text in zip((c for r in table.rows for c in r.cells), ("Voce", "Importo", "Licenza", "120")):
            cell.text = text
        d.add_paragraph("Dopo.")
        src = self.saved(d)
        for anchor in ("Licenza", "120", "Dopo."):
            r, out = self.track(src, "insert-paragraph", anchor, "Nota")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            doc = Document(out)
            anchor_p = next(p for p in doc.element.body.iter(qn("w:p"))
                            if "".join(t.text for t in p.iter(qn("w:t"))) == anchor)
            self.assertTrue(anchor_p.xpath("./w:pPr/w:rPr/w:ins"), anchor)
            self.assertFalse(anchor_p.getnext().xpath("./w:pPr/w:rPr/w:ins"), anchor)
            self.assertEqual(self.verify(src, out)[0], 0, self.verify(src, out)[1])

    def test_set_text_leaves_text_boxes_and_field_results_alone(self):
        box = ('<w:r><w:pict><v:shape id="s" style="width:100pt;height:50pt"><v:textbox><w:txbxContent><w:p><w:r>'
               '<w:t>Banca</w:t><w:tab/><w:t>IBAN</w:t><w:br/><w:t>due</w:t></w:r></w:p></w:txbxContent></v:textbox>'
               "</v:shape></w:pict></w:r>")
        src = self.xml(f'<w:p><w:r><w:t>Testo</w:t><w:tab/><w:t>vecchio</w:t></w:r>{box}</w:p>'
                       f'<w:p><w:r><w:t>Vedi</w:t></w:r>{marker("begin")}{code_run(" REF x ")}{marker("separate")}'
                       f'<w:r><w:t>3.1</w:t><w:tab/><w:t>Titolo</w:t></w:r>{marker("end")}</w:p>')
        d = Document(src)
        for paragraph in d.paragraphs:
            h.set_text(paragraph, "Nuovo")
        inner = d.element.body.xpath(".//w:txbxContent")[0]
        self.assertEqual((len(list(inner.iter(qn("w:tab")))), len(list(inner.iter(qn("w:br"))))), (1, 1))
        self.assertEqual(len(d.paragraphs[1]._p.xpath(".//w:r/w:tab")), 1)
        h.set_text(d.paragraphs[0].runs[1], "x")
        self.assertEqual(len(list(inner.iter(qn("w:tab")))), 1)

    def test_verify_sees_reference_runs_moved_comments_and_custom_data(self):
        d = self.body("prima frase", "seconda frase")
        d.add_comment(runs=d.paragraphs[0].runs, text="nota", author="B")
        src = self.saved(d)
        custom = (b'<?xml version="1.0"?><dati><revision>1</revision><Pages>2</Pages><zoom>3</zoom>'
                  b'<t>a<b/>coda</t></dati>')
        with zipfile.ZipFile(src, "a") as z:
            z.writestr("customXml/item9.xml", custom)

        def extra_text(name, data):
            if name == "word/document.xml":
                data = re.sub(rb"(<w:commentReference [^>]*/>)", rb"\1<w:t>aggiunto</w:t>", data)
            return name, data

        def moved(name, data):
            if name == "word/document.xml":
                start = re.search(rb"<w:commentRangeStart [^>]*/>", data)[0]
                end = re.search(rb"<w:commentRangeEnd [^>]*/>", data)[0]
                data = data.replace(start, b"").replace(end, b"")
                at = data.index(b"seconda")
                at = data.rindex(b"<w:r>", 0, at)
                data = data[:at] + start + data[at:].replace(b"</w:r>", b"</w:r>" + end, 1)
            return name, data

        changes = [extra_text, moved]
        for old, value in ((b"<revision>1", b"<revision>9"), (b"<Pages>2", b"<Pages>9"), (b"<zoom>3", b"<zoom>9"),
                           (b"coda", b"altro")):
            changes.append(lambda n, data, old=old, value=value: (n, data.replace(old, value)
                                                                  if n == "customXml/item9.xml" else data))
        self.assertEqual(self.verify(src, rewrite_zip(src, self.new(), lambda n, data: (n, data)))[0], 0)
        for number, change in enumerate(changes):
            code, text = self.verify(src, rewrite_zip(src, self.new(), change))
            self.assertEqual(code, 1, f"case {number}: {text}")

    def test_describe_without_default_style_and_with_tracked_headings(self):
        d = Document()
        d.add_heading("Uno", 1)
        p = d.add_paragraph(style="Heading 2")
        ins = element("w:ins", id="1", author="A")
        ins.append(p.add_run("Due")._r)
        p._p.append(ins)
        d.add_heading("Tre", 3)
        r = run("describe.py", self.saved(d), "--check")
        self.assertNotIn("heading jumps", r.stdout)
        src = self.saved(self.body("a"))
        bare = rewrite_zip(src, self.new(), lambda n, data: (n, data.replace(b'w:default="1"', b"")))
        r = run("describe.py", bare)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_restore_finds_properties_under_another_name(self):
        render = load("render")
        d = self.body("a")
        d.core_properties.author = "Studio Rossi"
        src = self.saved(d)
        odd = b"package/services/metadata/core-properties/abc.psmdcp"
        renamed = rewrite_zip(src, self.new(), lambda n, data: (
            odd.decode() if n == "docProps/core.xml" else n, data.replace(b"docProps/core.xml", odd)))
        filled = self.new()
        shutil.copyfile(src, filled)
        word = Document(filled)
        word.core_properties.author = "Utente Office"
        word.save(filled)
        render.restore_links(filled, renamed, {}, "z1-docx-abc")
        self.assertEqual(Document(filled).core_properties.author, "Studio Rossi")

    def test_style_context_tables_and_orientation(self):
        d = self.body("Titolo", "Clausola uno.")
        d.paragraphs[0].runs[0].bold = True
        d.paragraphs[0].paragraph_format.left_indent = Mm(10)
        src = self.saved(d)
        r, out = self.track(src, "--style", "Heading 1", "insert-paragraph", "Titolo", "Nuovo")
        new = Document(out).paragraphs[1]._p
        self.assertFalse(new.xpath(".//w:b | ./w:pPr/w:ind"))
        r, _ = self.track(src, "--style", "Default Paragraph Font", "insert-paragraph", "Titolo", "N")
        self.assertEqual(r.returncode, 1)
        r, _ = self.track(src, "insert-after", "Clausola", " (bis)")
        self.assertIn("[Clausola]{+ (bis)+}", r.stdout)
        doc = h.new_document()
        table = h.add_table(doc, ["a", "b"], [[None, 1]])
        self.assertEqual(table.rows[1].cells[0].text, "")
        h.landscape(doc.add_section())
        h.portrait(doc.add_section())
        self.assertLess(doc.sections[-1].page_width, doc.sections[-1].page_height)

    def test_accept_matches_word_before_a_table_and_at_a_section_end(self):
        mark = f'<w:pPr><w:rPr><w:del w:id="3" {SIGNED_BY}/></w:rPr></w:pPr>'
        table = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:tc><w:p><w:r>'
                 "<w:t>cella</w:t></w:r></w:p></w:tc></w:tr></w:tbl>")
        section = f'<w:pPr><w:rPr><w:del w:id="4" {SIGNED_BY}/></w:rPr><w:sectPr/></w:pPr>'
        src = self.xml(f"<w:p>{mark}{code_run('abc', 'w:t')}</w:p>{table}"
                       f"<w:p>{section}{code_run('def', 'w:t')}</w:p><w:p>{code_run('ghi', 'w:t')}</w:p>")
        out = self.new()
        self.assertEqual(run("revisions.py", "accept", src, out).returncode, 0)
        d = Document(out)
        self.assertEqual(d.tables[0].cell(0, 0).text, "abccella")
        self.assertEqual([p.text for p in d.paragraphs], ["defghi"])
        self.assertEqual(len(d.sections), 1)

    def test_update_toc_with_tracking_on_signs_nothing(self):
        render = load("render")
        d = self.body("Testo")
        d.add_heading("Capitolo", 1)
        h.add_toc(d)
        d.settings.element.insert(0, OxmlElement("w:trackRevisions"))
        src = self.saved(d)
        work = self.new()
        render.safe_copy(src, work, {})
        self.assertNotIn("trackRevisions", self.part_text(work, "word/settings.xml"))
        if render.has_word() and not render.low_integrity():
            target = self.new()
            r = run("render.py", src, "--update-toc", target)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(render.authors(target), render.authors(src))
            self.assertIn("trackRevisions", self.part_text(target, "word/settings.xml"))
            self.assertNotIn("<w:ins ", self.part_text(target))

    def test_preview_pdf_names_neither_the_user_nor_the_temporary_folder(self):
        render = load("render")
        if not render.has_word() or render.low_integrity():
            self.skipTest("needs Word")
        import pypdfium2 as pdfium
        d = self.body("Vedi ")
        h.add_hyperlink(d.paragraphs[0], "allegati/relativo.pdf", "allegato")
        add_code(d.sections[0].header.paragraphs[0], "FILENAME \\p", "contratto.docx")
        add_code(d.paragraphs[0], 'HYPERLINK "allegati/y.pdf"', "altro")
        out = self.tmp / "pdfcheck"
        r = run("render.py", self.saved(d), "--out", out, "--engine", "word", "--dpi", "20")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pdf = next(out.glob("*.pdf"))
        data = pdf.read_bytes()
        document = pdfium.PdfDocument(str(pdf))
        text = "".join(page.get_textpage().get_text_range() for page in document)
        document.close()
        self.assertIn("contratto.docx", text)
        for secret in ("z1-docx", "AppData", "allegati"):
            self.assertNotIn(secret, text)
            self.assertNotIn(secret.encode(), data)


class DocxFifthReview(DocxFourthReview.__bases__[0]):
    setUp, new, saved, track = DocxReview.setUp, DocxReview.new, DocxReview.saved, DocxReview.track
    body, xml, part_text = DocxSecondReview.body, DocxFourthReview.xml, DocxFourthReview.part_text

    LINK = ' LINK htmlfile "http://127.0.0.1:9/a.htm" "" \\a \\h '

    def codes(self, path, name="word/document.xml"):
        return re.findall(r"<w:instrText[^>]*>([^<]*)</w:instrText>", self.part_text(path, name))

    def test_hidden_text_cannot_change_the_code_word_reads(self):
        render = load("render")
        for hide in ("vanish", "specVanish", "webHidden"):
            hidden = f'<w:r><w:rPr><w:{hide}/></w:rPr><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
            for links in (None, {}):
                out = self.new()
                render.safe_copy(self.xml(whole_field(hidden + code_run(self.LINK))), out, links)
                text = self.part_text(out)
                self.assertNotIn("127.0.0.1", text, hide)
                self.assertNotIn("instrText", text, hide)
        # a kept code is written again: one run of ours, visible, nothing of the original formatting
        kept = (f'<w:r><w:rPr><w:vanish/></w:rPr><w:instrText xml:space="preserve"> QUO</w:instrText></w:r>'
                f'<w:r><w:rPr><w:rStyle w:val="Nasc"/></w:rPr><w:instrText>TE  “a b” </w:instrText></w:r>')
        out = self.new()
        self.assertEqual(render.safe_copy(self.xml(whole_field(kept)), out), set())
        self.assertEqual(self.codes(out), [' QUOTE "a b" '])
        text = self.part_text(out)
        self.assertNotIn("Nasc", text)
        self.assertIn('<w:rPr><w:vanish w:val="0"/></w:rPr><w:instrText', text)
        simple = self.xml('<w:p><w:fldSimple w:instr=" PAGE  LINK x "><w:r><w:t>res</w:t></w:r></w:fldSimple></w:p>')
        self.assertIn("field PAGE", render.safe_copy(simple, self.new()))

    def test_closed_grammar_and_nested_fields(self):
        render = load("render")
        for code in (' TOC \\o "1-3" \\h \\z \\u ', " SEQ Tabella \\* ARABIC ", ' DATE \\@ "dd/MM/yyyy" ', "= 2+2",
                     " REF segna \\h ", " PAGE \\* MERGEFORMAT "):
            self.assertIsNotNone(render._rebuild(code), code)
        for code in (" PAGE x ", " PAGE \\q ", ' REF "a ', " REF a b ", " DATE \\@ ", " = 1 LINK\\x ", " LINK a "):
            self.assertIsNone(render._rebuild(code), code)

        def nested(outer):
            return (f'<w:p>{marker("begin")}{code_run(outer)}{marker("begin")}{code_run(" PAGE ")}{marker("separate")}'
                    f'<w:r><w:t>7</w:t></w:r>{marker("end")}{code_run(" = 1 1 2 ")}{marker("separate")}'
                    f'<w:r><w:t>res</w:t></w:r>{marker("end")}</w:p>')

        out = self.new()
        self.assertEqual(render.safe_copy(self.xml(nested(" IF ")), out), set())
        self.assertEqual(self.codes(out), [" IF ", " PAGE ", " = 1 1 2 "])
        self.assertNotIn(">7<", self.part_text(out))
        out = self.new()
        self.assertIn("field DATE", render.safe_copy(self.xml(nested(" DATE ")), out))
        self.assertEqual(self.codes(out), [])
        self.assertIn("res", self.part_text(out))

    def test_copy_to_be_saved_shows_word_toc_codes_only_and_gets_every_code_back(self):
        render = load("render")
        own = (" USERNAME ", ' HYPERLINK "allegati/y.pdf" ', " FILENAME \\p ")
        body = "".join(whole_field(code_run(c.replace('"', "&quot;")), begin='w:dirty="true"') for c in own)
        src = self.xml(body + whole_field(code_run(" PAGE ")))
        out, fields = self.new(), render.Fields()
        self.assertEqual(render.safe_copy(src, out, {}, fields), set())
        shown = self.codes(out)
        self.assertEqual(shown[3], " PAGE ")
        self.assertTrue(all(c.startswith(' QUOTE "z1-field-') for c in shown[:3]), shown)
        self.assertNotIn("dirty", self.part_text(out))
        with zipfile.ZipFile(out) as z:
            root = render._parse(z.read("word/document.xml"))
        used = set()
        render._restore_fields(root, fields, used)
        xml = render.etree.tostring(root, encoding="unicode")
        self.assertEqual(re.findall(r"<w:instrText[^>]*>([^<]*)</w:instrText>", xml), [*own, " PAGE "])
        self.assertEqual(xml.count("dirty"), 3)
        self.assertFalse(fields.required - used)

    def test_tracked_change_of_a_field_code_survives_the_copy_to_be_saved(self):
        render = load("render")
        code = "HYPERLINK &quot;allegati/listino.pdf&quot;"
        body = (f'<w:p>{marker("begin")}<w:ins w:id="2" {SIGNED_BY}>{code_run(code)}</w:ins>'
                f'<w:del w:id="3" {SIGNED_BY}>{code_run(code, "w:delInstrText")}</w:del>{marker("separate")}'
                f'<w:r><w:t>allegato</w:t></w:r>{marker("end")}</w:p>')
        src, out, fields = self.xml(body), self.new(), render.Fields()
        self.assertEqual(render.safe_copy(src, out, {}, fields), set())
        self.assertNotIn("listino", self.part_text(out))
        with zipfile.ZipFile(out) as z:
            root = render._parse(z.read("word/document.xml"))
        render._restore_fields(root, fields, set())
        xml = render.etree.tostring(root, encoding="unicode")
        self.assertEqual(xml.count("allegati/listino.pdf"), 2)
        self.assertRegex(xml, r"<w:ins [^>]*><w:r><w:instrText")
        self.assertRegex(xml, r"<w:del [^>]*><w:r><w:delInstrText")
        link = body.replace(code, "LINK x y")  # an outbound code is still refused
        self.assertIn("field LINK", render.safe_copy(self.xml(link), self.new(), {}))

    def test_preview_copy_asks_for_no_update(self):
        render = load("render")
        d = self.body("Testo")
        h.update_fields_on_open(d)
        add_code(d.paragraphs[0], "PAGE", "1")
        d.paragraphs[0]._p.xpath(".//w:fldChar")[0].set(qn("w:dirty"), "true")
        for links in (None, {}):
            out = self.new()
            render.safe_copy(self.saved(d), out, links)
            self.assertNotIn("updateFields", self.part_text(out, "word/settings.xml"))
            self.assertNotIn("dirty", self.part_text(out))

    def test_update_toc_keeps_codes_names_and_flags(self):
        render = load("render")
        if not render.has_word() or render.low_integrity():
            self.skipTest("needs Word")
        d = self.body("Testo ")
        h.add_toc(d)
        d.add_heading("Capitolo", 1)
        h.update_fields_on_open(d)
        codes = ("USERNAME", "USERINITIALS")
        for code, shown in zip(codes, ("Anna Bianchi", "AB")):
            add_code(d.sections[0].header.paragraphs[0], f" {code} ", shown)
        d.sections[0].header.paragraphs[0]._p.xpath(".//w:fldChar")[0].set(qn("w:dirty"), "true")
        relative = (f'<w:p><w:ins w:id="50" {SIGNED_BY}>{marker("begin")}'
                    f'{code_run(" HYPERLINK &quot;allegati/listino.pdf&quot; ")}{marker("separate")}'
                    f'<w:r><w:t>listino</w:t></w:r>{marker("end")}</w:ins></w:p>')
        from docx.oxml import parse_xml
        d.element.body[-1].addprevious(parse_xml(f"<w:body {W_NS}>{relative}</w:body>")[0])
        src, out = self.saved(d), self.new()
        r = run("render.py", src, "--update-toc", out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        header = next(n for n in zipfile.ZipFile(out).namelist() if re.match(r"word/header\d", n)
                      and "USERNAME" in self.part_text(out, n))
        self.assertEqual([c.strip() for c in self.codes(out, header)], list(codes))
        self.assertIn("Anna Bianchi", self.part_text(out, header))
        self.assertIn('w:dirty="true"', self.part_text(out, header))
        self.assertIn("updateFields", self.part_text(out, "word/settings.xml"))
        self.assertIn(" HYPERLINK &quot;allegati/listino.pdf&quot; ".replace("&quot;", '"'), self.codes(out))
        self.assertNotIn("z1-field", self.part_text(out))

    def with_parts(self, doc_body, parts, rels=""):
        def change(name, data):
            if name == "word/_rels/document.xml.rels":
                data = data.replace(b"</Relationships>", rels.encode() + b"</Relationships>")
            return name, data

        out = rewrite_zip(self.xml(doc_body), self.new(), change)
        with zipfile.ZipFile(out, "a") as z:
            for name, data in parts.items():
                z.writestr(name, data)
        return out

    def test_imported_chunk_svg_doctype_cid_and_custom_xml_instructions(self):
        render = load("render")
        rel = ('<Relationship Id="rId{}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/{}" '
               'Target="{}"/>')
        src = self.with_parts(
            '<w:altChunk r:id="rId901"/><w:p><w:r><w:pict><v:shape id="a"><v:imagedata '
            'xmlns:o="urn:schemas-microsoft-com:office:office" o:href="cid:image001@x"/></v:shape></w:pict></w:r></w:p>',
            {"word/chunk.html": "<html><body><p>senza chiusura</body></html>",
             "word/media/a.svg": '<?xml version="1.0"?><!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "x.dtd">'
                                 '<svg xmlns="http://www.w3.org/2000/svg"><rect/></svg>',
             "customXml/item1.xml": '<?xml version="1.0"?><?mso-contentType ?><a/>'},
            rel.format(901, "aFChunk", "chunk.html"))
        for links in (None, {}):
            out = self.new()
            notes = render.safe_copy(src, out, links)
            self.assertEqual(notes, {"imported chunk"})
            with zipfile.ZipFile(out) as z:
                self.assertNotIn("word/chunk.html", z.namelist())
                self.assertNotIn(b"aFChunk", z.read("word/_rels/document.xml.rels"))
                self.assertNotIn(b"DOCTYPE", z.read("word/media/a.svg"))
                self.assertIn(b"rect", z.read("word/media/a.svg"))
                self.assertIn(b"mso-contentType", z.read("customXml/item1.xml"))
            self.assertIn("cid:image001@x", self.part_text(out))

    def test_text_box_is_one_place_and_first_changes_both_copies(self):
        inner = "<w:txbxContent><w:p><w:r><w:t>Codice IBAN e IBAN</w:t></w:r></w:p></w:txbxContent>"
        box = ('<w:p><w:r><mc:AlternateContent><mc:Choice Requires="w"><w:pict><v:shape id="a"><v:textbox>'
               f'{inner}</v:textbox></v:shape></w:pict></mc:Choice><mc:Fallback><w:pict><v:shape id="b"><v:textbox>'
               f"{inner}</v:textbox></v:shape></w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>")
        for extra, count in (((), 2), (("--first",), 1)):
            r, out = self.track(self.xml(box), "replace", "IBAN", "BIC", *extra)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(f"{count} tracked change(s)", r.stdout)
            self.assertEqual(r.stdout.count("changed:"), count)
            self.assertEqual(self.part_text(out).count(">BIC<"), 2 * count)

    def test_anchor_across_the_end_of_a_comment_and_no_file_without_changes(self):
        body = ('<w:p><w:commentRangeStart w:id="0"/><w:r><w:t xml:space="preserve">entro 30 </w:t></w:r>'
                '<w:commentRangeEnd w:id="0"/><w:r><w:commentReference w:id="0"/></w:r>'
                '<w:r><w:t>giorni dalla firma</w:t></w:r></w:p>')
        r, out = self.track(self.xml(body), "replace", "30 giorni", "60 giorni")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("commentReference", self.part_text(out))
        r, out = self.track(self.xml(body), "replace", "90 giorni", "60 giorni")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no file written", r.stdout)
        self.assertFalse(out.exists())


class DocxSixthReview(DocxFourthReview.__bases__[0]):
    setUp, new, saved = DocxReview.setUp, DocxReview.new, DocxReview.saved
    body, xml, part_text = DocxSecondReview.body, DocxFourthReview.xml, DocxFourthReview.part_text

    def test_form_fields_keep_their_code_and_data_must_survive(self):
        render = load("render")
        data = '<w:ffData><w:name w:val="Scelta"/><w:checkBox><w:checked/></w:checkBox></w:ffData>'
        src = self.xml(f'<w:p><w:r><w:fldChar w:fldCharType="begin">{data}</w:fldChar></w:r>'
                       f'{code_run(" FORMCHECKBOX ")}{marker("end")}</w:p>')
        out, fields = self.new(), render.Fields()
        self.assertEqual(render.safe_copy(src, out, {}, fields), set())
        self.assertIn("> FORMCHECKBOX </w:instrText>", self.part_text(out))
        self.assertEqual(render.form_fields(out), render.form_fields(src))
        lost = rewrite_zip(src, self.new(), lambda n, d: (n, re.sub(rb"<w:checked/>", b"", d)))
        self.assertNotEqual(render.form_fields(lost), render.form_fields(src))
        filled = self.tmp / "filled.docx"
        shutil.copy(lost, filled)
        with self.assertRaisesRegex(ValueError, "form fields"):
            render.restore_links(filled, src, {}, "nothing-private", render.Fields())

    def test_unclosed_outer_field_takes_the_nested_one_with_it(self):
        render = load("render")
        hidden = '<w:r><w:rPr><w:vanish/></w:rPr><w:instrText> PAGE </w:instrText></w:r>'
        body = (f'<w:p>{marker("begin")}{code_run(" IF ")}{marker("begin")}{hidden}'
                f'{code_run(" LINK htmlfile x ")}{marker("separate")}<w:r><w:t>res</w:t></w:r>{marker("end")}</w:p>')
        for links in (None, {}):
            out = self.new()
            self.assertIn("field (unclosed)", render.safe_copy(self.xml(body), out, links))
            self.assertNotIn("instrText", self.part_text(out))

    def test_svg_entities_xml_instructions_and_styleref(self):
        render = load("render")
        svg = ('<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY ns "http://www.w3.org/2000/svg">]>'
               '<svg xmlns="&ns;"><text>&ns;</text></svg>')
        src = rewrite_zip(self.xml("<w:p/>"), self.new(), lambda n, d: (n, d))
        with zipfile.ZipFile(src, "a") as z:
            z.writestr("word/media/a.svg", svg)
            z.writestr("customXml/item9.xml", "<a><?x y?><b/></a>")
        for links in (None, {}):
            out = self.new()
            self.assertEqual(render.safe_copy(src, out, links), {"unreadable SVG picture"})
            with zipfile.ZipFile(out) as z:
                self.assertNotIn(b"&ns;", z.read("word/media/a.svg"))
                self.assertIn(b"<?x y?>", z.read("customXml/item9.xml"))
        self.assertIsNotNone(render._rebuild(" STYLEREF 1 \\s "))

    def test_replace_text_counts_a_text_box_once(self):
        inner = "<w:txbxContent><w:p><w:r><w:t>IBAN e IBAN</w:t></w:r></w:p></w:txbxContent>"
        box = ('<w:p><w:r><mc:AlternateContent><mc:Choice Requires="w"><w:pict><v:shape id="a"><v:textbox>'
               f'{inner}</v:textbox></v:shape></w:pict></mc:Choice><mc:Fallback><w:pict><v:shape id="b"><v:textbox>'
               f"{inner}</v:textbox></v:shape></w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>")
        for count, done in ((0, 2), (1, 1)):
            doc = Document(str(self.xml(box)))
            self.assertEqual(h.replace_text(doc, "IBAN", "BIC", count=count), done)
            self.assertEqual(self.part_text(self.saved(doc)).count("BIC"), 2 * done)

    def test_hidden_word_left_by_a_killed_render_is_closed_only_without_doubt(self):
        render = load("render")
        ours = "winword.exe /Automation -Embedding"
        killed, temp = [], tempfile.tempdir
        tempfile.tempdir = str(self.tmp)
        self.addCleanup(setattr, tempfile, "tempdir", temp)
        render.os.kill, kill = lambda pid, sig: killed.append(pid), render.os.kill
        self.addCleanup(setattr, render.os, "kill", kill)
        render.has_visible_window = lambda pid: False
        for name, words, starts, owner_alive, expected in (
                ("ours", {1: ours, 2: ours}, {2: 105}, False, [2]),
                ("still working", {1: ours, 2: ours}, {2: 105}, True, []),
                ("two candidates", {2: ours, 3: ours}, {2: 105, 3: 106}, False, []),
                ("too late", {2: ours}, {2: 900}, False, []),
                ("opened by the user", {2: "winword.exe a.docx"}, {2: 105}, False, [])):
            folder = self.tmp / "z1-word-x"
            folder.mkdir()
            (folder / "before").write_text('{"owner": 9, "started": 50, "at": 100, "words": [1]}')
            render.word_processes = lambda: words
            render._started = lambda pid: (50 if owner_alive else None) if pid == 9 else starts.get(pid)
            killed.clear()
            render.sweep_words()
            self.assertEqual(killed, expected, name)
            shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

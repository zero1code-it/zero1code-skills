"""Needs: pip install python-pptx pillow. Run: python -m unittest discover -s tests"""
import gzip
import importlib.util
import io
import os
import random
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_TICK_LABEL_POSITION
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "pptx" / "scripts"
# each skill has its own helpers.py: load by path under a unique name so the three test modules do not clash
_spec = importlib.util.spec_from_file_location("zero1_pptx_helpers", SCRIPTS / "helpers.py")
h = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h)
sys.path.append(str(SCRIPTS))                      # pptx_slides has a name of its own: no clash with other skills
_slides = importlib.util.spec_from_file_location("zero1_pptx_slides", SCRIPTS / "pptx_slides.py")
sl = importlib.util.module_from_spec(_slides)
_slides.loader.exec_module(sl)


def run(script, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True, encoding="utf-8")


class PptxScripts(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.png = self.tmp / "p.png"
        Image.new("RGB", (400, 200), "orange").save(self.png)

    def build(self, filled=False):
        prs = h.new_deck()
        title = prs.slides.add_slide(prs.slide_layouts[0])
        title.shapes.title.text = "Report Q3" if filled else "Report {{periodo}}"
        title.placeholders[1].text = "Per ACME" if filled else "Per {{cliente}}"
        s = prs.slides.add_slide(prs.slide_layouts[1])
        h.set_title(s, "Punti chiave")
        h.add_bullets(s, ["Primo", ("Dettaglio", 1), "Secondo"], size_pt=20)
        h.set_notes(s, "Parlare dei ricavi.")
        c = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(c, "Ricavi")
        h.add_bar_chart(c, ["Q1", "Q2"], {"2026": [10, 12]}, 0.8, 1.6, 6, 4.5, title="Ricavi (M€)")
        h.add_picture_fit(c, self.png, 7.2, 1.6, 5, 4.5, "Logo arancione")
        t = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(t, "Tabella")
        h.add_table(t, ["Voce", "Importo"], [["A", "10"], ["B", "20"]], 0.8, 1.8, 8, align_right=[1])
        return prs

    def test_helpers_make_a_deck_that_passes_the_check(self):
        prs = self.build(filled=True)
        path = self.tmp / "deck.pptx"
        prs.save(path)
        again = Presentation(path)
        self.assertEqual(round(again.slide_width.inches, 2), 13.33)
        # the layouts followed the widescreen resize: no placeholder beyond the page
        for layout in again.slide_layouts:
            for shape in layout.shapes:
                if shape.left is not None:
                    self.assertLessEqual(shape.left + shape.width, again.slide_width)
        r = run("describe.py", path, "--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("notes=yes", r.stdout)

    def test_check_flags_unfinished_slides(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[1])      # title and body left empty
        box = s.shapes.add_textbox(Inches(11), Inches(1), Inches(4), Inches(0.5))   # beyond the right edge
        box.text_frame.text = "x"
        small = s.shapes.add_textbox(Inches(1), Inches(5), Inches(3), Inches(0.5))
        small.text_frame.text = "piccolo"
        small.text_frame.paragraphs[0].runs[0].font.size = Pt(8)
        s.shapes.add_picture(str(self.png), Inches(1), Inches(1), Inches(2))
        long = s.shapes.add_textbox(Inches(1), Inches(6), Inches(2), Inches(0.4))
        long.text_frame.word_wrap = True
        long.text_frame.text = "parola " * 130
        path = self.tmp / "bad.pptx"
        prs.save(path)
        r = run("describe.py", path, "--check")
        self.assertEqual(r.returncode, 1)
        for needle in ("no title", "empty placeholder", "beyond the slide", "smaller than 12", "no alt text", "words", "overflows"):
            self.assertIn(needle, r.stdout)

    def test_replace_text_across_runs_in_tables_and_notes(self):
        prs = self.build()
        p = prs.slides[0].placeholders[1].text_frame.paragraphs[0]
        p.runs[0].text = "Per {{cli"            # split the marker over two runs with different formatting
        extra = p.add_run()
        extra.text = "ente}}"
        extra.font.bold = True
        h.set_notes(prs.slides[1], "Cliente: {{cliente}} A")
        src, dst = self.tmp / "t.pptx", self.tmp / "o.pptx"
        prs.save(src)
        r = run("replace_text.py", src, dst, "--set", "{{cliente}}=ACME", "--set", "{{periodo}}=Q3", "--set", "A=AA")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = Presentation(dst)
        self.assertEqual(out.slides[0].shapes.title.text, "Report Q3")
        # one pass: "A" -> "AA" never rescans the ACME just written by another marker
        self.assertEqual(out.slides[0].placeholders[1].text_frame.text, "Per ACME")
        self.assertEqual(out.slides[1].notes_slide.notes_text_frame.text, "Cliente: ACME AA")
        self.assertEqual(run("replace_text.py", src, self.tmp / "o2.pptx", "--set", "{{assente}}=x").returncode, 1)

    def test_duplicate_move_delete_keep_pictures_working(self):
        prs = self.build()
        before = len(prs.slides)
        with self.assertRaisesRegex(ValueError, "chart"):
            h.duplicate_slide(prs, 2)
        self.assertEqual(len(prs.slides), before)          # refused before anything changed
        chart = next(s for s in prs.slides[2].shapes if s.has_chart)._element
        rid = chart.xpath(".//c:chart")[0].get(qn("r:id"))
        chart.getparent().remove(chart)
        prs.slides[2].part.rels.pop(rid)
        h.duplicate_slide(prs, 2)             # slide with a picture
        self.assertEqual(len(prs.slides), before + 1)
        h.move_slide(prs, before, 1)
        h.delete_slide(prs, 0)
        path = self.tmp / "dup.pptx"
        prs.save(path)
        again = Presentation(path)
        self.assertEqual(len(again.slides), before)
        pics = [sh for sl in again.slides for sh in sl.shapes if sh.shape_type == 13]
        self.assertEqual(len(pics), 2)
        for pic in pics:
            self.assertGreater(len(pic.image.blob), 100)   # the copy points at a real image part
        r = run("describe.py", path)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_estimate_font_size_shrinks_with_text(self):
        self.assertGreater(h.estimate_font_size("Breve", 6, 1), h.estimate_font_size("lungo " * 80, 6, 1))
        self.assertEqual(h.estimate_font_size("x " * 2000, 2, 0.5, min_pt=12), 12)

    def test_render_without_libreoffice_fails_with_a_clear_message(self):
        r = run("render.py", self.tmp / "missing.pptx")
        if r.returncode == 0:
            self.skipTest("LibreOffice present")
        self.assertIn("LibreOffice", r.stdout + r.stderr)

    def test_potx_template_is_accepted(self):
        src, potx = self.tmp / "t.pptx", self.tmp / "t.potx"
        Presentation().save(src)
        with zipfile.ZipFile(src) as zin, zipfile.ZipFile(potx, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "[Content_Types].xml":
                    data = data.replace(b"presentationml.presentation.main", b"presentationml.template.main")
                zout.writestr(item, data)
        prs = h.new_deck(potx)
        prs.save(self.tmp / "o.pptx")
        # the template keeps its own size: resizing would not move what is already on its slides
        self.assertEqual(round(Presentation(self.tmp / "o.pptx").slide_width.inches, 2), 10.0)

    def test_duplicate_keeps_the_background_and_refuses_smartart(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[6])
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = RGBColor(0x12, 0x34, 0x56)
        copy = h.duplicate_slide(prs, 0)
        self.assertFalse(copy.follow_master_background)
        self.assertEqual(str(copy.background.fill.fore_color.rgb), "123456")
        frame = parse_xml(
            f'<p:graphicFrame {nsdecls("p", "a", "r")}><p:nvGraphicFramePr><p:cNvPr id="9" name="Diagramma"/>'
            '<p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="0" y="0"/><a:ext cx="1" cy="1"/></p:xfrm>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/diagram"/></a:graphic>'
            '</p:graphicFrame>')
        s.shapes._spTree.append(frame)
        before = len(prs.slides)
        with self.assertRaisesRegex(ValueError, "SmartArt"):
            h.duplicate_slide(prs, 0)
        self.assertEqual(len(prs.slides), before)

    def test_describe_places_grouped_shapes_and_reads_tables(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(s, "Gruppo")
        group = s.shapes.add_group_shape()
        box = group.shapes.add_textbox(Inches(1), Inches(2), Inches(2), Inches(1))
        box.text_frame.text = "dentro"
        group.left, group.top = Inches(20), Inches(2)        # the whole group moved off the slide
        table = h.add_table(s, ["Voce"], [["cella " * 130]], 1, 3, 8, size_pt=8)
        pic = s.shapes.add_picture(str(self.png), Inches(1), Inches(5), Inches(1))
        pic._element.nvPicPr.cNvPr.set("descr", "Grafico salvato in png")
        path = self.tmp / "g.pptx"
        prs.save(path)
        r = run("describe.py", path, "--check")
        self.assertIn("(20.0,2.0) 2.0x1.0 dentro", r.stdout)
        self.assertIn("cella", r.stdout.split("== check")[0])
        problems = r.stdout.split("== check")[1]
        self.assertIn(f"'{box.name}' extends beyond", problems)
        self.assertIn(f"'{table.name}' uses text smaller", problems)
        self.assertIn("words", problems)
        self.assertNotIn("alt text", problems)

    def composed(self, **kwargs):
        prs = sl.new_deck(footer="Riservato", **kwargs)
        sl.cover(prs, "Il magazzino digitale ripaga in 20 mesi", "Officine Belvedere", "27 dicembre 2026")
        sl.agenda(prs, ["Oggi", "Confronto", "Numeri", "Piano", "Decisione", "Domande"])
        sl.section(prs, "La situazione di oggi", "Che cosa succede in magazzino", number=1)
        sl.points(prs, "Oggi perdiamo tempo a cercare i lotti", ["Riconciliazione settimanale", "Doppia digitazione"],
                  highlight=("40 min", "per rintracciare un lotto"))
        sl.points(prs, "Tre cause spiegano gli errori", [("Fogli", "Aggiornati a mano."), ("Ritardi", "Una volta a settimana.")])
        sl.comparison(prs, "Sostituire conviene più che correggere", ("Fogli attuali", ["Costo iniziale basso", "Errori ridotti solo in parte"]), ("Magazzino digitale", ["Ogni lotto resta tracciato", "Integrato con il gestionale"]))
        sl.kpis(prs, "Tre numeri sostengono la decisione", [("48.600 €", "investimento"), ("20 mesi", "rientro"), ("-80%", "errori")])
        sl.chart_slide(prs, "La cassa torna positiva", ["Anno 0", "Anno 1"], {"Flusso": [-48.6, 21.4]}, message="Dal primo anno.")
        sl.table_slide(prs, "Il piano dura 20 settimane", ["Fase", "Costo"], [["Analisi", "7.800 €"], ["Totale", "7.800 €"]], emphasize_last=True)
        sl.process(prs, "Quattro passi portano in produzione", ["Analisi", "Pilota", "Estensione", "Assistenza"])
        sl.timeline(prs, "Si parte a febbraio", [("Feb", "Analisi"), ("Mar", "Pilota", "Un reparto"), ("Giu", "Estensione")])
        sl.quote(prs, "Il lotto si trova in due minuti", "Responsabile di magazzino")
        sl.picture_text(prs, "Il palmare accompagna l'operatore", self.png, "Foto del magazzino", ["Lettura sul posto"])
        sl.closing(prs, "Chiediamo il via entro gennaio", ["Approvare il budget", "Nominare un referente"], "G. Ferri", notes="Chiudere.")
        return prs

    def checked(self, prs, name="c.pptx"):
        path = self.tmp / name
        prs.save(path)
        r = run("describe.py", path, "--check")
        return r, Presentation(path)

    def test_composed_slides_are_themed_and_pass_the_check(self):
        for theme, brand in (("istituzionale", None), ("bordeaux", "#0FA3B1")):
            r, again = self.checked(self.composed(theme=theme, brand=brand), theme + ".pptx")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("zero1", again.slide_master.part.part_related_by(RT.THEME).blob.decode())
            self.assertIn("Numero in evidenza", [p.name for p in again.slide_layouts[7].placeholders])
            picture = again.slides[12].placeholders[1]      # without a geometry PowerPoint draws nothing
            layout_pic = again.slides[12].slide_layout.placeholders.get(1)
            self.assertTrue(layout_pic._element.xpath("./p:spPr/a:prstGeom"), picture.name)

    def test_blocks_follow_their_content_and_footer_stays_on_one_line(self):
        prs = sl.new_deck(footer="Formazione interna · " + "Sicurezza delle informazioni e dei dati personali " * 2)
        compare = sl.comparison(prs, "Due strade", ("Prima", ["Uno", "Due"]), ("Dopo", ["Tre", "Quattro"]))
        body = compare.placeholders[2]
        self.assertLess(body.height.inches, 2.5)
        above = compare.placeholders[1].top.inches - 1.9
        self.assertAlmostEqual(above, 6.7 - body.top.inches - body.height.inches, places=2)
        table = sl.table_slide(prs, "Tabella corta", ["Voce", "Costo"], [["A", "1"]])
        frame = next(s for s in table.shapes if s.has_table)
        self.assertGreater(frame.top.inches, 2.5)
        picture = sl.picture_text(prs, "Foto", self.png, "Foto", ["Uno"])
        footer = next(p for p in picture.placeholders if p.element.ph.get("type") == "ftr")
        self.assertTrue(footer.text_frame.text.endswith("…"))
        self.assertLessEqual(len(footer.text_frame.text), 75)
        fonts = prs.slide_master.part.part_related_by(RT.THEME).blob.decode()
        self.assertIn('typeface="Cambria"', fonts)

    def test_light_brand_colour_is_darkened_until_readable(self):
        colour = sl.h.apply_theme.__globals__["theme_colors"]("verde", "#FFD400")["primary"]
        self.assertGreaterEqual(sl.h.apply_theme.__globals__["contrast"](colour, "FFFFFF"), 4.5)

    def test_text_that_cannot_fit_is_refused(self):
        prs = sl.new_deck()
        with self.assertRaisesRegex(ValueError, "too long"):
            sl.points(prs, "Titolo", ["parola " * 120] * 5)
        with self.assertRaisesRegex(ValueError, "2 to 5"):
            sl.kpis(prs, "Titolo", [("1", "a")] * 6)

    def test_negative_bars_are_visible_single_coloured_and_labelled(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        chart = h.add_bar_chart(s, ["A", "B"], {"x": [-5, 8]}, 1, 2, 8, 4)
        ser = chart.plots[0].series[0]._element
        self.assertEqual({e.get("val") for e in ser.iter(qn("c:invertIfNegative"))}, {"0"})
        self.assertEqual(len(ser.findall(qn("c:dPt") + "/" + qn("c:invertIfNegative"))), 1)
        self.assertFalse(chart.plots[0].vary_by_categories)
        self.assertEqual(chart.category_axis.tick_label_position, XL_TICK_LABEL_POSITION.LOW)
        self.assertTrue(chart.plots[0].has_data_labels)
        h.update_chart(chart, ["A", "B", "C"], {"x": [3, -4, 9]})
        painted = chart.plots[0].series[0]._element.findall(qn("c:dPt"))
        self.assertEqual([p.find(qn("c:idx")).get("val") for p in painted], ["1"])
        self.assertEqual(list(chart.plots[0].series[0].values), [3.0, -4.0, 9.0])

    def test_check_flags_visual_defects(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(s, "Difetti")
        h.add_textbox(s, "grigio chiaro su bianco", 1, 2, 5, 1, size_pt=16, color="CCCCCC")
        h.add_textbox(s, "sopra la prima casella", 1.2, 2.05, 5, 1, size_pt=16)
        data = CategoryChartData()
        data.categories = ["A", "B"]
        data.add_series("x", [-5, 8])
        s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(3.5), Inches(8), Inches(3), data)
        e = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(e, "Vuota")
        r, _ = self.checked(prs)
        for needle in ("low contrast", "overlap", "one colour per bar", "inverted", "cross the negative", "nearly empty"):
            self.assertIn(needle, r.stdout)

    def test_duplicate_keeps_transition_and_animation(self):
        prs = self.build()
        source = prs.slides[1]
        source._element.append(parse_xml(f'<p:transition {nsdecls("p")}><p:fade/></p:transition>'))
        source._element.append(parse_xml(f'<p:timing {nsdecls("p")}><p:tnLst><p:par><p:cTn id="1"/></p:par></p:tnLst></p:timing>'))
        copy = h.duplicate_slide(prs, 1)
        self.assertEqual([c.tag.split("}")[1] for c in copy._element],
                         [c.tag.split("}")[1] for c in source._element])

    def test_maintenance_keeps_formatting_and_uses_the_decks_layouts(self):
        prs = self.build()
        title = prs.slides[2].shapes.title
        title.text_frame.paragraphs[0].runs[0].font.italic = True
        h.set_text(title, "Ricavi in crescita")
        self.assertTrue(title.text_frame.paragraphs[0].runs[0].font.italic)
        table = [s for s in prs.slides[3].shapes if s.has_table][0]
        h.add_table_row(table, ["C", "30"], before=-1)
        self.assertEqual([table.table.cell(r, 0).text for r in range(4)], ["Voce", "A", "C", "B"])
        self.assertEqual(table.table.cell(2, 1).text_frame.paragraphs[0].runs[0].font.size.pt, 14)
        new = h.add_slide(prs, "Due rischi restano", ["Radio", "Anagrafica"], layout="contenuto", after=0)
        self.assertEqual(list(prs.slides).index(new), 1)
        self.assertEqual(new.slide_layout.name, "Titolo e contenuto")
        self.assertEqual(new.placeholders[1].text_frame.text, "Radio\nAnagrafica")
        with self.assertRaisesRegex(ValueError, "Confronto"):
            h.add_slide(prs, "x", layout="inesistente")
        # a composed slide on a user's deck takes its theme and does not impose numbers or layouts
        src = self.tmp / "user.pptx"
        Presentation().save(src)
        user = sl.new_deck(src)
        slide = sl.points(user, "Tre punti", ["a", "b", "c"])
        self.assertEqual(slide.slide_layout.name, "Title Only")
        self.assertNotIn("sldNum", [p.element.ph.get("type") for p in slide.placeholders])

    def test_user_deck_keeps_its_size(self):
        src = self.tmp / "wide.pptx"
        prs = Presentation()
        prs.slide_width, prs.slide_height = 9144000, 5143500
        prs.save(src)
        opened = sl.new_deck(src)
        self.assertEqual((opened.slide_width, opened.slide_height), (9144000, 5143500))
        sl.points(opened, "Tre punti", ["a", "b", "c"])
        sl.comparison(opened, "Due", ("A", ["x"]), ("B", ["y"]))

    def test_update_chart_refuses_to_drop_a_series(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        chart = h.add_bar_chart(s, ["A"], {"Ricavi": [1], "Costi": [2]}, 1, 2, 8, 4)
        with self.assertRaisesRegex(ValueError, "Costi"):
            h.update_chart(chart, ["A"], {"Ricavi": [3]})
        h.update_chart(chart, ["A"], {"Costi": [4], "Ricavi": [3]})
        self.assertEqual([(x.name, list(x.values)) for x in chart.plots[0].series], [("Ricavi", [3.0]), ("Costi", [4.0])])

    def test_deleting_a_linked_slide_removes_its_text(self):
        prs = self.build(filled=True)
        prs.slides[0].shapes.title.click_action.target_slide = prs.slides[1]
        h.delete_slide(prs, 1)
        path = self.tmp / "del.pptx"
        prs.save(path)
        with zipfile.ZipFile(path) as z:
            self.assertNotIn(b"Dettaglio", b"".join(z.read(n) for n in z.namelist() if n.endswith(".xml")))
        self.assertEqual(run("describe.py", path, "--check").returncode, 0)

    def test_replace_is_one_pass_and_never_touches_existing_files(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(s, "Q3 e Q4")
        src, dst = self.tmp / "q.pptx", self.tmp / "q2.pptx"
        prs.save(src)
        r = run("replace_text.py", src, dst, "--set", "Q3=Q4", "--set", "Q4=Q1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(Presentation(dst).slides[0].shapes.title.text, "Q4 e Q1")
        before = src.read_bytes()
        for args in ((src, src, "--set", "Q3=x"), (src, dst, "--set", "Q3=x"), (src, self.tmp / "n.pptx", "--set", "Q3")):
            self.assertEqual(run("replace_text.py", *args).returncode, 2, args)
        self.assertEqual(src.read_bytes(), before)
        signed = self.tmp / "signed.pptx"
        signed.write_bytes(before)
        with zipfile.ZipFile(signed, "a") as z:
            z.writestr("_xmlsignatures/sig1.xml", "<x/>")
        r = run("replace_text.py", signed, self.tmp / "n.pptx", "--set", "Q3=x")
        self.assertIn("signed", r.stderr)
        self.assertFalse((self.tmp / "n.pptx").exists())
        self.assertIn("digitally signed", run("describe.py", signed).stdout)

    def test_duplicate_keeps_a_slide_hidden_and_new_slides_take_the_decks_transition(self):
        prs = self.build()
        for slide in prs.slides:
            slide._element.append(parse_xml(f'<p:transition {nsdecls("p")}><p:fade/></p:transition>'))
        prs.slides[1]._element.set("show", "0")
        self.assertEqual(h.duplicate_slide(prs, 1)._element.get("show"), "0")
        new = h.add_slide(prs, "Nuova", ["a"])
        self.assertIsNotNone(new._element.find(qn("p:transition")))
        self.assertIsNone(new._element.find(qn("p:timing")))

    def test_footer_run_carries_its_own_formatting(self):
        prs = sl.new_deck(footer="Riservato")
        slide = sl.points(prs, "Punti", ["a", "b"])
        footer = next(p for p in slide.placeholders if p.element.ph.get("type") == "ftr")
        run_ = footer.text_frame.paragraphs[0].runs[0]
        self.assertEqual(run_.font.size.pt, 11)
        self.assertEqual(run_.font.name, "+mn-lt")
        self.assertIsNotNone(run_._r.find(qn("a:rPr") + "/" + qn("a:solidFill")))

    def test_render_neutralises_external_links_and_overwrites_only_its_own_files(self):
        sys.path.append(str(SCRIPTS))
        spec = importlib.util.spec_from_file_location("zero1_pptx_render", SCRIPTS / "render.py")
        r = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(r)
        prs = self.build()
        part = prs.slides[0].part
        part.rels.get_or_add_ext_rel(RT.IMAGE, "http://127.0.0.1:9/x.png")
        part.rels.get_or_add_ext_rel(RT.HYPERLINK, "http://example.com/")
        src, safe = self.tmp / "ext.pptx", self.tmp / "safe.pptx"
        prs.save(src)
        self.assertEqual(r.safe_copy(src, safe), 1)
        with zipfile.ZipFile(safe) as z:
            rels = z.read("ppt/slides/_rels/slide1.xml.rels")
        self.assertNotIn(b"127.0.0.1", rels)
        self.assertIn(b"example.com", rels)

        out, work = self.tmp / "out [1]", self.tmp / "work"
        out.mkdir()
        work.mkdir()
        keep = out / "deck-2024 foto cliente.png"
        keep.write_bytes(b"mine")
        (work / "deck-01.png").write_bytes(b"new")
        r.publish([work / "deck-01.png"], out, "deck")
        (work / "deck-02.png").write_bytes(b"new")
        r.publish([work / "deck-02.png"], out, "deck")              # our old page goes, the user's picture stays
        self.assertEqual(keep.read_bytes(), b"mine")
        self.assertFalse((out / "deck-01.png").exists())
        (out / "deck-03.png").write_bytes(b"mine")
        (work / "deck-03.png").write_bytes(b"new")
        with self.assertRaises(SystemExit):
            r.publish([work / "deck-03.png"], out, "deck")
        self.assertEqual((out / "deck-03.png").read_bytes(), b"mine")
        pages = []
        for i in range(14):
            pages.append(work / f"m-{i:02d}.png")
            Image.new("RGB", (40, 20), "white").save(pages[-1])
        self.assertEqual(len(r.montage(pages, work, "m")), 3)

    def test_check_finds_package_damage_and_losses(self):
        prs = self.build()
        prs.slides[0].shapes.title.click_action.target_slide = prs.slides[3]
        original = self.tmp / "orig.pptx"
        prs.save(original)
        prs.part.rels.pop(list(prs.slides._sldIdLst)[3].rId)          # the careless way to delete
        prs.slides._sldIdLst.remove(list(prs.slides._sldIdLst)[3])
        prs.slides[1].notes_slide.notes_text_frame.text = ""
        bad = self.tmp / "bad.pptx"
        prs.save(bad)
        with zipfile.ZipFile(bad, "a") as z:
            z.writestr("ppt/strange.zzz", "x")
        r = run("describe.py", bad, "--original", original)
        for needle in ("not in the slide list", "no content type", "of the original is gone", "speaker notes lost"):
            self.assertIn(needle, r.stdout)

    def test_timeline_and_process_without_details_have_no_empty_boxes(self):
        prs = sl.new_deck()
        line = sl.timeline(prs, "Date", [("Gen", "Avvio"), ("Feb", "Prova")])
        steps = sl.process(prs, "Passi", ["Uno", "Due"])
        for slide in (line, steps):
            self.assertFalse([s for s in slide.shapes if s.name.startswith("Rectangle")])
        chevrons = [s for s in steps.shapes if s.name.startswith(("Pentagon", "Chevron"))]
        self.assertAlmostEqual(chevrons[0].top.inches + chevrons[0].height.inches / 2, 1.9 + 4.8 / 2, places=1)


    # -- independent review, round 4 -----------------------------------------------------------

    def save(self, prs, name="d.pptx"):
        path = self.tmp / name
        prs.save(path)
        return path

    def with_parts(self, src, name, parts):
        """Copy of src with parts renamed/added."""
        out = self.tmp / name
        with zipfile.ZipFile(src) as a, zipfile.ZipFile(out, "w") as b:
            for item in a.infolist():
                b.writestr(item, a.read(item))
            for part, data in parts.items():
                b.writestr(part, data)
        return out

    def test_uppercase_rels_and_signature_folder_are_seen(self):
        src = self.save(self.build(filled=True))
        rels = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="x" Target="gone.xml"/></Relationships>')
        bad = self.with_parts(src, "bad.pptx", {"ppt/_rels/extra.xml.RELS": rels})
        r = run("describe.py", bad, "--check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("broken relationship", r.stdout)
        signed = self.with_parts(src, "s.pptx", {"_XMLSignatures/sig1.xml": "<a/>"})
        self.assertNotEqual(run("replace_text.py", signed, self.tmp / "o.pptx", "--set", "Q3=Q4").returncode, 0)

    def test_programs_are_never_taken_from_the_current_or_document_folder(self):
        spec = importlib.util.spec_from_file_location("zero1_pptx_render", SCRIPTS / "render.py")
        r = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(r)
        docs, good = self.tmp / "docs", self.tmp / "bin"
        for folder in (docs, docs / "sub", good):
            folder.mkdir()
            for name in ("soffice", "soffice.exe", "powershell.exe"):
                (folder / name).write_bytes(b"")
                (folder / name).chmod(0o755)
        path = os.pathsep.join(["", ".", "sub", str(docs), str(docs / "sub"), str(good)])
        env = {k: v for k, v in os.environ.items() if k != "NoDefaultCurrentDirectoryInExePath"}
        old = os.getcwd()
        os.chdir(docs)
        try:
            with mock.patch.dict(os.environ, {**env, "PATH": path}, clear=True):
                self.assertEqual(Path(r.find_program("soffice", avoid=[docs])).parent, good)
                self.assertIsNone(r.find_program("soffice", avoid=[docs, good]))
                if sys.platform == "win32":
                    self.assertTrue(r.powershell().lower().endswith(r"system32\windowspowershell\v1.0\powershell.exe"))
        finally:
            os.chdir(old)

    def test_replace_leaves_longer_numbers_and_words_alone(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(s, "Q3 e Q30: 30 giorni, non 130 giorni ne 1.30 giorni")
        src, out = self.save(prs), self.tmp / "o.pptx"
        r = run("replace_text.py", src, out, "--set", "30 giorni=60 giorni", "--set", "Q3=Q4")
        self.assertEqual(Presentation(out).slides[0].shapes.title.text,
                         "Q4 e Q30: 60 giorni, non 130 giorni ne 1.30 giorni")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("NOT replaced", r.stdout)
        self.assertIn("[Q4] e Q30", r.stdout)                        # context of each change
        forced = self.tmp / "f.pptx"
        self.assertEqual(run("replace_text.py", src, forced, "--set", "Q3=Q4", "--partial").returncode, 0)
        self.assertIn("Q40", Presentation(forced).slides[0].shapes.title.text)

    def test_replace_reads_a_bom_file_and_counts_markers_elsewhere(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(s, "Cliente {{cliente}}")
        h.add_bar_chart(s, ["Q1"], {"{{cliente}}": [1]}, 1, 2, 5, 4, title="Ricavi")
        s.shapes.add_picture(str(self.png), Inches(8), Inches(2), Inches(2))._element.nvPicPr.cNvPr.set(
            "descr", "Logo {{cliente}}")
        src, out = self.save(prs), self.tmp / "o.pptx"
        values = self.tmp / "v.json"
        values.write_text('{"{{cliente}}": "La \\"Alfa\\" srl"}', encoding="utf-8-sig")
        r = run("replace_text.py", src, out, "--map", values)
        self.assertEqual(Presentation(out).slides[0].shapes.title.text, 'Cliente La "Alfa" srl', r.stderr)
        self.assertEqual(r.returncode, 1, r.stdout)
        for part in ("charts/chart", "slides/slide1.xml"):
            self.assertIn("still there: '{{cliente}}' ", r.stdout)
            self.assertIn(part, r.stdout)

    def test_check_finds_unfilled_placeholders_everywhere(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(s, "Firmato il XX/XX/2026 da [INSERIRE NOME]")
        h.set_notes(s, "Importo [●] entro <<DATA>>, firma ____")
        h.add_bar_chart(s, ["Q1"], {"{{serie}}": [1]}, 1, 2, 5, 4, title="Ricavi")
        r = run("describe.py", self.save(prs), "--check")
        self.assertEqual(r.returncode, 1)
        for marker in ("XX/XX/2026", "[INSERIRE NOME]", "[●]", "<<DATA>>", "____", "{{serie}}"):
            self.assertIn(repr(marker), r.stdout)

    def test_original_lists_removed_and_changed_texts(self):
        prs = self.build(filled=True)
        box = prs.slides[2].shapes.add_textbox(Inches(1), Inches(6.5), Inches(5), Inches(0.5))
        box.text_frame.text = "penale 10%"
        src = self.save(prs, "orig.pptx")
        h.set_title(prs.slides[1], "Punti principali")
        r = run("describe.py", self.save(prs, "a.pptx"), "--original", src)
        self.assertEqual(r.returncode, 0, r.stdout)                  # a rewritten text is not damage
        self.assertIn("'Punti chiave'", r.stdout)
        shape = prs.slides[2].shapes[-1]._element
        shape.getparent().remove(shape)
        r = run("describe.py", self.save(prs, "b.pptx"), "--original", src)
        self.assertEqual(r.returncode, 1)
        self.assertIn("penale 10%", r.stdout)

    def test_add_table_row_and_merged_cells(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        shape = h.add_table(s, ["A", "B"], [["uno", "1"], ["due", "2"], ["tre", "3"]], 1, 2, 8)
        shape.table.cell(1, 0).merge(shape.table.cell(2, 0))
        for before in (1, 2):
            with self.assertRaises(ValueError):
                h.add_table_row(shape, ["x", "9"], before=before)
        self.assertEqual(len(shape.table.rows), 4)
        with self.assertRaises(ValueError):
            h.set_text(shape.table.cell(2, 0), "invisibile")
        h.add_table_row(shape, ["quattro", "4"])                     # below the merge is fine
        self.assertEqual(shape.table.cell(4, 0).text, "quattro")

    def test_line_breaks_survive_set_text_and_replace(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_text(s.shapes.title, "Prima\vSeconda")
        h.set_text(s.shapes.title, s.shapes.title.text.replace("Prima", "Uno"))
        src, out = self.save(prs), self.tmp / "o.pptx"
        self.assertEqual(Presentation(src).slides[0].shapes.title.text, "Uno\vSeconda")
        self.assertNotIn(b"_x000B_", zipfile.ZipFile(src).read("ppt/slides/slide1.xml"))
        run("replace_text.py", src, out, "--set", "Seconda=Riga A\nRiga B")
        self.assertEqual(Presentation(out).slides[0].shapes.title.text, "Uno\vRiga A\vRiga B")

    def test_update_chart_refuses_scatter(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        data = XyChartData()
        data.add_series("s").add_data_point(1, 2)
        chart = s.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER, 0, 0, Inches(5), Inches(4), data)
        with self.assertRaisesRegex(ValueError, "scatter"):
            h.update_chart(chart.chart, ["a"], {"s": [1]})

    def test_delete_move_add_keep_transitions_animations_and_package(self):
        prs = self.build(filled=True)
        transition = f'<p:transition {nsdecls("p")} spd="slow"><p:fade/></p:transition>'
        timing = f'<p:timing {nsdecls("p")}><p:tnLst><p:par><p:cTn id="1" dur="indefinite" nodeType="tmRoot"/></p:par></p:tnLst></p:timing>'
        for slide in prs.slides:
            slide._element.append(parse_xml(transition))
        prs.slides[1]._element.append(parse_xml(timing))
        original = self.save(prs, "orig.pptx")
        added = h.add_slide(prs, "Nuova", ["punto"], after=1, notes="nota")
        h.move_slide(prs, 4, 0)
        h.delete_slide(prs, list(prs.slides).index(added) + 1)
        again = Presentation(self.save(prs, "out.pptx"))
        self.assertEqual([s.shapes.title.text for s in again.slides], ["Tabella", "Report Q3", "Punti chiave", "Nuova"])
        for slide in again.slides:
            self.assertEqual(len(slide._element.findall(qn("p:transition"))), 1)
        self.assertIsNotNone(again.slides[2]._element.find(qn("p:timing")))
        self.assertEqual(again.slides[3].notes_slide.notes_text_frame.text, "nota")
        r = run("describe.py", self.tmp / "out.pptx", "--original", original)
        self.assertIn("of the original is gone", r.stdout)           # the deleted one is reported
        self.assertNotIn("animation", r.stdout.split("== check")[1])


    # -- independent review, round 5 -----------------------------------------------------------

    def chart_deck(self, kind=XL_CHART_TYPE.COLUMN_CLUSTERED, **kwargs):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(s, "Ricavi")
        h.add_bar_chart(s, ["Lug", "Ago"], {"Quota": [0.1, 0.2]}, 1, 2, 8, 4, kind=kind, title="Quota", **kwargs)
        return prs, s.shapes[-1]

    def edit_book(self, chart, part, old, new, extra=None):
        book = chart.part.chart_workbook.xlsx_part
        out = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(book.blob)) as a, zipfile.ZipFile(out, "w") as b:
            for name in a.namelist():
                data = a.read(name)
                if name == part:
                    self.assertIn(old, data)
                    data = data.replace(old, new, 1)
                b.writestr(name, data)
            for name, data in (extra or {}).items():
                b.writestr(name, data)
        book._blob = out.getvalue()

    def test_duplicate_copies_only_what_it_knows(self):
        prs, _ = self.chart_deck()
        with self.assertRaisesRegex(ValueError, "chart"):
            h.duplicate_slide(prs, 0)
        mc = "http://schemas.openxmlformats.org/markup-compatibility/2006"
        s = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(s, "Equazione")
        s.shapes._spTree.insert_element_before(parse_xml(
            f'<mc:AlternateContent xmlns:mc="{mc}"><mc:Fallback/></mc:AlternateContent>'), "p:extLst")
        with self.assertRaisesRegex(ValueError, "AlternateContent"):
            h.duplicate_slide(prs, 1)
        t = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(t, "Normale")
        h.add_table(t, ["a"], [["1"]], 1, 2, 4)
        h.add_picture_fit(t, self.png, 6, 2, 3, 3, "logo")
        h.set_notes(t, "nota")
        t.notes_slide.notes_text_frame.paragraphs[0].runs[0].font.bold = True
        t._element.append(parse_xml(f'<mc:AlternateContent xmlns:mc="{mc}" {nsdecls("p")}><mc:Choice Requires="p">'
                                    "<p:transition/></mc:Choice><mc:Fallback><p:transition/></mc:Fallback>"
                                    "</mc:AlternateContent>"))
        copy_ = h.duplicate_slide(prs, 2)
        self.assertTrue(copy_.notes_slide.notes_text_frame.paragraphs[0].runs[0].font.bold)
        self.assertEqual(len(prs.slides), 4)

    def test_check_reports_a_chart_part_shared_by_two_slides(self):
        prs, frame = self.chart_deck()
        other = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(other, "Copia")
        other.part.relate_to(frame.chart.part, RT.CHART)
        r = run("describe.py", self.save(prs), "--check")
        self.assertIn("shared by 2 slides", r.stdout)

    def test_update_chart_keeps_formats_and_alt_text(self):
        for kind in (XL_CHART_TYPE.COLUMN_CLUSTERED, XL_CHART_TYPE.LINE_MARKERS, XL_CHART_TYPE.DOUGHNUT):
            data = CategoryChartData(number_format="0%")
            data.categories = ["Lug", "Ago"]
            data.add_series("Quota", [0.1, 0.2])
            prs, _ = self.chart_deck(kind)
            chart = prs.slides[0].shapes[-1].chart
            chart.replace_data(data)
            prs.slides[0].shapes[-1]._element.nvGraphicFramePr.cNvPr.set(
                "descr", "Grafico. Quota. Quota: Lug 0.1, Ago 0.2")
            h.update_chart(chart, ["Set", "Ott", "Nov"], {"Quota": [0.3, 0.4, 0.5]})
            self.assertEqual(chart._chartSpace.findtext(".//" + qn("c:val") + "//" + qn("c:formatCode")), "0%")
            descr = prs.slides[0].shapes[-1]._element.nvGraphicFramePr.cNvPr.get("descr")
            self.assertEqual(descr, "Grafico. Quota. Quota: Set 0.3, Ott 0.4, Nov 0.5")

    def test_update_chart_refuses_what_it_would_lose(self):
        def refuse(change, needle):
            prs, frame = self.chart_deck()
            change(frame.chart)
            before = frame.chart.part.blob, frame.chart.part.chart_workbook.xlsx_part.blob
            with self.assertRaisesRegex(ValueError, needle):
                h.update_chart(frame.chart, ["a", "b"], {"Quota": [1, 2]})
            self.assertEqual((frame.chart.part.blob, frame.chart.part.chart_workbook.xlsx_part.blob), before)

        sheet = "xl/worksheets/sheet1.xml"
        refuse(lambda c: self.edit_book(c, sheet, b"</sheetData>",
                                        b'<row r="12"><c r="H12"><v>1</v></c></row></sheetData>'), "outside")
        refuse(lambda c: self.edit_book(c, sheet, b"<v>0.1</v>", b"<f>1/10</f><v>0.1</v>"), "formulas")
        refuse(lambda c: self.edit_book(c, sheet, b"", b"", {"xl/worksheets/sheet2.xml": "<a/>"}), "other sheets")

        def three_d(chart):
            chart._chartSpace.find(".//" + qn("c:barChart")).tag = qn("c:bar3DChart")
        refuse(three_d, "bar3DChart")

    def test_check_does_not_stop_on_a_chart_it_cannot_read(self):
        prs, frame = self.chart_deck(XL_CHART_TYPE.PIE)
        frame.chart._chartSpace.find(".//" + qn("c:pieChart")).tag = qn("c:pie3DChart")
        src = self.save(prs)
        r = run("describe.py", src, "--check", "--original", src)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("NOT checked", r.stdout)

    def test_original_reports_lost_objects_and_chart_values(self):
        prs, frame = self.chart_deck()
        src = self.save(prs, "orig.pptx")
        h.update_chart(frame.chart, ["Lug", "Ago"], {"Quota": [9, 8]})
        r = run("describe.py", self.save(prs, "a.pptx"), "--original", src)
        self.assertIn("chart data changed", r.stdout)
        rich = self.with_parts(src, "rich.pptx", {"ppt/diagrams/data1.xml": "<a/>", "ppt/comments/c1.xml": "<a/>",
                                                  "ppt/embeddings/o1.bin": b"x", "ppt/media/m1.mp4": b"y"})
        r = run("describe.py", src, "--original", rich)
        self.assertEqual(r.returncode, 1)
        for needle in ("ppt/diagrams/data", "ppt/comments/c", "ppt/embeddings/o", "ppt/media/m"):
            self.assertIn(needle, r.stdout)

    def test_notes_without_a_body_and_graphics_are_not_problems(self):
        prs = h.new_deck()
        s = prs.slides.add_slide(prs.slide_layouts[5])
        h.set_title(s, "Diagramma")
        s.shapes._spTree.insert_element_before(parse_xml(
            f'<p:graphicFrame {nsdecls("p", "a")}><p:nvGraphicFramePr><p:cNvPr id="9" name="D"/><p:cNvGraphicFramePr/>'
            '<p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="0" y="0"/><a:ext cx="1" cy="1"/></p:xfrm><a:graphic>'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/diagram"/></a:graphic>'
            '</p:graphicFrame>'), "p:extLst")
        body = s.notes_slide.notes_placeholder._element
        body.getparent().remove(body)
        src = self.save(prs)
        r = run("describe.py", src, "--check", "--original", src)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertNotIn("nearly empty", r.stdout)

    def test_old_titles_leave_app_xml_and_templates_open(self):
        prs = self.build(filled=True)
        app = next(p for p in prs.part.package.iter_parts() if str(p.partname) == "/docProps/app.xml")
        app._blob = (b'<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
                     b'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"><TitlesOfParts>'
                     b'<vt:vector size="1" baseType="lpstr"><vt:lpstr>Report Q3</vt:lpstr></vt:vector></TitlesOfParts>'
                     b'</Properties>')
        src = self.save(prs, "orig.pptx")
        template = self.tmp / "t.potx"
        with zipfile.ZipFile(src) as a, zipfile.ZipFile(template, "w") as b:
            for name in a.namelist():
                b.writestr(name, a.read(name).replace(b"presentationml.presentation.main",
                                                      b"presentationml.template.main"))
        self.assertEqual(run("describe.py", template).returncode, 0)
        out = self.tmp / "o.pptx"
        r = run("replace_text.py", template, out, "--set", "Report Q3=Report Q4")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn(b"Report Q3", zipfile.ZipFile(out).read("docProps/app.xml"))
        gone = Presentation(src)
        h.delete_slide(gone, 0)
        self.assertNotIn(b"Report Q3", zipfile.ZipFile(self.save(gone, "del.pptx")).read("docProps/app.xml"))

    def test_old_thumbnail_is_removed_and_not_reported_lost(self):
        src = self.save(self.build(filled=True), "orig.pptx")

        def thumbnails(path):
            with zipfile.ZipFile(path) as z:
                rels = z.read("_rels/.rels")
                return [n for n in z.namelist() if "thumbnail" in n], b"thumbnail" in rels

        self.assertTrue(thumbnails(src)[0])                        # python-pptx's own template carries one
        replaced, deleted = self.tmp / "r.pptx", Presentation(src)
        self.assertEqual(run("replace_text.py", src, replaced, "--set", "Report Q3=Report Q4").returncode, 0)
        h.delete_slide(deleted, 0)
        for path in (replaced, self.save(deleted, "del.pptx")):
            self.assertEqual(thumbnails(path), ([], False))
            self.assertNotIn("package", run("describe.py", path, "--original", src).stdout.split("== check")[1])

    def test_render_copy_blanks_unreadable_svg_and_image_hyperlinks(self):
        spec = importlib.util.spec_from_file_location("zero1_pptx_render2", SCRIPTS / "render.py")
        r = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(r)
        ns = 'xmlns="http://www.w3.org/2000/svg" xmlns:x="http://www.w3.org/1999/xlink"'
        link = '<image x:href="http://127.0.0.1:1/a.png"/>'
        fine = f'<svg {ns}><path fill="url(#g)" d="M0 0"/></svg>'.encode()
        rel = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
               '<Relationship Id="rId1" Type="http://x/hyperlink" Target="http://127.0.0.1:1/i.png" TargetMode="External"/>'
               '<Relationship Id="rId2" Type="http://x/hyperlink" Target="http://127.0.0.1:1/page" TargetMode="External"/>'
               '</Relationships>')
        slide = (f'<p:sld {nsdecls("p", "a", "r")}><a:blip r:link="rId1"/><a:hlinkClick r:id="rId2"/></p:sld>')
        src, out = self.tmp / "s.pptx", self.tmp / "o" / "s.pptx"
        out.parent.mkdir()
        with zipfile.ZipFile(src, "w") as z:
            z.writestr("ppt/slides/slide1.xml", slide)
            z.writestr("ppt/slides/_rels/slide1.xml.rels", rel)
            z.writestr("ppt/media/ok.svg", fine)
            z.writestr("ppt/media/u16.svg", f"<svg {ns}>{link}</svg>".encode("utf-16"))
            z.writestr("ppt/media/ent.svg", f'<!DOCTYPE svg [<!ENTITY u "http://127.0.0.1:1/">]><svg {ns}/>')
            z.writestr("ppt/media/ref.svg", f"<svg {ns}>{link.replace('http:', '&#104;ttp:')}</svg>")
        r.safe_copy(src, out)
        with zipfile.ZipFile(out) as z:
            self.assertEqual(z.read("ppt/media/ok.svg"), fine)
            for name in ("u16", "ent", "ref"):
                self.assertNotIn("127", z.read(f"ppt/media/{name}.svg").decode())
            rels = z.read("ppt/slides/_rels/slide1.xml.rels").decode()
        self.assertNotIn("/i.png", rels)
        self.assertIn("/page", rels)

    def test_skill_files_run_no_inline_python(self):
        folder = SCRIPTS.parent
        for name in ("SKILL.md", "references/recipes.md", "references/design.md"):
            self.assertNotIn("python -c", (folder / name).read_text(encoding="utf-8"))
        r = run("describe.py", "--libs")
        self.assertIn("python-pptx", r.stdout, r.stderr)


    # -- independent review, round 6 -----------------------------------------------------------

    def titled(self, count):
        prs = h.new_deck()
        for n in range(count):
            h.add_slide(prs, f"S{n}", [f"testo {n}"])
        return prs

    def titles(self, path):
        names = zipfile.ZipFile(path).namelist()
        self.assertEqual(len(names), len(set(names)), "duplicate names in the zip")
        return [s.shapes.title.text for s in Presentation(path).slides]

    def test_delete_then_add_or_duplicate_never_reuses_a_part_name(self):
        src = self.save(self.titled(3), "src.pptx")
        for change, expected in ((lambda p: h.add_slide(p, "N", ["x"]), ["S1", "S2", "N"]),
                                 (lambda p: h.duplicate_slide(p, 0), ["S1", "S2", "S1"]),
                                 (lambda p: p.slides.add_slide(p.slide_layouts[5]), ["S1", "S2", ""])):
            prs = Presentation(src)
            prs.save(self.tmp / "early.pptx")                  # python-pptx caches target names at the first save
            h.delete_slide(prs, 0)
            change(prs)
            self.assertEqual(self.titles(self.save(prs, "out.pptx")), expected)
        rng = random.Random(7)
        prs, expected = Presentation(src), ["S0", "S1", "S2"]
        for step in range(60):
            op, i = rng.choice(("add", "delete", "duplicate", "move", "save")), rng.randrange(len(expected) or 1)
            if op == "add" or not expected:
                h.add_slide(prs, f"A{step}", ["x"])
                expected.append(f"A{step}")
            elif op == "delete":
                h.delete_slide(prs, i)
                expected.pop(i)
            elif op == "duplicate":
                h.duplicate_slide(prs, i)
                expected.append(expected[i])
            elif op == "move":
                h.move_slide(prs, i, 0)
                expected.insert(0, expected.pop(i))
            else:
                prs.save(self.tmp / "mid.pptx")
        self.assertEqual(self.titles(self.save(prs, "long.pptx")), expected)

    def test_check_reports_two_parts_with_the_same_name(self):
        src = self.save(self.titled(1))
        bad = self.tmp / "twice.pptx"
        bad.write_bytes(src.read_bytes())
        with self.assertWarns(UserWarning), zipfile.ZipFile(bad, "a") as z:
            z.writestr("ppt/slides/slide1.xml", z.read("ppt/slides/slide1.xml"))
        self.assertIn("stored 2 times", run("describe.py", bad, "--check").stdout)

    def test_a_slide_that_cannot_be_built_is_not_left_half_made(self):
        prs = self.titled(1)
        for failing in (lambda: sl.points(prs, "Titolo", ["x" * 4000, "y"]),
                        lambda: h.add_slide(prs, "T", {99: "x"}),
                        lambda: sl.chart_slide(prs, "T", ["a"], {"s": [1, 2]})):
            with self.assertRaises((ValueError, KeyError)):
                failing()
            self.assertEqual(len(prs.slides), 1)

    def test_render_copy_of_a_deck_with_a_web_link_stored_before_its_slide(self):
        spec = importlib.util.spec_from_file_location("zero1_pptx_render3", SCRIPTS / "render.py")
        r = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(r)
        src = self.tmp / "s.pptx"
        with zipfile.ZipFile(src, "w", zipfile.ZIP_DEFLATED) as z:      # the order PowerPoint uses
            z.writestr("[Content_Types].xml", "<a/>" * 50)
            z.writestr("ppt/slides/slide1.xml", f'<p:sld {nsdecls("p", "a", "r")}><a:hlinkClick r:id="rId2"/></p:sld>')
            z.writestr("ppt/slides/_rels/slide1.xml.rels",
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship '
                       'Id="rId2" Type="http://x/hyperlink" Target="http://127.0.0.1:1/p" TargetMode="External"/>'
                       '</Relationships>')
        out = self.tmp / "o" / "s.pptx"
        out.parent.mkdir()
        self.assertEqual(r.safe_copy(src, out), 0)
        upper = (b'<svg xmlns="http://www.w3.org/2000/svg"><style>@IMPORT "http://127.0.0.1:1/x.css";</style></svg>',
                 b'<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:IMAGE-SET(\'a\' 1x)"/></svg>',
                 b'<svg xmlns="http://www.w3.org/2000/svg" xml:base="http://127.0.0.1:1/"/>',
                 b'<svg xmlns="http://www.w3.org/2000/svg"><style>@imp<!---->ort "x.css";</style></svg>')
        with zipfile.ZipFile(src, "w") as z:
            for n, data in enumerate(upper):
                z.writestr(f"ppt/media/image{n}.png", data)              # the extension lies
        self.assertEqual(r.safe_copy(src, out), len(upper))

    def test_update_chart_keeps_hand_coloured_points(self):
        def colour(chart, index, value=1):
            point = chart.plots[0].series[0].points[index]
            point.format.fill.solid()
            point.format.fill.fore_color.theme_color = MSO_THEME_COLOR.ACCENT_4

        for kind, values in ((XL_CHART_TYPE.PIE, [4, 3, 2, 1]), (XL_CHART_TYPE.COLUMN_CLUSTERED, [4, 3, 2, 1])):
            data = CategoryChartData()
            data.categories = ["a", "b", "c", "d"]
            data.add_series("s", values)
            prs = h.new_deck()
            chart = prs.slides.add_slide(prs.slide_layouts[5]).shapes.add_chart(kind, 0, 0, Inches(8), Inches(4), data).chart
            colour(chart, 3 if kind == XL_CHART_TYPE.PIE else 2)          # as PowerPoint writes a coloured slice
            h.update_chart(chart, ["a", "b", "c", "d"], {"s": [5, 6, 7, 8]})
            self.assertEqual(len(chart._chartSpace.findall(".//" + qn("c:dPt"))), 1)
            self.assertEqual(list(chart.plots[0].series[0].values), [5, 6, 7, 8])
        # a failure while writing leaves the chart as it was
        before = chart.part.blob, chart.part.chart_workbook.xlsx_part.blob
        with mock.patch.object(h.CategoryChartData, "add_series", side_effect=RuntimeError("boom")), \
                self.assertRaises(Exception):
            h.update_chart(chart, ["a", "b", "c", "d"], {"s": [1, 1, 1, 1]})
        self.assertEqual((chart.part.blob, chart.part.chart_workbook.xlsx_part.blob), before)
        with self.assertRaisesRegex(ValueError, "numbers"):
            h.update_chart(chart, ["a"], {"s": ["12"]})

    def test_update_chart_rewrites_the_alt_text_of_chart_slide(self):
        prs = sl.new_deck()
        slide = sl.chart_slide(prs, "Ricavi", ["Gen", "Feb"], {"R": [10.0, 20]})
        frame = next(s for s in slide.shapes if s.has_chart)
        h.update_chart(frame.chart, ["Mar", "Apr"], {"R": [30, 40]})
        self.assertEqual(frame._element.nvGraphicFramePr.cNvPr.get("descr"), "Grafico. Ricavi. R: Mar 30, Apr 40")

    def test_duplicate_keeps_slide_attributes_colour_map_and_prefixes(self):
        prs = self.titled(1)
        slide = prs.slides[0]._element
        slide.set("showMasterSp", "0")
        old = slide.find(qn("p:clrMapOvr"))
        old.getparent().replace(old, parse_xml(
            f'<p:clrMapOvr {nsdecls("p", "a")}><a:overrideClrMapping bg1="dk1" tx1="lt1" bg2="dk2" tx2="lt2" '
            'accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" '
            'accent6="accent6" hlink="hlink" folHlink="folHlink"/></p:clrMapOvr>'))
        copied = h.duplicate_slide(prs, 0)._element
        self.assertEqual(copied.get("showMasterSp"), "0")
        self.assertIsNotNone(copied.find(qn("p:clrMapOvr") + "/" + qn("a:overrideClrMapping")))
        mc, p14 = "http://schemas.openxmlformats.org/markup-compatibility/2006", "urn:test:p14"
        for one in list(prs.slides):
            one._element.append(parse_xml(f'<mc:AlternateContent xmlns:mc="{mc}" xmlns:p14="{p14}" {nsdecls("p")}>'
                                          '<mc:Choice Requires="p14"><p:transition/></mc:Choice><mc:Fallback>'
                                          "<p:transition/></mc:Fallback></mc:AlternateContent>"))
        h.duplicate_slide(prs, 0)
        h.add_slide(prs, "Nuova", ["x"])
        with zipfile.ZipFile(self.save(prs)) as z:
            for n in (3, 4):
                self.assertIn(f'xmlns:p14="{p14}"', z.read(f"ppt/slides/slide{n}.xml").decode())

    def rich_deck(self):
        prs = h.new_deck()
        h.add_slide(prs, "S0")
        h.add_slide(prs, "S1", ["una frase con abbastanza parole perché la slide non risulti affatto quasi vuota"])
        s = prs.slides[0]
        s.shapes.add_connector(1, Inches(1), Inches(5), Inches(3), Inches(5)).name = "linea"
        for k, x in enumerate((1, 4)):
            box = s.shapes.add_textbox(Inches(x), Inches(6), Inches(2), Inches(0.5))
            box.name, box.text_frame.text = f"stato{k}", "In corso"
        box = s.shapes.add_textbox(Inches(8), Inches(6), Inches(3), Inches(0.5))
        box.name, box.text_frame.text = "doc", "Contratto"
        box.text_frame.paragraphs[0].runs[0].hyperlink.address = "https://example.invalid/c"
        table = h.add_table(s, ["Voce", "Costo"], [["A", "1.000 €"], ["B", "1.000 €"]], 1, 2, 8)
        table.name = "tab"
        return prs

    def test_original_sees_every_shape_and_cell(self):
        src = self.save(self.rich_deck(), "orig.pptx")

        def by(prs, name):
            return next(x for x in prs.slides[0].shapes if x.name == name)

        def remove(name):
            return lambda p: by(p, name)._element.getparent().remove(by(p, name)._element)

        for change, code, needle in (
                (remove("linea"), 1, "'linea' removed"),
                (remove("stato1"), 1, "'stato1' removed"),
                (lambda p: by(p, "tab").table.cell(2, 1).__setattr__("text", "9.000 €"), 0, "'1.000 €' -> '9.000 €'"),
                (lambda p: by(p, "doc").text_frame.paragraphs[0].runs[0].hyperlink.__setattr__("address", None), 1,
                 "link removed"),
                (lambda p: h.move_slide(p, 1, 0), 0, "slide order changed"),
                (lambda p: by(p, "stato0").__setattr__("left", Inches(2)), 0, "moved or resized")):
            prs = Presentation(src)
            change(prs)
            r = run("describe.py", self.save(prs, "m.pptx"), "--original", src)
            self.assertEqual(r.returncode, code, needle + "\n" + r.stdout)
            self.assertIn(needle, r.stdout)

    def test_last_review_minor_points(self):
        prs, frame = self.chart_deck()
        src = self.save(prs, "orig.pptx")
        # two identical diagram parts, only one changes: counted, not looked up in a set
        two = self.with_parts(src, "two.pptx", {"ppt/diagrams/data1.xml": "<a><t>x</t></a>",
                                                "ppt/diagrams/data2.xml": "<a><t>x</t></a>"})
        one = self.with_parts(src, "one.pptx", {"ppt/diagrams/data1.xml": "<a><t>y</t></a>",
                                                "ppt/diagrams/data2.xml": "<a><t>x</t></a>"})
        self.assertIn("part ppt/diagrams/data", run("describe.py", one, "--original", two).stdout)
        frame.chart.has_title = False
        self.assertIn("chart title changed", run("describe.py", self.save(prs, "t.pptx"), "--original", src).stdout)
        table = h.add_table(prs.slides[0], ["v"], [["a"], ["b"]], 1, 6, 4)
        before = self.save(prs, "r.pptx")
        rows = table.table._tbl.tr_lst
        rows[2].addnext(rows[1])
        self.assertIn("rows reordered", run("describe.py", self.save(prs, "s.pptx"), "--original", before).stdout)

        point = frame.chart.plots[0].series[0].points[0]
        point.format.fill.solid()
        h.update_chart(frame.chart, ["a", "b"], {"Quota": [-1, 2]})
        self.assertEqual([f.get("val") for f in frame.chart._chartSpace.findall(".//" + qn("c:dPt") + "/"
                                                                                + qn("c:invertIfNegative"))], ["0"])

        spec = importlib.util.spec_from_file_location("zero1_pptx_render4", SCRIPTS / "render.py")
        r = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(r)
        self.assertFalse(r.is_svg("ppt/media/image1.emz", gzip.compress(b"\x01\x00\x00\x00 EMF" * 9)))
        self.assertTrue(r.is_svg("ppt/media/image1.emz", gzip.compress(b"<svg xmlns='x'/>")))

        deck = self.titled(2)
        sid = list(deck.slides._sldIdLst)[1].id
        deck.slides[0]._element.cSld.append(parse_xml(f'<z:sldZm xmlns:z="urn:z"><z:sldZmObj sldId="{sid}"/></z:sldZm>'))
        with self.assertRaisesRegex(ValueError, "zoom"):
            h.delete_slide(deck, 1)
        self.assertEqual(len(deck.slides), 2)

    def test_original_reports_alternative_text(self):
        prs, frame = self.chart_deck()
        pic = prs.slides[0].shapes.add_picture(str(self.png), Inches(9), Inches(2), Inches(2))
        pic.name = "foto"
        pic._element.nvPicPr.cNvPr.set("descr", "Il magazzino")
        src = self.save(prs, "orig.pptx")
        h.update_chart(frame.chart, ["Lug", "Ago"], {"Quota": [3, 4]})
        r = run("describe.py", self.save(prs, "a.pptx"), "--original", src)
        self.assertIn("alternative text: 'Grafico. Quota.", r.stdout)
        self.assertNotIn("alternative text removed", r.stdout)
        pic._element.nvPicPr.cNvPr.set("descr", "")
        r = run("describe.py", self.save(prs, "b.pptx"), "--original", src)
        self.assertEqual(r.returncode, 1)
        self.assertIn("alternative text removed from 'foto': 'Il magazzino'", r.stdout)

    def test_original_ignores_what_powerpoint_rewrites_on_save(self):
        prs = self.build(filled=True)
        src = self.save(prs, "orig.pptx")
        prs.slide_width = prs.slide_width + 305                        # PowerPoint rounds the page size
        saved = self.save(prs, "resaved.pptx")
        renamed = self.tmp / "renamed.pptx"
        with zipfile.ZipFile(saved) as a, zipfile.ZipFile(renamed, "w") as b:
            for name in a.namelist():                                   # and renames the chart workbooks
                data = a.read(name)
                if name.endswith("chart1.xml.rels"):
                    data = data.replace(b"Microsoft_Excel_Sheet", b"Microsoft_Excel_Worksheet")
                b.writestr(name.replace("Microsoft_Excel_Sheet", "Microsoft_Excel_Worksheet"), data)
            b.writestr("ppt/printerSettings/printerSettings9.bin", b"x")
        for before, after in ((src, renamed), (renamed, src)):
            r = run("describe.py", after, "--original", before)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertNotIn("changed or gone", r.stdout)

    def test_check_reads_colour_maps_and_protected_workbooks(self):
        prs = self.titled(1)
        master = prs.slide_master.element
        for key, value in (("bg1", "dk1"), ("tx1", "lt1")):
            master.find(qn("p:clrMap")).set(key, value)
        slide = prs.slides[0]
        slide.background.fill.solid()
        slide.background.fill.fore_color.theme_color = MSO_THEME_COLOR.BACKGROUND_1
        box = slide.shapes.add_textbox(Inches(1), Inches(3), Inches(5), Inches(1))
        box.text_frame.text = "bianco su nero"
        box.text_frame.paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
        src = self.save(prs)
        r = run("describe.py", src, "--check")
        self.assertNotIn("low contrast in 'TextBox", r.stdout)
        locked = self.with_parts(src, "locked.pptx", {"ppt/embeddings/e1.xlsx": b"\xd0\xcf\x11\xe0" + bytes(600)})
        r = run("describe.py", locked, "--check")
        self.assertIn("unreadable", r.stdout, r.stderr)
        r = run("replace_text.py", locked, self.tmp / "o.pptx", "--set", "bianco=nero")
        self.assertEqual(r.returncode, 1)
        self.assertIn("unreadable", r.stdout, r.stderr)

    def test_a_protected_or_missing_deck_gets_a_message_not_a_traceback(self):
        locked = self.tmp / "locked.pptx"
        locked.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(600))
        for args in (("describe.py", locked, "--check"), ("describe.py", self.tmp / "no.pptx"),
                     ("replace_text.py", locked, self.tmp / "o.pptx", "--set", "a=b")):
            r = run(*args)
            self.assertEqual(r.returncode, 1)
            self.assertIn("password protected", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_recipes_names_and_a_number_in_the_map(self):
        self.assertIn("Presentation", h.__all__)
        self.assertIn("Presentation", sl.__all__)
        values = self.tmp / "v.json"
        values.write_text('{"S0": 12}', encoding="utf-8")
        r = run("replace_text.py", self.save(self.titled(1)), self.tmp / "o.pptx", "--map", values)
        self.assertEqual(r.returncode, 2)
        self.assertIn("between quotes", r.stderr)


if __name__ == "__main__":
    unittest.main()

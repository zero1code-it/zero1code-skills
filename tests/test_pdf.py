"""Needs: pip install pypdf pdfplumber reportlab. Run: python -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfReader
from reportlab.pdfgen import canvas

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "pdf" / "scripts"


def run(script, *args, env=None):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True,
                          env={**os.environ, **(env or {})}, encoding="utf-8")


def sample(path, pages, extra=""):
    c = canvas.Canvas(str(path))
    for n in range(1, pages + 1):
        c.drawString(72, 750, f"Pagina {n} {extra} Città è € totale")
        c.showPage()
    c.save()


try:
    import pdfplumber  # noqa: F401
except ImportError:
    pdfplumber = None


class PdfTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.a, self.b = self.d / "a.pdf", self.d / "b.pdf"
        sample(self.a, 4)
        sample(self.b, 4, "diverso")

    def tearDown(self):
        self.tmp.cleanup()

    def pages(self, p):
        return len(PdfReader(p).pages)

    def test_merge_pages_rotate_split(self):
        m = self.d / "m.pdf"
        self.assertEqual(run("pdftool.py", "merge", m, self.a, self.b).returncode, 0)
        self.assertEqual(self.pages(m), 8)
        o = self.d / "o.pdf"
        self.assertEqual(run("pdftool.py", "pages", m, o, "3,1,end").returncode, 0)
        self.assertEqual(self.pages(o), 3)
        self.assertIn("Pagina 3", PdfReader(o).pages[0].extract_text())
        r = self.d / "r.pdf"
        run("pdftool.py", "rotate", self.a, r, "2", 90)
        self.assertEqual(PdfReader(r).pages[1]["/Rotate"], 90)
        self.assertEqual(run("pdftool.py", "split", self.a, self.d / "s", "--every", 2).returncode, 0)
        self.assertEqual(len(list((self.d / "s").glob("*.pdf"))), 2)
        self.assertNotEqual(run("pdftool.py", "pages", self.a, self.d / "x.pdf", "9").returncode, 0)

    def test_crop_stamp_compress(self):
        c = self.d / "c.pdf"
        run("pdftool.py", "crop", self.a, c, "--margins", "10,10,10,10")
        self.assertAlmostEqual(float(PdfReader(c).pages[0].mediabox.width), 595.28 - 20 * 72 / 25.4, delta=1)
        s = self.d / "s.pdf"
        self.assertEqual(run("pdftool.py", "stamp", self.a, s, "--watermark", "BOZZA", "--footer", "Pag. {n}/{N}").returncode, 0)
        self.assertIn("Pag. 2/4", PdfReader(s).pages[1].extract_text())
        self.assertEqual(run("pdftool.py", "compress", self.a, self.d / "z.pdf").returncode, 0)

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_text_tables_diff(self):
        t = run("pdftool.py", "text", self.a, "--pages", "1")
        self.assertIn("Città è € totale", t.stdout)
        diff = run("pdftool.py", "diff", self.a, self.b)
        self.assertEqual(diff.returncode, 1)
        self.assertIn("diverso", diff.stdout)
        self.assertEqual(run("pdftool.py", "diff", self.a, self.a).returncode, 0)
        self.assertNotEqual(run("pdftool.py", "tables", self.a, self.d / "t").returncode, 0)  # no table: says so

    def test_password(self):
        from pypdf import PdfWriter
        w = PdfWriter(clone_from=self.a)
        w.encrypt("segreta", algorithm="AES-256")
        enc = self.d / "enc.pdf"
        with open(enc, "wb") as fh:
            w.write(fh)
        self.assertNotEqual(run("describe.py", enc).returncode, 0)
        out = self.d / "dec.pdf"
        self.assertNotEqual(run("pdftool.py", "decrypt", enc, out, "--password-env", "PW", env={"PW": "sbagliata"}).returncode, 0)
        self.assertEqual(run("pdftool.py", "decrypt", enc, out, "--password-env", "PW", env={"PW": "segreta"}).returncode, 0)
        self.assertFalse(PdfReader(out).is_encrypted)

    def test_form_fill_flatten(self):
        form = self.d / "form.pdf"
        c = canvas.Canvas(str(form))
        c.drawString(72, 780, "Modulo")
        c.acroForm.textfield(name="cognome", x=72, y=700, width=200, height=20)
        c.save()
        self.assertIn("cognome", run("pdftool.py", "fields", form).stdout)
        vals = self.d / "v.json"
        vals.write_text(json.dumps({"cognome": "Rossi è"}), encoding="utf-8")
        out = self.d / "filled.pdf"
        self.assertEqual(run("pdftool.py", "fill", form, out, vals).returncode, 0)
        self.assertEqual(PdfReader(out).get_fields()["cognome"]["/V"], "Rossi è")
        flat = self.d / "flat.pdf"
        self.assertEqual(run("pdftool.py", "fill", form, flat, vals, "--flatten").returncode, 0)
        self.assertFalse(PdfReader(flat).get_fields())
        self.assertIn("Rossi", PdfReader(flat).pages[0].extract_text())
        bad = self.d / "bad.json"
        bad.write_text('{"nope": "x"}')
        self.assertNotEqual(run("pdftool.py", "fill", form, self.d / "n.pdf", bad).returncode, 0)

    def test_signed_pdf_is_protected_and_sniff(self):
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject, NameObject, ArrayObject, TextStringObject
        w = PdfWriter(clone_from=self.a)
        sig = w._add_object(DictionaryObject({NameObject("/FT"): NameObject("/Sig"), NameObject("/T"): TextStringObject("Firma1"),
                                              NameObject("/V"): DictionaryObject({NameObject("/Type"): NameObject("/Sig")})}))
        w._root_object[NameObject("/AcroForm")] = DictionaryObject({NameObject("/Fields"): ArrayObject([sig])})
        signed = self.d / "signed.pdf"
        with open(signed, "wb") as fh:
            w.write(fh)
        r = run("pdftool.py", "rotate", signed, self.d / "o.pdf", "1", 90)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("signature", r.stderr)
        self.assertEqual(run("pdftool.py", "rotate", signed, self.d / "o.pdf", "1", 90, "--allow-break-signature").returncode, 0)
        self.assertIn("SIGNED", run("describe.py", signed).stdout)
        p7m = self.d / "fattura.pdf.p7m"
        p7m.write_bytes(b"\x30\x82\x01\x00" + b"%PDF-1.4 inside" + b"\x00" * 50)
        out = run("describe.py", p7m)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("p7m", out.stdout)
        xml = self.d / "daticert.xml"
        xml.write_text('<?xml version="1.0"?><postacert tipo="accettazione"/>')
        self.assertIn("daticert", run("describe.py", xml).stdout)

    def test_describe_scanned_and_make_pdf(self):
        from PIL import Image
        img = self.d / "scan.pdf"
        Image.new("RGB", (400, 400), "white").save(img)
        out = run("describe.py", img)
        self.assertIn("SCANNED", out.stdout)
        md = self.d / "offerta.md"
        md.write_text("# Offerta\n\nTesto **grassetto** con è à € ù.\n\n- uno\n- due\n\n| Voce | Importo |\n|---|---|\n| Licenza | 1.200,00 € |\n",
                      encoding="utf-8")
        pdf = self.d / "offerta.pdf"
        self.assertEqual(run("make_pdf.py", md, pdf, "--title", "Offerta").returncode, 0)
        text = PdfReader(pdf).pages[0].extract_text()
        self.assertIn("1.200,00 €", text)
        self.assertIn("Pagina 1 di 1", text)
        self.assertAlmostEqual(float(PdfReader(pdf).pages[0].mediabox.width), 595.28, delta=1)

    def write(self, writer, name):
        path = self.d / name
        with open(path, "wb") as fh:
            writer.write(fh)
        return path

    def test_images_names_cannot_leave_the_folder_or_collide(self):
        from PIL import Image
        from pypdf import PdfWriter
        from pypdf.generic import NameObject
        src = self.d / "img.pdf"
        Image.new("RGB", (20, 20), "red").save(src)
        w = PdfWriter(clone_from=src)
        xobjects = w.pages[0]["/Resources"]["/XObject"]
        key = next(iter(xobjects))
        image = xobjects.raw_get(key)
        del xobjects[key]
        for name in ("/../../evil", "/..\\..\\evil", "/C:\\evil", "/a:b", "/a_b", "/A_B"):
            xobjects[NameObject(name)] = image
        bad = self.write(w, "names.pdf")
        out = self.d / "deep" / "img"
        r = run("pdftool.py", "images", bad, out)
        self.assertEqual(r.returncode, 0, r.stderr)
        files = [p for p in out.iterdir() if p.is_file()]
        self.assertEqual(len(files), 6, [p.name for p in files])
        self.assertEqual([p for p in self.d.rglob("*evil*") if p.parent != out], [])

    def form(self):
        path = self.d / "pre.pdf"
        c = canvas.Canvas(str(path))
        c.drawString(72, 780, "Modulo")
        c.acroForm.textfield(name="nome", x=72, y=700, width=200, height=20, value="Giovanna")
        c.acroForm.textfield(name="citta", x=72, y=660, width=200, height=20)
        c.acroForm.checkbox(name="ok", x=72, y=600, checked=True)
        c.save()
        return path

    def widgets(self, path):
        return [a for p in PdfReader(path).pages for a in (p.get("/Annots") or [])
                if a.get_object().get("/Subtype") == "/Widget"]

    def test_flatten_burns_values_into_the_page_and_drops_widgets(self):
        form = self.form()
        from pypdf import PdfWriter
        from pypdf.generic import NameObject
        w = PdfWriter(clone_from=form)  # lists stored as indirect objects, as many producers do
        w.pages[0][NameObject("/Annots")] = w._add_object(w.pages[0]["/Annots"])
        form = self.write(w, "indirect.pdf")
        flat = self.d / "flat.pdf"
        r = run("pdftool.py", "flatten", form, flat)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Giovanna", PdfReader(flat).pages[0].extract_text())
        self.assertEqual(self.widgets(flat), [])
        self.assertIn(b"Do", PdfReader(flat).pages[0].get_contents().get_data())
        vals = self.d / "v.json"
        vals.write_text(json.dumps({"citta": "Torino"}), encoding="utf-8")
        both = self.d / "both.pdf"
        self.assertEqual(run("pdftool.py", "fill", form, both, vals, "--flatten").returncode, 0)
        text = PdfReader(both).pages[0].extract_text()
        self.assertIn("Torino", text)
        self.assertIn("Giovanna", text)  # a field filled before this run is not lost
        self.assertEqual(self.widgets(both), [])

    def test_no_operation_overwrites_one_of_its_inputs(self):
        before = self.a.read_bytes()
        r = run("pdftool.py", "merge", self.a, self.b, self.d / "." / "a.pdf")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.a.read_bytes(), before)
        form = self.form()
        vals = self.d / "v.json"
        vals.write_text('{"citta": "x"}')
        self.assertNotEqual(run("pdftool.py", "fill", form, vals, vals).returncode, 0)
        self.assertEqual(vals.read_text(), '{"citta": "x"}')

    def test_signature_in_kids_is_seen_also_by_decrypt(self):
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject, NameObject, ArrayObject, TextStringObject
        w = PdfWriter(clone_from=self.a)
        kid = w._add_object(DictionaryObject({NameObject("/T"): TextStringObject("Firma"),
                            NameObject("/V"): DictionaryObject({NameObject("/Type"): NameObject("/Sig")})}))
        parent = w._add_object(DictionaryObject({NameObject("/FT"): NameObject("/Sig"), NameObject("/T"): TextStringObject("Area"),
                                                 NameObject("/Kids"): w._add_object(ArrayObject([kid]))}))
        w._root_object[NameObject("/AcroForm")] = DictionaryObject({NameObject("/Fields"): ArrayObject([parent])})
        signed = self.write(w, "kids.pdf")
        r = run("pdftool.py", "rotate", signed, self.d / "o.pdf", "1", 90)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("Area.Firma", r.stderr)
        w = PdfWriter(clone_from=signed)
        w.encrypt("segreta", algorithm="AES-256")
        enc = self.write(w, "kids-enc.pdf")
        out, env = self.d / "dec.pdf", {"PW": "segreta"}
        r = run("pdftool.py", "decrypt", enc, out, "--password-env", "PW", env=env)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("signed", r.stderr)
        self.assertEqual(run("pdftool.py", "decrypt", enc, out, "--password-env", "PW", "--allow-break-signature",
                             env=env).returncode, 0)

    def test_rewrites_keep_fields_bookmarks_and_attachments(self):
        from pypdf import PdfWriter
        src = self.d / "rich.pdf"
        c = canvas.Canvas(str(src))
        for n in (1, 2):
            c.bookmarkPage(f"p{n}")
            c.addOutlineEntry(f"Sezione {n}", f"p{n}")
            c.acroForm.textfield(name=f"campo{n}", x=72, y=700, width=200, height=20)
            c.showPage()
        c.save()
        w = PdfWriter(clone_from=src)
        w.add_attachment("nota.txt", b"ciao")
        src = self.write(w, "rich2.pdf")
        for args in (("rotate", "1", 90), ("stamp", "--header", "X"), ("crop", "--margins", "1,1,1,1"), ("compress",),
                     ("pages", "2,1")):
            out = self.d / f"{args[0]}.pdf"
            r = run("pdftool.py", args[0], src, out, *args[1:])
            self.assertEqual(r.returncode, 0, r.stderr)
            got = PdfReader(out)
            self.assertEqual(set(got.get_fields() or {}), {"campo1", "campo2"}, args[0])
            self.assertEqual(sorted(o.title for o in got.outline), ["Sezione 1", "Sezione 2"], args[0])
            self.assertEqual(list(got.attachments), ["nota.txt"], args[0])

    def test_a_repeated_page_keeps_its_fields_on_every_copy(self):
        out = self.d / "twice.pdf"
        self.assertEqual(run("pdftool.py", "pages", self.form(), out, "1,1").returncode, 0)
        self.assertEqual([len(p.get("/Annots", [])) for p in PdfReader(out).pages], [3, 3])

    def test_stamp_is_upright_on_rotated_pages(self):
        from pypdf import PdfWriter
        for angle, direction in ((90, (0, 1)), (180, (-1, 0)), (270, (0, -1))):
            w = PdfWriter(clone_from=self.a)
            w.pages[0].rotate(angle)
            src = self.write(w, f"rot{angle}.pdf")
            out = self.d / f"st{angle}.pdf"
            self.assertEqual(run("pdftool.py", "stamp", src, out, "--footer", "PIEDE").returncode, 0)
            seen = []

            def visit(text, cm, tm, font, size):
                if "PIEDE" in text:
                    a, b = tm[0] * cm[0] + tm[1] * cm[2], tm[0] * cm[1] + tm[1] * cm[3]
                    x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
                    y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
                    seen.append(((round(a), round(b)), x, y))

            page = PdfReader(out).pages[0]
            page.extract_text(visitor_text=visit)
            self.assertEqual(seen[0][0], direction, angle)
            _, x, y = seen[0]
            w_, h_ = float(page.mediabox.width), float(page.mediabox.height)
            # distance from the edge that is shown at the bottom
            self.assertLess({90: w_ - x, 180: h_ - y, 270: x}[angle], 50, angle)


    def fill_note(self, value):
        form = self.d / "n.pdf"
        c = canvas.Canvas(str(form))
        c.drawString(72, 700, "Note")
        c.acroForm.textfield(name="note", x=72, y=600, width=200, height=60, fieldFlags="multiline", maxlen=9000)
        c.save()
        vals = self.d / "note.json"
        vals.write_text(json.dumps({"note": value}), encoding="utf-8")
        out = self.d / "n_flat.pdf"
        return run("pdftool.py", "fill", form, out, vals, "--flatten"), out

    def fonts(self, path):
        sys.path.insert(0, str(SCRIPTS))
        from describe import unembedded_fonts
        return unembedded_fonts(PdfReader(path))

    def flat_text(self, path):
        """Text of the page including the burnt-in field drawings."""
        return " ".join(PdfReader(path).pages[0].extract_text().split())

    def test_flatten_wraps_long_multiline_text_instead_of_cutting_it(self):
        r, out = self.fill_note("Abilitazione richiesta per il pilota di marzo, gia formato sui terminali: ULTIMA")
        self.assertEqual(r.returncode, 0, r.stderr)
        text = PdfReader(out).pages[0].extract_text()
        self.assertIn("ULTIMA", text)
        self.assertGreater(len([x for x in text.splitlines() if x.strip()]), 1)

    def test_text_that_cannot_fit_is_reported(self):
        r, out = self.fill_note("parola " * 400)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("do not fit", r.stderr)
        self.assertIn("…", PdfReader(out).pages[0].extract_text())

    def test_button_values_with_or_without_slash(self):
        vals = self.d / "v.json"
        vals.write_text('{"ok": "Off"}')
        out = self.d / "o.pdf"
        self.assertEqual(run("pdftool.py", "fill", self.form(), out, vals).returncode, 0)
        self.assertEqual(PdfReader(out).get_fields()["ok"]["/V"], "/Off")
        vals.write_text('{"ok": "Forse"}')
        self.assertNotEqual(run("pdftool.py", "fill", self.form(), out, vals).returncode, 0)

    def test_watermark_is_see_through_and_footer_avoids_the_old_one(self):
        src = self.d / "f.pdf"
        c = canvas.Canvas(str(src))
        c.drawCentredString(297, 10 * 72 / 25.4, "VECCHIO")
        c.save()
        out = self.d / "w.pdf"
        r = run("pdftool.py", "stamp", src, out, "--watermark", "BOZZA", "--footer", "NUOVO")
        self.assertEqual(r.returncode, 0, r.stderr)
        page = PdfReader(out).pages[0]
        states = page["/Resources"]["/ExtGState"].values()
        self.assertTrue(any(float(s.get_object().get("/ca", 1)) < 0.3 for s in states))
        if pdfplumber:
            with pdfplumber.open(out) as pdf:
                top = {w["text"]: w["top"] for w in pdf.pages[0].extract_words()}
            self.assertGreater(abs(top["NUOVO"] - top["VECCHIO"]), 10)

    def test_merge_keeps_attachments_and_separates_equal_field_names(self):
        from pypdf import PdfWriter
        w = PdfWriter(clone_from=self.form())
        w.add_attachment("nota.txt", b"ciao")
        one = self.write(w, "one.pdf")
        out = self.d / "m.pdf"
        self.assertEqual(run("pdftool.py", "merge", out, one, self.form()).returncode, 0)
        got = PdfReader(out)
        self.assertIn("nota.txt", got.attachments)
        self.assertTrue({"nome", "doc2.nome"} <= set(got.get_fields()), list(got.get_fields()))

    def markdown(self, text, *args):
        md = self.d / "x.md"
        md.write_text(text, encoding="utf-8")
        out = self.d / "x.pdf"
        r = run("make_pdf.py", md, out, *args, "--force")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r, PdfReader(out)

    def test_report_has_cover_clickable_toc_bookmarks_and_embedded_fonts(self):
        rows = "".join(f"| Voce {i} | {i},00 € |\n" for i in range(60))
        body = "".join(f"## Capitolo {i}\n\n{'Testo è più lungo. ' * 60}\n\n" for i in range(1, 4))
        r, got = self.markdown("# Relazione\n\n" + body + "## Prezzi\n\nTabella: Dettaglio\n| Voce | Importo |\n|---|---|\n" + rows +
                               "| Totale | 1.770,00 € |\n\n```grafico barre\nTitolo: Errori\nA: 1,5\nB: -2\n```\n\n"
                               "> Nota importante\n\n```firme\nIl fornitore: A. Rossi\nIl cliente: B. Verdi\n```\n",
                               "--brand", "#FFEE00")
        self.assertIn("darkened", r.stderr)
        if "using Helvetica" not in r.stderr:  # declared fallback when the machine has no TTF font
            self.assertEqual(self.fonts(self.d / "x.pdf"), [])
        texts = [p.extract_text() for p in got.pages]
        self.assertIn("Sommario", texts[1])
        self.assertTrue(got.pages[1].get("/Annots"))  # the entries are links
        self.assertIn("Capitolo 2", [o.title for o in got.outline if not isinstance(o, list)])
        self.assertIn(f"Pagina 3 di {len(texts)}", texts[2])
        self.assertEqual(got.trailer["/Root"]["/Lang"], "it-IT")
        table_pages = [t for t in texts if "Voce 5" in t]
        self.assertGreater(sum("Importo" in t for t in texts), 1)  # header repeated
        self.assertTrue(any("Prezzi" in t and "Tabella 1." in t for t in table_pages))  # heading not left alone
        self.assertIn("Figura 1.", " ".join(texts))

    def test_letter_and_sheet(self):
        _, got = self.markdown("---\ntype: lettera\norg: Studio Riva\nrecipient: Ditta X; Via Roma 1\nsigner: L. Riva\n"
                               "subject: Proroga\n---\nGentile cliente,\n\ntesto.\n")
        text = got.pages[0].extract_text()
        for piece in ("Studio Riva", "Via Roma 1", "Oggetto: Proroga", "L. Riva"):
            self.assertIn(piece, text)
        r, got = self.markdown("# Scheda\n\n" + "Riga di testo abbastanza lunga da occupare spazio.\n\n" * 24, "--type", "scheda")
        self.assertEqual(len(got.pages), 1, r.stdout)

    def test_make_form_fields_order_and_overlay_and_check(self):
        spec = self.d / "spec.json"
        spec.write_text(json.dumps({"title": "Modulo è", "sections": [{"title": "Dati", "fields": [
            {"name": "cognome", "label": "Cognome", "half": True, "required": True}, {"name": "nome", "label": "Nome", "half": True},
            {"name": "turno", "label": "Turno", "type": "radio", "options": ["Notte", "Giorno"]},
            {"name": "note", "label": "Note", "type": "multiline"}]}]}), encoding="utf-8")
        out = self.d / "form2.pdf"
        r = run("make_form.py", spec, out)
        self.assertEqual(r.returncode, 0, r.stderr)
        annots = [a.get_object() for a in PdfReader(out).pages[0]["/Annots"]]
        names = [str(a.get("/T") or a["/Parent"].get_object()["/T"]) for a in annots]
        self.assertEqual(names, ["cognome", "nome", "turno", "turno", "note"])  # tab order
        self.assertEqual(annots[0]["/TU"], "Cognome")
        over = self.d / "over.json"
        over.write_text(json.dumps([{"page": 1, "x": 20, "y": 200, "w": 80, "h": 6, "text": "Niccolò D'Angelo – 12 €"}]), encoding="utf-8")
        filled = self.d / "over.pdf"
        r = run("pdftool.py", "overlay", out, filled, over)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Niccolò D'Angelo – 12 €", PdfReader(filled).pages[0].extract_text())
        self.assertEqual(set(PdfReader(filled).get_fields()), {"cognome", "nome", "turno", "note"})

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_check_reports_overlapping_and_off_page_text(self):
        bad = self.d / "bad.pdf"
        c = canvas.Canvas(str(bad))
        c.drawString(100, 700, "Prima riga di testo")
        c.drawString(102, 699, "Seconda sovrapposta")
        c.drawString(560, 500, "Testo che esce dalla pagina")
        c.save()
        r = run("describe.py", bad, "--check")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("overlapping", r.stdout)
        self.assertIn("outside the page", r.stdout)
        ok = run("describe.py", self.a, "--check")
        self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_render_previews(self):
        try:
            import pypdfium2  # noqa: F401
        except ImportError:
            self.skipTest("pip install pypdfium2")
        r = run("pdftool.py", "render", self.a, self.d / "png", "--pages", "1-2", "--grid")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(list((self.d / "png").glob("*.png"))), 2)


    def tool(self):
        sys.path.insert(0, str(SCRIPTS))
        import pdftool
        return pdftool

    def test_nothing_existing_is_replaced_without_force(self):
        before = self.a.read_bytes()
        r = run("pdftool.py", "merge", self.a, self.b, self.b)  # the output is the first argument
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.a.read_bytes(), before)
        self.assertEqual(run("pdftool.py", "merge", self.a, self.b, self.b, "--force").returncode, 0)
        md = self.d / "x.md"
        md.write_text("testo", encoding="utf-8")
        self.assertNotEqual(run("make_pdf.py", md, self.b).returncode, 0)
        parts = self.d / "parts"
        self.assertEqual(run("pdftool.py", "split", self.b, parts, "--every", 4).returncode, 0)
        self.assertNotEqual(run("pdftool.py", "split", self.b, parts, "--every", 4).returncode, 0)
        mine = self.d / "user"
        mine.mkdir()
        (mine / "page001.png").write_bytes(b"of the user")
        self.assertNotEqual(run("pdftool.py", "render", self.b, mine).returncode, 0)
        self.assertEqual((mine / "page001.png").read_bytes(), b"of the user")
        for _ in range(2):  # our own preview folder can be drawn again
            self.assertEqual(run("pdftool.py", "render", self.b, self.d / "prev", "--pages", "1").returncode, 0)

    def test_protected_pdf_needs_the_owner_password_to_be_changed(self):
        from pypdf import PdfWriter
        w = PdfWriter(clone_from=self.a)
        w.encrypt("utente", "padrone", algorithm="AES-256")
        enc = self.write(w, "enc.pdf")
        for command, last in (("rotate", ("1", 90)), ("stamp", ("--header", "X"))):
            out = self.d / f"{command}.pdf"
            r = run("pdftool.py", command, enc, out, *last, "--password-env", "PW", env={"PW": "utente"})
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertFalse(out.exists())
            r = run("pdftool.py", command, enc, out, *last, "--password-env", "PW", env={"PW": "padrone"})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("NOT", r.stderr)

    def test_layers_stay_hidden_after_pages_split_and_merge(self):
        from pypdf import PdfWriter
        from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject
        w = PdfWriter(clone_from=self.a)
        group = w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/OCG"),
                                                NameObject("/Name"): TextStringObject("nascosto")}))
        for page in w.pages:
            page["/Resources"].get_object()[NameObject("/Properties")] = DictionaryObject({NameObject("/oc1"): group})
        w._root_object[NameObject("/OCProperties")] = DictionaryObject({
            NameObject("/OCGs"): ArrayObject([group]),
            NameObject("/D"): DictionaryObject({NameObject("/OFF"): ArrayObject([group])})})
        src = self.write(w, "layers.pdf")
        outs = [self.d / "p.pdf", self.d / "m.pdf", self.d / "s" / "layers_p1-4.pdf"]
        self.assertEqual(run("pdftool.py", "pages", src, outs[0], "1,1").returncode, 0)
        self.assertEqual(run("pdftool.py", "merge", outs[1], src, src).returncode, 0)
        self.assertEqual(run("pdftool.py", "split", src, self.d / "s", "--every", 4).returncode, 0)
        for out in outs:
            got = PdfReader(out)
            off = [g.idnum for g in got.trailer["/Root"]["/OCProperties"]["/D"]["/OFF"]]
            for page in got.pages:  # the group a page draws is the one that is switched off
                self.assertIn(page["/Resources"]["/Properties"].raw_get("/oc1").idnum, off, out.name)

    def test_crop_starts_from_what_is_visible(self):
        from pypdf import PdfWriter
        from pypdf.generic import RectangleObject
        w = PdfWriter(clone_from=self.a)
        w.pages[0].cropbox = RectangleObject([100, 100, 400, 700])
        src, out = self.write(w, "boxed.pdf"), self.d / "c2.pdf"
        self.assertEqual(run("pdftool.py", "crop", src, out, "--margins", "0,0,0,0").returncode, 0)
        self.assertEqual([float(v) for v in PdfReader(out).pages[0].mediabox], [100, 100, 400, 700])

    def test_extracted_text_never_becomes_a_formula(self):
        tool = self.tool()
        self.assertEqual(tool.no_formula("=1+1"), "'=1+1")
        self.assertEqual(tool.no_formula("@SUM(A1)"), "'@SUM(A1)")
        self.assertEqual(tool.no_formula("-48,60 €"), "-48,60 €")
        try:
            import openpyxl
        except ImportError:
            self.skipTest("pip install openpyxl")
        from reportlab.platypus import SimpleDocTemplate, Table
        src = self.d / "t.pdf"
        SimpleDocTemplate(str(src)).build([Table([["Voce", "Nota"], ["a", "=1+1"]],
                                                 style=[("GRID", (0, 0), (-1, -1), 1, "black")])])
        self.assertEqual(run("pdftool.py", "tables", src, self.d / "t", "--xlsx").returncode, 0)
        cell = openpyxl.load_workbook(self.d / "t" / "tables.xlsx").worksheets[0]["B2"]
        self.assertEqual((cell.value, cell.data_type), ("=1+1", "s"))

    def test_markdown_loses_nothing(self):
        sys.path.insert(0, str(SCRIPTS))
        import make_pdf
        self.assertEqual([make_pdf.number(x) for x in ("21.4", "1.234", "1.234,5", "-48,6", "0.500")],
                         [21.4, 1234, 1234.5, -48.6, 0.5])
        _, got = self.markdown("1. primo\n\n2. secondo\n\ntesto\n\n3. terzo\n\nTabella: nessuna tabella qui\n\n"
                               "| a | b |\n|---|---|\n| - | - |\n")
        text = " ".join(got.pages[0].extract_text().split())
        for piece in ("1. primo", "2. secondo", "3. terzo", "nessuna tabella qui", "- -"):
            self.assertIn(piece, text)
        md = self.d / "g.md"
        md.write_text("```grafico barre\nA: 1\nriga persa 5\n```\n", encoding="utf-8")
        r = run("make_pdf.py", md, self.d / "g.pdf")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("riga persa", r.stderr)

    def test_xfa_is_refused_and_reported(self):
        from pypdf import PdfWriter
        from pypdf.generic import NameObject, TextStringObject
        w = PdfWriter(clone_from=self.form())
        w._root_object["/AcroForm"].get_object()[NameObject("/XFA")] = TextStringObject("<xdp/>")
        xfa = self.write(w, "xfa.pdf")
        vals = self.d / "v.json"
        vals.write_text('{"citta": "x"}')
        for args in (("fill", xfa, self.d / "o.pdf", vals), ("flatten", xfa, self.d / "o.pdf")):
            r = run("pdftool.py", *args)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("XFA", r.stderr)
        self.assertIn("XFA", run("describe.py", xfa).stdout)

    def nest(self, parent_type, child_type, kids):
        """A form whose text widgets hang under one parent field. kids = [(partial name or None, y)]."""
        from pypdf import PdfWriter
        from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject
        path = self.d / "plain.pdf"
        c = canvas.Canvas(str(path))
        c.drawString(72, 780, "Modulo")
        for n, (_, y) in enumerate(kids):
            c.acroForm.textfield(name=f"tmp{n}", x=72, y=y, width=200, height=20)
        c.save()
        w = PdfWriter(clone_from=path)
        parent = DictionaryObject({NameObject("/T"): TextStringObject("persona")})
        if parent_type:
            parent[NameObject("/FT")] = NameObject(parent_type)
        ref = w._add_object(parent)
        refs = list(w.pages[0]["/Annots"])
        for annot, (name, _) in zip(refs, kids):
            widget = annot.get_object()
            for key in ("/T", "/V") + (() if child_type else ("/FT",)):
                widget.pop(NameObject(key), None)
            if name:
                widget[NameObject("/T")] = TextStringObject(name)
            widget[NameObject("/Parent")] = ref
        parent[NameObject("/Kids")] = ArrayObject(refs)
        w._root_object["/AcroForm"].get_object()[NameObject("/Fields")] = ArrayObject([ref])
        return self.write(w, "nested.pdf")

    def fill_both_ways(self, form, values, shown, times=1):
        vals = self.d / "v.json"
        vals.write_text(json.dumps(values), encoding="utf-8")
        for flags in ((), ("--flatten",)):
            out = self.d / f"out{len(flags)}.pdf"
            r = run("pdftool.py", "fill", form, out, vals, *flags, "--force")
            self.assertEqual(r.returncode, 0, r.stderr)
            tool, got = self.tool(), PdfReader(out)
            if flags:
                self.assertEqual(got.pages[0].extract_text().count(shown), times)
            else:
                for name, value in values.items():
                    widgets = tool.widgets_by_name(got)[name]
                    self.assertEqual(len(widgets), times)
                    for w in widgets:
                        self.assertEqual(str(tool.inherited(w, "/V")), value)
                        self.assertIn(shown.encode("latin-1"), self.drawn_text(w, got))

    def drawn_text(self, widget, reader):
        """Text of the widget's own drawing."""
        from pypdf import PdfWriter
        w = PdfWriter()
        page = w.add_blank_page(300, 100)
        look = widget["/AP"]["/N"].get_object().clone(w)
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/XObject"): DictionaryObject(
            {NameObject("/F"): w._add_object(look)})})
        stream = DecodedStreamObject()
        stream.set_data(b"q /F Do Q")
        page[NameObject("/Contents")] = w._add_object(stream)
        path = self.write(w, "look.pdf")
        return PdfReader(path).pages[0].extract_text().encode("latin-1", "replace")

    def test_fill_nested_field_name(self):
        form = self.nest(None, True, [("nome", 700)])
        self.fill_both_ways(form, {"persona.nome": "Giulia"}, "Giulia")

    def test_fill_type_only_on_the_parent_name_on_the_child(self):
        form = self.nest("/Tx", False, [("citta", 700)])
        self.fill_both_ways(form, {"persona.citta": "Bologna"}, "Bologna")

    def test_fill_same_field_in_two_places(self):
        form = self.nest("/Tx", False, [(None, 700), (None, 600)])
        self.fill_both_ways(form, {"persona": "Ripetuto"}, "Ripetuto", times=2)

    def test_fill_radio(self):
        path = self.d / "radio.pdf"
        c = canvas.Canvas(str(path))
        c.drawString(72, 780, "Modulo")
        for n, option in enumerate(("Mattino", "Sera")):
            c.acroForm.radio(name="turno", value=option, selected=False, x=72 + n * 60, y=700)
        c.save()
        vals = self.d / "v.json"
        vals.write_text('{"turno": "Sera"}')
        out = self.d / "r.pdf"
        r = run("pdftool.py", "fill", path, out, vals)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = PdfReader(out)
        self.assertEqual(got.get_fields()["turno"]["/V"], "/Sera")
        self.assertEqual([a.get_object()["/AS"] for a in got.pages[0]["/Annots"]], ["/Off", "/Sera"])
        flat = self.d / "rf.pdf"
        self.assertEqual(run("pdftool.py", "fill", path, flat, vals, "--flatten").returncode, 0)
        page = PdfReader(flat).pages[0]
        drawn = [x.get_object().get_data() for x in page["/Resources"]["/XObject"].values()]
        self.assertEqual(len(drawn), 2)
        self.assertNotEqual(drawn[0], drawn[1])  # one ticked, one not

    def test_fill_fails_when_a_field_does_not_take_the_value(self):
        from pypdf import PdfWriter
        from pypdf.generic import NameObject, NumberObject
        w = PdfWriter(clone_from=self.form())
        for annot in w.pages[0]["/Annots"]:
            if annot.get_object().get("/T") == "citta":
                annot.get_object()[NameObject("/F")] = NumberObject(2)  # hidden
        src = self.write(w, "hidden.pdf")
        vals = self.d / "v.json"
        vals.write_text('{"citta": "x", "nome": "y"}')
        for flags in ((), ("--flatten",)):
            out = self.d / "h.pdf"
            r = run("pdftool.py", "fill", src, out, vals, *flags)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn("citta", r.stderr)
            self.assertNotIn("nome", r.stderr)
            self.assertFalse(out.exists())

    def test_split_does_not_copy_attachments_unless_asked(self):
        from pypdf import PdfWriter
        w = PdfWriter(clone_from=self.a)
        w.add_attachment("riservato.txt", b"x")
        src = self.write(w, "att.pdf")
        r = run("pdftool.py", "split", src, self.d / "no", "--every", 4)
        self.assertIn("riservato.txt", r.stderr)
        self.assertEqual(list(PdfReader(self.d / "no" / "att_p1-4.pdf").attachments), [])
        run("pdftool.py", "split", src, self.d / "si", "--every", 4, "--attachments")
        self.assertEqual(list(PdfReader(self.d / "si" / "att_p1-4.pdf").attachments), ["riservato.txt"])

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_text_out_keeps_accents_for_powershell(self):
        out = self.d / "a.txt"
        self.assertEqual(run("pdftool.py", "text", self.a, "--out", out).returncode, 0)
        self.assertTrue(out.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertIn("Città è €", out.read_text(encoding="utf-8-sig"))

    def test_password_window_and_old_pypdf(self):
        from types import SimpleNamespace
        from unittest import mock
        tool = self.tool()
        args = SimpleNamespace(password_env=None, ask_password=True, cmd="decrypt")
        with mock.patch("tkinter.Tk"), mock.patch("tkinter.simpledialog.askstring", return_value="s") as ask:
            self.assertEqual((tool.secret(args), tool.secret(args)), ("s", "s"))
        self.assertEqual(ask.call_count, 1)
        with mock.patch("tkinter.Tk", side_effect=RuntimeError("no display")), self.assertRaises(SystemExit):
            tool.ask_password("x")
        with self.assertRaises(SystemExit) as stop:
            tool.check_pypdf("7.0.0")
        self.assertIn("7.2", str(stop.exception))
        tool.check_pypdf("7.4.2")

    def scan(self):
        from PIL import Image
        path = self.d / "scan.pdf"
        Image.new("RGB", (600, 800), "white").save(path)
        return path

    def test_ocr_says_when_tesseract_is_missing_or_blocked(self):
        from unittest import mock
        tool = self.tool()
        with mock.patch.object(tool, "find_tesseract", return_value=None), \
                self.assertRaises(SystemExit) as stop:
            tool.tesseract("--list-langs")
        self.assertIn("not installed", str(stop.exception))
        with mock.patch.object(tool, "find_tesseract", return_value="tesseract"), \
                mock.patch.object(tool.subprocess, "run", side_effect=PermissionError), \
                self.assertRaises(SystemExit) as stop:
            tool.tesseract("--list-langs")
        self.assertIn("not be allowed", str(stop.exception))

    def test_ocr_adds_searchable_text_with_a_fake_engine(self):
        try:
            import pypdfium2  # noqa: F401
        except ImportError:
            self.skipTest("pip install pypdfium2")
        from unittest import mock

        from pypdf import PdfWriter
        tool = self.tool()

        def fake(*args, documents=()):
            if args[0] == "--list-langs":
                return "List of languages:\neng\nita\n"
            c = canvas.Canvas(args[1] + ".pdf", pagesize=(300, 400))
            c.drawString(20, 30, "Fattura riconosciuta numero 12", mode=3)
            c.save()
            return ""

        w = PdfWriter(clone_from=self.scan())
        w.pages[0].rotate(90)
        rotated = self.write(w, "scan90.pdf")
        with mock.patch.object(tool, "tesseract", fake):
            for source in (self.scan(), rotated):
                out = self.d / f"ocr_{source.name}"
                args = tool.build().parse_args(["ocr", str(source), str(out)])
                args.fn(args)
                page = PdfReader(out).pages[0]
                self.assertIn("Fattura riconosciuta", page.extract_text())
                self.assertEqual(len(page.images), 1)  # the scan itself is untouched
            def mute(*args, documents=()):
                if args[0] == "--list-langs":
                    return "ita"
                c = canvas.Canvas(args[1] + ".pdf", pagesize=(300, 400))
                c.showPage()
                c.save()
                return ""

            with mock.patch.object(tool, "tesseract", mute):
                args = tool.build().parse_args(["ocr", str(self.scan()), str(self.d / "mute.pdf")])
                with self.assertRaises(SystemExit) as stop:
                    args.fn(args)
                self.assertEqual(stop.exception.code, 2)
            args = tool.build().parse_args(["ocr", str(self.a), str(self.d / "no.pdf")])
            self.assertRaises(SystemExit, args.fn, args)  # nothing scanned

    def test_skill_md_stays_short(self):
        self.assertLess(len((SCRIPTS.parent / "SKILL.md").read_text(encoding="utf-8")), 9500)


    def test_diff_sees_field_values_scans_and_extra_pages(self):
        vals = self.d / "v.json"
        outs = []
        for amount in ("100 euro", "900 euro"):
            vals.write_text(json.dumps({"citta": amount}), encoding="utf-8")
            outs.append(self.d / f"{amount[0]}.pdf")
            self.assertEqual(run("pdftool.py", "fill", self.form(), outs[-1], vals).returncode, 0)
        r = run("pdftool.py", "diff", *outs)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("900 euro", r.stdout)
        self.assertIn("[field citta] = 100 euro", run("pdftool.py", "text", outs[0]).stdout)
        from PIL import Image
        scans = []
        for colour in ("white", "black"):
            scans.append(self.d / f"{colour}.pdf")
            Image.new("RGB", (100, 100), colour).save(scans[-1])
        r = run("pdftool.py", "diff", *scans)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("OCR", r.stdout)
        self.assertNotIn("identical", r.stdout)
        self.assertEqual(run("pdftool.py", "diff", scans[0], scans[0]).returncode, 0)
        r = run("pdftool.py", "text", scans[0])
        self.assertEqual(r.returncode, 2, r.stdout)
        from pypdf import PdfWriter
        w = PdfWriter(clone_from=self.a)
        w.add_blank_page(100, 100)
        self.assertEqual(run("pdftool.py", "diff", self.a, self.write(w, "longer.pdf")).returncode, 1)

    def test_a_scan_with_a_fax_line_is_still_a_scan(self):
        from PIL import Image
        src = self.d / "fax.pdf"
        image = self.d / "page.png"
        Image.new("RGB", (60, 80), "white").save(image)
        c = canvas.Canvas(str(src), pagesize=(595, 842))
        c.drawImage(str(image), 0, 0, 595, 842)
        c.drawString(30, 825, "FAX 27/12/2026 10:15 da 051 000000 pagina 1")
        c.save()
        r = run("describe.py", src, "--check")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("no text layer", r.stdout.replace("pages without text layer: [1]", "no text layer"))
        self.assertIn("pages without text layer: [1]", r.stdout)

    def test_programs_are_never_taken_from_the_current_or_document_folder(self):
        tool = self.tool()
        fake = self.d / ("tesseract.exe" if os.name == "nt" else "tesseract")
        fake.write_bytes(b"MZ planted")
        from unittest import mock
        old = os.getcwd()
        os.chdir(self.d)
        try:
            path = os.pathsep.join(["", ".", str(self.d), "relative"])
            with mock.patch.dict(os.environ, {"PATH": path}):
                os.environ.pop("NoDefaultCurrentDirectoryInExePath", None)
                self.assertIsNone(tool.find_program("tesseract", []))
                self.assertIsNone(tool.find_program("tesseract", [], [self.d]))
        finally:
            os.chdir(old)
        with mock.patch.dict(os.environ, {"PATH": str(self.d)}):
            self.assertIsNone(tool.find_program("tesseract", [], [self.d]))
            self.assertEqual(tool.find_program("tesseract", []), str(fake.resolve()))

    def test_decrypt_needs_the_owner_password(self):
        from pypdf import PdfWriter
        w = PdfWriter(clone_from=self.a)
        w.encrypt("utente", "padrone", algorithm="AES-256")
        enc, out = self.write(w, "enc.pdf"), self.d / "d.pdf"
        r = run("pdftool.py", "decrypt", enc, out, "--password-env", "PW", env={"PW": "utente"})
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertFalse(out.exists())
        r = run("pdftool.py", "decrypt", enc, out, "--password-env", "PW", env={"PW": "padrone"})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_encrypt_protects_with_aes(self):
        out = self.d / "e.pdf"
        r = run("pdftool.py", "encrypt", self.a, out, "--password-env", "PW", env={"PW": "s3gr€ta"})
        self.assertEqual(r.returncode, 0, r.stderr)
        got = PdfReader(out)
        self.assertTrue(got.is_encrypted)
        self.assertEqual(got.trailer["/Encrypt"]["/V"], 5)
        self.assertTrue(got.decrypt("s3gr€ta"))
        self.assertEqual(len(got.pages), 4)

    def field_form(self, **extra):
        path = self.d / "f.pdf"
        c = canvas.Canvas(str(path))
        c.drawString(72, 780, "Modulo")
        c.acroForm.textfield(name="qta", x=72, y=700, width=100, height=20, maxlen=3, value="1")
        c.acroForm.textfield(name="totale", x=72, y=660, width=100, height=20, value="10")
        c.acroForm.textfield(name="fisso", x=72, y=620, width=100, height=20, fieldFlags="readOnly")
        c.acroForm.choice(name="reparto", x=72, y=580, width=100, height=20, options=["Prelievo", "Resi"],
                          value="Resi", fieldFlags="combo")
        c.save()
        return path

    def test_fill_refuses_what_a_viewer_would_not_accept(self):
        form, vals, out = self.field_form(), self.d / "v.json", self.d / "o.pdf"
        for values, word in (({"qta": "99999"}, "at most"), ({"fisso": "x"}, "read-only"),
                             ({"reparto": "Cucina"}, "no choice")):
            vals.write_text(json.dumps(values), encoding="utf-8")
            r = run("pdftool.py", "fill", form, out, vals)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn(word, r.stderr)
            self.assertFalse(out.exists())
        vals.write_text('{"reparto": "Prelievo", "qta": "5"}')
        self.assertEqual(run("pdftool.py", "fill", form, out, vals).returncode, 0)

    def test_fill_warns_that_totals_are_not_recalculated(self):
        from pypdf import PdfWriter
        from pypdf.generic import ArrayObject, NameObject
        w = PdfWriter(clone_from=self.field_form())
        total = next(a for a in w.pages[0]["/Annots"] if a.get_object().get("/T") == "totale")
        w._root_object["/AcroForm"].get_object()[NameObject("/CO")] = ArrayObject([total])
        form = self.write(w, "calc.pdf")
        vals = self.d / "v.json"
        vals.write_text('{"qta": "5"}')
        for flags in ((), ("--flatten",)):
            r = run("pdftool.py", "fill", form, self.d / f"c{len(flags)}.pdf", vals, *flags)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("totale", r.stderr)
        vals.write_text('{"qta": "5", "totale": "50"}')
        self.assertEqual(run("pdftool.py", "fill", form, self.d / "c2.pdf", vals).returncode, 0)

    def test_crop_margins_follow_the_page_as_seen(self):
        from pypdf import PdfWriter
        mm = 72 / 25.4
        for angle, edge in ((0, "left"), (90, "bottom"), (180, "right"), (270, "top")):
            w = PdfWriter(clone_from=self.a)
            w.pages[0].rotate(angle)
            src, out = self.write(w, f"c{angle}.pdf"), self.d / f"cc{angle}.pdf"
            before = PdfReader(src).pages[0].cropbox
            self.assertEqual(run("pdftool.py", "crop", src, out, "--margins", "40,0,0,0").returncode, 0)
            box = PdfReader(out).pages[0].cropbox
            cut = {e: abs(float(getattr(box, e)) - float(getattr(before, e))) for e in ("left", "bottom", "right", "top")}
            self.assertAlmostEqual(cut.pop(edge), 40 * mm, delta=0.1, msg=angle)
            self.assertEqual(max(cut.values()), 0, angle)

    def test_split_never_overwrites_its_own_parts(self):
        out = self.d / "parts"
        r = run("pdftool.py", "split", self.a, out, "--ranges", "1-4;1,3,4")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(len(PdfReader(p).pages) for p in out.glob("*.pdf")), [3, 4])
        for bad in ("-1", "0"):
            self.assertNotEqual(run("pdftool.py", "split", self.a, self.d / "n", "--every", bad).returncode, 0)

    def test_stamp_takes_texts_from_a_file_and_keeps_braces(self):
        texts = self.d / "t.json"
        texts.write_bytes(json.dumps({"header": 'Il "Cliente"', "footer": "Rif. {pratica} {n}/{N}"}).encode("utf-8-sig"))
        out = self.d / "s.pdf"
        r = run("pdftool.py", "stamp", self.a, out, "--texts", texts)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = PdfReader(out).pages[1].extract_text()
        self.assertIn('Il "Cliente"', text)
        self.assertIn("Rif. {pratica} 2/4", text)

    def test_render_leaves_no_page_of_an_earlier_file(self):
        try:
            import pypdfium2  # noqa: F401
        except ImportError:
            self.skipTest("pip install pypdfium2")
        out = self.d / "prev"
        run("pdftool.py", "render", self.a, out)
        (out / "page009.png").write_bytes(b"not ours")
        run("pdftool.py", "render", self.a, out, "--pages", "1")
        self.assertEqual(sorted(p.name for p in out.glob("*.png")), ["page001.png", "page009.png"])

    def test_front_matter_typos_and_escaped_pipes_lose_nothing(self):
        md = self.d / "x.md"
        md.write_text("---\niva: 22%\n---\ntesto\n", encoding="utf-8")
        r = run("make_pdf.py", md, self.d / "no.pdf")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("iva", r.stderr)
        _, got = self.markdown("| a | b |\n|---|---|\n| x \\| y | z |\n")
        self.assertIn("x | y", got.pages[0].extract_text())

    def test_many_long_radio_options_stay_on_the_page(self):
        spec = self.d / "r.json"
        spec.write_text(json.dumps({"title": "M", "sections": [{"fields": [{"name": "t", "label": "Turno", "type": "radio",
                        "options": [f"Opzione numero {i} molto lunga" for i in range(8)]}]}]}), encoding="utf-8")
        out = self.d / "r.pdf"
        self.assertEqual(run("make_form.py", spec, out).returncode, 0)
        rects = [a.get_object()["/Rect"] for a in PdfReader(out).pages[0]["/Annots"]]
        self.assertLess(max(float(r[2]) for r in rects), 595)
        if pdfplumber:
            self.assertEqual(run("describe.py", out, "--check").returncode, 0)

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_tables_images_and_flatten_of_a_ticked_box(self):
        from PIL import Image
        from reportlab.platypus import SimpleDocTemplate, Table
        src = self.d / "t.pdf"
        SimpleDocTemplate(str(src)).build([Table([["Voce", "Importo"], ["Licenza", "1.200,00 €"]],
                                                 style=[("GRID", (0, 0), (-1, -1), 1, "black")])])
        r = run("pdftool.py", "tables", src, self.d / "csv")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Licenza;1.200,00 €", (self.d / "csv" / "p1_t1.csv").read_text(encoding="utf-8-sig"))
        scan = self.d / "i.pdf"
        Image.new("RGB", (40, 40), "red").save(scan)
        self.assertEqual(run("pdftool.py", "images", scan, self.d / "img").returncode, 0)
        with Image.open(next((self.d / "img").glob("p1_*"))) as image:
            self.assertEqual(image.size, (40, 40))
        from pypdf import PdfWriter
        from pypdf.generic import NameObject
        w = PdfWriter(clone_from=self.form())
        for annot in w.pages[0]["/Annots"]:
            if annot.get_object().get("/T") == "ok":
                del annot.get_object()[NameObject("/AP")]
        r = run("pdftool.py", "flatten", self.write(w, "noap.pdf"), self.d / "fl.pdf")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("ok", r.stderr)

    def test_merge_and_split_keep_bookmarks_and_attachments(self):
        from pypdf import PdfWriter
        files = []
        for name in ("uno", "due"):
            src = self.d / f"{name}.pdf"
            c = canvas.Canvas(str(src))
            for n in (1, 2):
                c.drawString(72, 700, f"{name} {n}")
                c.bookmarkPage(f"p{n}")
                c.addOutlineEntry(f"{name} {n}", f"p{n}")
                c.showPage()
            c.save()
            w = PdfWriter(clone_from=src)
            w.add_attachment("nota.txt", name.encode())
            files.append(self.write(w, f"{name}-att.pdf"))
        out = self.d / "m.pdf"
        self.assertEqual(run("pdftool.py", "merge", out, *files).returncode, 0)
        got = PdfReader(out)
        self.assertEqual([(o.title, got.get_destination_page_number(o)) for o in got.outline],
                         [("uno 1", 0), ("uno 2", 1), ("due 1", 2), ("due 2", 3)])
        self.assertEqual(sorted(v[0] for v in got.attachments.values()), [b"due", b"uno"])
        self.assertEqual(run("pdftool.py", "split", out, self.d / "s", "--every", 2, "--attachments").returncode, 0)
        part = PdfReader(self.d / "s" / "m_p3-4.pdf")
        self.assertEqual([(o.title, part.get_destination_page_number(o)) for o in part.outline],
                         [("due 1", 0), ("due 2", 1)])
        self.assertEqual(len(part.attachments), 2)

    def md_file(self, text, name="x.md"):
        path = self.d / name
        path.write_text(text, encoding="utf-8")
        return path

    def cli(self, *args, cwd=None, script="pdftool.py"):
        return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True,
                              text=True, encoding="utf-8", cwd=cwd, timeout=60)

    def refused(self, r, word):
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn(word, r.stderr)

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_text_reads_each_page_once(self):
        from unittest import mock

        from pdfplumber.page import Page
        tool = self.tool()
        real, calls = Page.extract_text, []

        def counted(page, *args, **kw):
            calls.append(page.page_number)
            return real(page, *args, **kw)

        with mock.patch.object(Page, "extract_text", counted):
            args = tool.build().parse_args(["text", str(self.a), "--out", str(self.d / "t.txt")])
            args.fn(args)
        self.assertEqual(calls, [1, 2, 3, 4])

    def test_chart_prints_the_decimals_typed(self):
        for kind in ("barre", "linea", "barre-orizzontali"):
            _, got = self.markdown(f"```grafico {kind}\nAlfa: 3,125\nBeta: 0,004\nGamma: 3,10\n```\n")
            text = got.pages[0].extract_text()
            for value in ("3,125", "0,004", "3,10"):
                self.assertIn(value, text, kind)

    def test_negative_horizontal_bar_does_not_cover_its_label(self):
        out = self.d / "neg.pdf"
        md = self.md_file("```grafico barre-orizzontali\nCosti straordinari di ristrutturazione e riorganizzazione della rete commerciale: -500\nRicavi: 20\n```\n")
        r = run("make_pdf.py", md, out)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("describe.py", out, "--check")
        self.assertNotIn("overlapping", r.stdout)
        if pdfplumber:
            with pdfplumber.open(out) as pdf:
                words = {w["text"]: w for w in pdf.pages[0].extract_words()}
            self.assertGreaterEqual(words["-500"]["x0"], words["commerciale"]["x1"])

    def test_front_matter_key_the_type_does_not_print_is_refused(self):
        cases = {"number: 7/2026": "number", "recipient: Ditta X": "recipient",
                 "validity: 30 giorni": "validity", "type: offerta\nsubject: Proroga": "subject",
                 "type: offerta\nsigner: L. Riva": "signer", "type: scheda\ndate: 1 marzo": "date",
                 "type: lettera\nnumber: 4": "number", "type: lettera\nsubject: Proroga\ntitle: Altro": "title",
                 "date: 1 marzo\ndate: 2 marzo": "twice"}
        out = self.d / "no.pdf"
        for head, word in cases.items():
            self.refused(run("make_pdf.py", self.md_file(f"---\n{head}\n---\ntesto\n"), out), word)
            self.assertFalse(out.exists(), head)
        _, got = self.markdown("---\norg: Riva\nauthor: Riva\ndate: 1 marzo\nsubtitle: Note\n---\n# Verbale\ntesto\n")
        for piece in ("Verbale", "Riva", "1 marzo", "Note"):
            self.assertIn(piece, got.pages[0].extract_text())

    def test_blocks_taller_than_a_page_and_crossed_emphasis_do_not_crash(self):
        out = self.d / "no.pdf"
        for body in ("> " + "parola " * 2000, "| a | b |\n|---|---|\n| " + "parola " * 2000 + "| x |",
                     "```grafico barre-orizzontali\n" + "".join(f"Voce {i}: {i}\n" for i in range(35)) + "```"):
            self.refused(run("make_pdf.py", self.md_file(body + "\n"), out), "taller than a page")
            self.assertFalse(out.exists())
        _, got = self.markdown("**a *b** c* e *d **e** f*\n")
        self.assertIn("e d e f", got.pages[0].extract_text())

    def stamp_picture(self, shade, where):
        """A page whose only difference between files is an image inside an annotation or a pattern."""
        from pypdf import PdfWriter
        from pypdf.generic import (ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject,
                                   RectangleObject)

        def stream(data, **keys):
            s = DecodedStreamObject()
            s.set_data(data)
            s.update({NameObject("/" + k): v for k, v in keys.items()})
            return s

        def d(**keys):
            return DictionaryObject({NameObject("/" + k): v for k, v in keys.items()})

        w = PdfWriter(clone_from=self.a)
        image = w._add_object(stream(bytes([shade]), Type=NameObject("/XObject"), Subtype=NameObject("/Image"),
                                     Width=NumberObject(1), Height=NumberObject(1), BitsPerComponent=NumberObject(8),
                                     ColorSpace=NameObject("/DeviceGray")))
        box = RectangleObject([0, 0, 50, 50])
        look = w._add_object(stream(b"q 50 0 0 50 0 0 cm /Im Do Q", Type=NameObject("/XObject"),
                                    Subtype=NameObject("/Form"), BBox=box,
                                    Resources=d(XObject=d(Im=image))))
        page = w.pages[0]
        if where == "annotation":
            annot = w._add_object(d(Type=NameObject("/Annot"), Subtype=NameObject("/Stamp"), Rect=box, AP=d(N=look)))
            page[NameObject("/Annots")] = ArrayObject([annot])
        else:
            pattern = w._add_object(stream(b"q 50 0 0 50 0 0 cm /Im Do Q", Type=NameObject("/Pattern"),
                                           PatternType=NumberObject(1), PaintType=NumberObject(1),
                                           TilingType=NumberObject(1), BBox=box, XStep=NumberObject(50),
                                           YStep=NumberObject(50), Resources=d(XObject=d(Im=image))))
            resources = DictionaryObject(page["/Resources"].get_object())
            resources[NameObject("/Pattern")] = d(P0=pattern)
            page[NameObject("/Resources")] = resources
        return self.write(w, f"{where}{shade}.pdf")

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_diff_looks_inside_annotations_and_patterns(self):
        for where in ("annotation", "pattern"):
            one, two = self.stamp_picture(0, where), self.stamp_picture(200, where)
            r = run("pdftool.py", "diff", one, two)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("NOT COMPARED", r.stdout)
            r = run("pdftool.py", "diff", one, one)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            packed = self.d / f"packed-{where}.pdf"
            self.assertEqual(run("pdftool.py", "rotate", one, packed, "2", 360).returncode, 0)  # only rewritten
            r = run("pdftool.py", "diff", self.a, self.a)
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_fill_refuses_null_and_objects_and_keeps_numbers_as_typed(self):
        form, vals, out = self.form(), self.d / "v.json", self.d / "o.pdf"
        for bad in ("null", '{"a": 1}', "[[1]]", "true", "NaN", '["x"]'):
            vals.write_text('{"citta": %s}' % bad)
            self.refused(run("pdftool.py", "fill", form, out, vals), "citta")
            self.assertFalse(out.exists(), bad)
        vals.write_text('{"citta": 3.10}')
        self.assertEqual(run("pdftool.py", "fill", form, out, vals).returncode, 0)
        self.assertEqual(PdfReader(out).get_fields()["citta"]["/V"], "3.10")
        vals.write_text('{"header": null}')
        self.refused(run("pdftool.py", "stamp", self.a, self.d / "s.pdf", "--texts", vals), "header")
        vals.write_text('[{"x": 10, "y": 10, "text": null}]')
        self.refused(run("pdftool.py", "overlay", self.a, self.d / "ov.pdf", vals), "text")

    def test_libraries_are_checked_by_a_script_not_python_c(self):
        folder = SCRIPTS.parent
        for doc in [folder / "SKILL.md", *(folder / "references").glob("*.md")]:
            self.assertNotIn("python -c", doc.read_text(encoding="utf-8"), doc.name)
        (self.d / "pypdf.py").write_text("open('ran', 'w')\n")  # planted next to the documents
        r = self.cli("--libs", cwd=self.d, script="describe.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("pypdfium2:", r.stdout)
        self.assertFalse((self.d / "ran").exists())

    def looping_form(self):
        from pypdf import PdfWriter
        from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject
        w = PdfWriter(clone_from=self.form())
        widget = w.pages[0]["/Annots"][0]
        parent = w._add_object(DictionaryObject({NameObject("/Kids"): ArrayObject([widget])}))
        parent.get_object()[NameObject("/Parent")] = parent
        widget.get_object()[NameObject("/Parent")] = parent
        for key in ("/T", "/FT", "/V"):
            widget.get_object().pop(NameObject(key), None)
        return self.write(w, "loop.pdf")

    def test_a_looping_parent_chain_stops_with_an_error(self):
        loop, vals = self.looping_form(), self.d / "v.json"
        vals.write_text('{"citta": "x"}')
        for args in (("text", loop), ("diff", loop, loop), ("flatten", loop, self.d / "o.pdf"),
                     ("fill", loop, self.d / "o.pdf", vals), ("rotate", loop, self.d / "o.pdf", "1", "90")):
            self.refused(self.cli(*args), "loops")
        self.refused(self.cli(loop, script="describe.py"), "loops")

    def test_signed_widget_listed_only_on_the_page_is_seen(self):
        from pypdf import PdfWriter
        from pypdf.generic import (ArrayObject, DictionaryObject, NameObject, RectangleObject, TextStringObject)
        w = PdfWriter(clone_from=self.a)
        sig = w._add_object(DictionaryObject({
            NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/Widget"),
            NameObject("/FT"): NameObject("/Sig"), NameObject("/T"): TextStringObject("Firma"),
            NameObject("/Rect"): RectangleObject([0, 0, 10, 10]),
            NameObject("/V"): DictionaryObject({NameObject("/Type"): NameObject("/Sig")})}))
        w.pages[0][NameObject("/Annots")] = ArrayObject([sig])
        signed = self.write(w, "onlyannot.pdf")
        self.refused(run("pdftool.py", "pages", signed, self.d / "o.pdf", "1"), "signature")
        self.assertIn("SIGNED", run("describe.py", signed).stdout)

    def test_indirect_list_options(self):
        from pypdf import PdfWriter
        from pypdf.generic import ArrayObject, NameObject, TextStringObject
        path = self.d / "list.pdf"
        c = canvas.Canvas(str(path))
        c.drawString(72, 780, "Modulo")
        c.acroForm.choice(name="sede", options=[("Roma", "RM"), ("Milano", "MI")], value="RM", x=72, y=700,
                          width=120, height=20)
        c.save()
        w = PdfWriter(clone_from=path)
        widget = w.pages[0]["/Annots"][0].get_object()
        widget[NameObject("/Opt")] = ArrayObject([w._add_object(ArrayObject(
            [w._add_object(TextStringObject(code)), w._add_object(TextStringObject(label))]))
            for code, label in (("RM", "Roma"), ("MI", "Milano"))])
        src, vals, out = self.write(w, "indirect.pdf"), self.d / "v.json", self.d / "o.pdf"
        vals.write_text('{"sede": "Milano"}')
        r = run("pdftool.py", "fill", src, out, vals, "--flatten")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Milano", PdfReader(out).pages[0].extract_text())

    def test_bad_page_range_is_a_message(self):
        self.refused(run("pdftool.py", "pages", self.a, self.d / "o.pdf", "3-"), "bad page range")

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_font_without_a_unicode_map_is_not_readable_text(self):
        from pypdf import PdfWriter
        from pypdf.generic import (ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject,
                                   TextStringObject)

        def d(**keys):
            return DictionaryObject({NameObject("/" + k): v for k, v in keys.items()})

        w = PdfWriter()
        page = w.add_blank_page(300, 300)
        info = d(Registry=TextStringObject("Adobe"), Ordering=TextStringObject("Identity"), Supplement=NumberObject(0))
        child = w._add_object(d(Type=NameObject("/Font"), Subtype=NameObject("/CIDFontType2"),
                                BaseFont=NameObject("/AAAAAA+X"), CIDSystemInfo=info))
        font = w._add_object(d(Type=NameObject("/Font"), Subtype=NameObject("/Type0"),
                               BaseFont=NameObject("/AAAAAA+X"), Encoding=NameObject("/Identity-H"),
                               DescendantFonts=ArrayObject([child])))
        page[NameObject("/Resources")] = d(Font=d(F1=font))
        content = DecodedStreamObject()
        content.set_data(b"BT /F1 12 Tf 20 200 Td <" + b"00240025" * 12 + b"> Tj ET")
        page[NameObject("/Contents")] = w._add_object(content)
        src = self.write(w, "nomap.pdf")
        r = run("pdftool.py", "text", src)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("testo non leggibile", r.stderr)
        r = run("describe.py", src)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("testo non leggibile", r.stdout)
        self.assertNotIn("SCANNED", r.stdout)

    def test_p7m_commands_of_the_reference_give_back_the_signed_bytes(self):
        import base64
        import re
        import shutil
        git = Path(os.environ.get("ProgramFiles", "")) / "Git"
        openssl = next((p for p in (git / "ucrt64/bin/openssl.exe", git / "mingw64/bin/openssl.exe",
                                    git / "usr/bin/openssl.exe") if p.is_file()), None)
        shell = shutil.which("pwsh") or shutil.which("powershell")
        if not (openssl and shell):
            self.skipTest("needs OpenSSL from Git for Windows and PowerShell")
        root = os.environ.get("SystemRoot", r"C:\Windows")
        env = {**os.environ, "PATH": f"{root}\\System32{os.pathsep}{root}"}  # openssl is not on a normal PATH
        original = self.d / "originale.pdf"
        original.write_bytes(self.a.read_bytes() + b"\nriga\nriga\r\n\n")
        for args in (["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=prova usa e getta", "-days", "1",
                      "-keyout", "prova.key", "-out", "prova.crt"],
                     ["smime", "-sign", "-binary", "-nodetach", "-outform", "DER", "-signer", "prova.crt", "-inkey",
                      "prova.key", "-in", original.name, "-out", "fattura.pdf.p7m"]):
            subprocess.run([str(openssl), *args], cwd=self.d, check=True, capture_output=True)
        der = (self.d / "fattura.pdf.p7m").read_bytes()
        text = (SCRIPTS.parent / "references" / "italia.md").read_text(encoding="utf-8")
        blocks = [b for b in re.findall(r"```powershell\n(.*?)```", text.replace("\r", ""), re.S) if "openssl" in b]
        inputs = [der, base64.encodebytes(der)] if len(blocks) == 2 else [der]
        self.assertEqual(len(blocks), 2, "one block for DER, one for base64")
        for block, data in zip(blocks, inputs):
            (self.d / "fattura.pdf.p7m").write_bytes(data)
            r = subprocess.run([shell, "-NoProfile", "-Command", block], cwd=self.d, env=env, capture_output=True,
                               text=True, timeout=60)
            self.assertEqual((self.d / "fattura.pdf").read_bytes(), original.read_bytes(), r.stderr)
            (self.d / "fattura.pdf").unlink()
            (self.d / "fattura.der").unlink(missing_ok=True)
            altered = der.replace(b"Pagina", b"Pagine", 1) if b"Pagina" in der else der.replace(b"riga", b"rigA", 1)
            (self.d / "fattura.pdf.p7m").write_bytes(altered if data == der else base64.encodebytes(altered))
            r = subprocess.run([shell, "-NoProfile", "-Command", block], cwd=self.d, env=env, capture_output=True,
                               text=True, timeout=60)
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse((self.d / "fattura.pdf").exists(), "a failed verification must leave no PDF")
            (self.d / "fattura.der").unlink(missing_ok=True)

    def clean_env(self):
        """A normal Windows: nothing stops the search for programs in the current folder."""
        return {k: v for k, v in os.environ.items() if k.upper() != "NODEFAULTCURRENTDIRECTORYINEXEPATH"}

    def raw_pdf(self, name, objects):
        data, offsets = b"%PDF-1.7\n", []
        for n, obj in enumerate(objects, 1):
            offsets.append(len(data))
            data += b"%d 0 obj\n%s\nendobj\n" % (n, obj if isinstance(obj, bytes) else obj.encode("latin-1"))
        start = len(data)
        data += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
        data += b"".join(b"%010d 00000 n \n" % o for o in offsets)
        data += b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, start)
        path = self.d / name
        path.write_bytes(data)
        return path

    def stream(self, keys, data):
        data = data if isinstance(data, bytes) else data.encode("latin-1")
        return f"<<{keys}/Length {len(data)}>>stream\n".encode() + data + b"\nendstream"

    def raw_form(self, name, fields, extra="", more=()):
        """One page with a line of text; objects 6.. are the widgets, `more` follows them."""
        refs = " ".join(f"{6 + i} 0 R" for i in range(len(fields)))
        font = "<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"
        return self.raw_pdf(name, [
            f"<</Type/Catalog/Pages 2 0 R/AcroForm<</Fields[{refs}]/DR<</Font<</F1 5 0 R>>>>/DA(/F1 10 Tf 0 g){extra}>>>>",
            "<</Type/Pages/Kids[3 0 R]/Count 1>>",
            f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>"
            f"/Annots[{refs}]>>",
            self.stream("", "BT /F1 12 Tf 60 800 Td (Modulo di prova con testo abbastanza lungo) Tj ET"), font,
            *fields, *more])

    def widget(self, name, y, rest, kind="Tx"):
        return f"<</Type/Annot/Subtype/Widget/FT/{kind}/T({name})/Rect[60 {y} 260 {y + 20}]/F 4{rest}>>"

    def jbig2_pdf(self):
        return self.raw_pdf("jb.pdf", [
            "<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
            "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</XObject<</I 5 0 R>>>>>>",
            self.stream("", "q 595 0 0 842 0 0 cm /I Do Q"),
            self.stream("/Type/XObject/Subtype/Image/Width 8/Height 8/ColorSpace/DeviceGray/BitsPerComponent 1"
                        "/Filter/JBIG2Decode", b"\0\0\0\0junkjunk")])

    @unittest.skipUnless(os.name == "nt", "Windows looks in the current folder")
    def test_no_library_starts_a_program_planted_in_the_current_folder(self):
        source, folder = self.jbig2_pdf(), self.d / "cwd"
        folder.mkdir()
        for name in ("jbig2dec", "gs", "gswin64c", "djpeg"):
            (folder / f"{name}.bat").write_text("@echo off\r\necho x> RAN.txt\r\necho jbig2dec 0.19\r\n")
        for args in (("images", source, self.d / "img"), ("compress", source, self.d / "c.pdf")):
            r = subprocess.run([sys.executable, str(SCRIPTS / "pdftool.py"), *map(str, args)], cwd=folder,
                               env=self.clean_env(), capture_output=True, text=True, timeout=60)
            self.assertFalse((folder / "RAN.txt").exists(), args[0])
            self.assertNotIn("Traceback", r.stderr)
        code = (f"import sys, subprocess; sys.argv=[{str(SCRIPTS / 'x.py')!r}]; sys.path.insert(0, {str(SCRIPTS)!r})\n"
                "import pdftool\n"
                "try:\n    subprocess.run(['jbig2dec'])\nexcept PermissionError:\n    print('blocked')\n")
        (self.d / "guard.py").write_text(code, encoding="utf-8")
        r = subprocess.run([sys.executable, str(self.d / "guard.py")], cwd=folder, env=self.clean_env(),
                           capture_output=True, text=True, timeout=60)
        self.assertIn("blocked", r.stdout, r.stderr)

    def formatted_form(self, need):
        look = self.stream("/Type/XObject/Subtype/Form/BBox[0 0 200 20]/Resources<</Font<</F1 5 0 R>>>>",
                           "BT /F1 10 Tf 2 6 Td (22,00%) Tj ET")
        return self.raw_form("fmt.pdf", [
            self.widget("iva", 700, "/V(0.22)/AP<</N 9 0 R>>/AA<</F<</S/JavaScript/JS(x)>>>>"),
            self.widget("Firma", 600, "", kind="Sig"), self.widget("nome", 500, "")],
            "/NeedAppearances true" if need else "", [look])

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_flatten_keeps_what_an_untouched_field_shows(self):
        vals = self.d / "v.json"
        vals.write_text('{"nome": "Rossi"}')
        for need in (False, True):
            src = self.formatted_form(need)
            filled = self.d / f"filled{need}.pdf"
            self.assertEqual(run("pdftool.py", "fill", src, filled, vals).returncode, 0)
            for k, args in enumerate((("flatten", src), ("fill", src, None, vals, "--flatten"), ("flatten", filled))):
                out = self.d / f"{need}{k}.pdf"
                args = [out if x is None else x for x in args]
                r = run("pdftool.py", *args, *([out] if args[0] == "flatten" else []))
                self.assertEqual(r.returncode, 0, r.stderr)
                text = PdfReader(out).pages[0].extract_text()
                self.assertIn("22,00%", text, (need, k))
                self.assertNotIn("0.22", text)

    def test_null_and_stream_values_are_not_printed_as_code(self):
        src = self.raw_form("null.pdf", [self.widget("a", 700, "/V null"), self.widget("b", 660, "/V 10 0 R"),
                                         self.widget("nota", 620, "/V 11 0 R"),
                                         self.widget("Firma", 580, "/V null", kind="Sig")],
                            "/NeedAppearances true", ["null", self.stream("", "Testo salvato come stream")])
        for args in (("text", src), ("fields", src)):
            r = run("pdftool.py", *args)
            self.assertNotIn("NullObject", r.stdout)
            self.assertIn("Testo salvato come stream", r.stdout)
        out = self.d / "o.pdf"
        r = run("pdftool.py", "flatten", src, out)  # the empty signature is not a signature
        self.assertEqual(r.returncode, 0, r.stderr)
        text = PdfReader(out).pages[0].extract_text()
        self.assertIn("Testo salvato come stream", text)
        self.assertNotIn("NullObject", text)
        self.assertNotIn("{}", text)

    def test_null_entries_in_page_resources_are_absent_entries(self):
        src = self.raw_pdf("n.pdf", [
            "<</Type/Catalog/Pages 2 0 R/AcroForm null>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
            "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Annots[null 6 0 R]"
            "/Resources<</Font<</F1 5 0 R>>/XObject null>>>>",
            self.stream("", "BT /F1 12 Tf 60 700 Td (testo di prova abbastanza lungo) Tj ET"),
            "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>", "null"])
        for args in (("text", src), ("diff", src, src), ("flatten", src, self.d / "o.pdf")):
            r = run("pdftool.py", *args)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_p7m_is_recognised_by_content_and_never_rewritten(self):
        inside = self.a.read_bytes()
        cases = {"big.pdf.p7m": b"\x30\x83\x01\x00\x00" + inside, "renamed.pdf": b"\x30\x83\x01\x00\x00" + inside,
                 "ber.pdf": b"\x30\x80\x06\x09" + inside}
        import base64
        cases["pem.pdf"] = (b"-----BEGIN PKCS7-----\n" + base64.encodebytes(b"\x30\x82\x01\x00" + inside)
                            + b"-----END PKCS7-----\n")
        out = self.d / "o.pdf"
        for name, data in cases.items():
            path = self.d / name
            path.write_bytes(data)
            r = run("describe.py", path)
            self.assertIn("p7m (contains a PDF inside)", r.stdout, name)
            for args in (("rotate", path, out, "1", "90"), ("tables", path, self.d / "t"),
                         ("render", path, self.d / "r"), ("text", path)):
                self.refused(run("pdftool.py", *args), "signed envelope")
            self.assertFalse(out.exists())

    def test_missing_or_damaged_inputs_give_a_message(self):
        missing, out = self.d / "none.pdf", self.d / "o.pdf"
        bad = self.md_file("not a pdf at all", "bad.pdf")
        cut = self.d / "cut.pdf"
        cut.write_bytes(self.a.read_bytes()[:300])
        for script, args in (("describe.py", [missing]), ("pdftool.py", ["render", missing, self.d / "r"]),
                             ("pdftool.py", ["text", bad]), ("pdftool.py", ["text", cut]),
                             ("describe.py", [cut]), ("make_pdf.py", [missing, out]),
                             ("make_form.py", [missing, out]), ("pdftool.py", ["overlay", self.a, out, missing])):
            r = run(script, *args)
            self.assertNotEqual(r.returncode, 0, args)
            self.assertNotIn("Traceback", r.stderr, args)
            self.assertTrue(r.stderr.strip() or r.stdout.strip())

    def pages_pdf(self, name, texts, colour="red", box=False):
        from PIL import Image
        image = self.d / f"{colour}.png"
        Image.new("RGB", (20, 20), colour).save(image)
        path = self.d / name
        c = canvas.Canvas(str(path))
        for text in texts:
            c.drawString(72, 750, text)
            c.drawImage(str(image), 72, 400, 50, 50)
            if box:
                c.rect(60, 740, 100, 30, fill=1)
            c.showPage()
        c.save()
        return path

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_diff_reports_drawing_changes_beside_text_changes(self):
        one = self.pages_pdf("v1.pdf", ["Consegna entro 11 giorni"])
        for kwargs, word in (({"colour": "blue"}, "pictures differ"), ({"box": True}, "line drawings differ")):
            r = run("pdftool.py", "diff", one, self.pages_pdf(f"{word[:4]}.pdf", ["Consegna entro 12 giorni"], **kwargs))
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertIn("NOT COMPARED", r.stdout)
            self.assertIn(word, r.stdout)

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_diff_aligns_an_added_or_removed_page(self):
        texts = [f"Capitolo {i} del contratto" for i in range(1, 6)]
        one, two = self.pages_pdf("a5.pdf", texts), self.pages_pdf("a6.pdf", ["Premessa nuova", *texts])
        r = run("pdftool.py", "diff", one, two)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("B p1: added", r.stdout)
        self.assertNotIn("-Capitolo", r.stdout)
        r = run("pdftool.py", "diff", two, one)
        self.assertIn("A p1: removed", r.stdout)
        self.assertNotIn("+Capitolo", r.stdout)

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_scans_with_long_stamps_or_margins_are_reported(self):
        from PIL import Image
        image = self.d / "s.png"
        Image.new("RGB", (60, 80), "gray").save(image)
        line = "Protocollo n. 1234 del 27/12/2026 - Comune di Prova - Ufficio Contratti e Appalti - firmato "
        for name, box, rows in (("long", (0, 0, 595, 842), 2), ("margin", (40, 40, 515, 740), 1)):
            path = self.d / f"{name}.pdf"
            c = canvas.Canvas(str(path), pagesize=(595, 842))
            c.drawImage(str(image), *box)
            c.setFont("Helvetica", 6)
            for n in range(rows):
                c.drawString(30, 825 - 9 * n, line * 2)
            c.save()
            self.assertEqual(run("pdftool.py", "text", path).returncode, 2, name)
            self.assertIn("pages without text layer: [1]", run("describe.py", path).stdout)
        path = self.d / "background.pdf"  # text all over a background picture is a normal page
        c = canvas.Canvas(str(path), pagesize=(595, 842))
        c.drawImage(str(image), 0, 0, 595, 842)
        for y in range(780, 100, -40):
            c.drawString(60, y, "Riga del contratto stampata sopra lo sfondo")
        c.save()
        self.assertEqual(run("pdftool.py", "text", path).returncode, 0)

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_crowded_charts_keep_labels_apart(self):
        months = "Gennaio Febbraio Marzo Aprile Maggio Giugno Luglio Agosto Settembre Ottobre Novembre Dicembre".split()
        for kind in ("barre", "linea"):
            rows = "".join(f"{m} 2026: {12000 + i},50\n" for i, m in enumerate(months))
            out = self.d / f"{kind}.pdf"
            self.assertEqual(run("make_pdf.py", self.md_file(f"```grafico {kind}\n{rows}```\n"), out).returncode, 0)
            with pdfplumber.open(out) as pdf:
                words = pdf.pages[0].extract_words()
            self.assertIn("12.011,50", PdfReader(out).pages[0].extract_text(), kind)  # pdfplumber mirrors turned text
            hits = [(a["text"], b["text"]) for i, a in enumerate(words) for b in words[i + 1:]
                    if min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]) > 1
                    and min(a["bottom"], b["bottom"]) - max(a["top"], b["top"]) > 1]
            self.assertEqual(hits, [], kind)
        out = self.d / "neg.pdf"
        run("make_pdf.py", self.md_file("```grafico barre\nRicavi Nord: -1250000\nRicavi Sud: -10\n```\n"), out)
        with pdfplumber.open(out) as pdf:
            words = {w["text"]: w for w in pdf.pages[0].extract_words()}
        self.assertLessEqual(words["-10"]["bottom"], words["Sud"]["top"] + 1)

    def test_chart_units_and_unknown_kind(self):
        _, got = self.markdown("```grafico barre\nQuota A: 12,5%\nCosto: 7.800,00 €\nAltro: € 3\n```\n")
        text = got.pages[0].extract_text()
        for piece in ("12,5%", "7.800,00 €", "€ 3"):
            self.assertIn(piece, text)
        out = self.d / "no.pdf"
        self.refused(run("make_pdf.py", self.md_file("```grafico torta\na: 1\n```\n"), out), "torta")
        self.assertFalse(out.exists())

    def test_front_matter_capitals_comments_and_new_keys(self):
        _, got = self.markdown("---\nType: offerta\n# nota interna\nOrg: Aurora\nAuthor: Giulia Ferri\n"
                               "address: Via Roma 1; Milano\n---\n# Offerta\ntesto\n")
        cover = got.pages[0].extract_text()
        for piece in ("Aurora", "Giulia Ferri", "Via Roma 1"):
            self.assertIn(piece, cover)
        self.assertNotIn("nota interna", cover)
        self.assertNotIn("Type:", cover)
        _, got = self.markdown("---\ntype: documento\norg: ACME\nauthor: Rossi\n---\n# Verbale\nTesto\n")
        self.assertIn("Rossi", got.pages[0].extract_text())
        out = self.d / "no.pdf"
        self.refused(run("make_pdf.py", self.md_file("---\ntype: offerta\nuna riga libera\n---\nx\n"), out),
                     "key: value")

    def test_no_blank_pages_and_a_long_cover_stays_on_the_page(self):
        _, got = self.markdown("---\ntype: lettera\norg: A\nsubject: S\nsigner: B\n---\nUno.\n\n---\n\nAllegato.\n")
        self.assertEqual(len(got.pages), 2)
        self.assertIn("Allegato", got.pages[1].extract_text())
        _, got = self.markdown("---\n\nUno.\n\n---\n\n---\n\nDue.\n\n---\n")
        self.assertEqual(len(got.pages), 2)
        rows = "; ".join(f"riga indirizzo {i}" for i in range(24))
        _, got = self.markdown(f"---\ntype: offerta\norg: A\nrecipient: {rows}\ndate: 3 marzo 2031\n"
                               "validity: 45 giorni\n---\n# Offerta\ntesto\n")
        self.assertIn("45 giorni", got.pages[0].extract_text())
        if pdfplumber:
            self.assertEqual(run("describe.py", self.d / "x.pdf", "--check").returncode, 0)

    def test_overlay_and_form_specs_refuse_what_they_would_ignore(self):
        spec, out = self.d / "s.json", self.d / "o.pdf"
        for box, word in (('{"x":10,"y":10,"testo":"a"}', "testo"), ('{"x":10,"y":10,"check":"false"}', "check"),
                          ('{"x":10,"y":10,"text":"a","page":"uno"}', "page")):
            spec.write_text(f"[{box}]")
            self.refused(run("pdftool.py", "overlay", self.a, out, spec), word)
            self.assertFalse(out.exists())
        spec.write_text('[{"x":10,"y":10,"text":"a","page":"1"}]')
        self.assertEqual(run("pdftool.py", "overlay", self.a, out, spec).returncode, 0)
        spec.write_text(json.dumps({"sections": [{"fields": [{"name": "a", "label": "A", "requried": True}]}]}))
        self.refused(run("make_form.py", spec, self.d / "f.pdf"), "requried")

    @unittest.skipIf(pdfplumber is None, "pip install pdfplumber")
    def test_xfa_text_is_readable_and_guessed_letters_are_flagged(self):
        src = self.raw_form("xfa.pdf", [self.widget("a", 700, "/V(x)")], "/XFA(<xdp/>)")
        r = run("pdftool.py", "text", src)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("[field a] = x", r.stdout)
        three = self.raw_pdf("t3.pdf", [
            "<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
            "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            self.stream("", "BT /F1 12 Tf 60 700 Td (ABABABABABABABABABABABAB) Tj ET"),
            "<</Type/Font/Subtype/Type3/FontBBox[0 0 750 750]/FontMatrix[0.001 0 0 0.001 0 0]/CharProcs<</g1 6 0 R"
            "/g2 6 0 R>>/Encoding<</Type/Encoding/Differences[65/g1/g2]>>/FirstChar 65/LastChar 66/Widths[1000 1000]"
            "/Resources<<>>>>", self.stream("", "1000 0 0 0 750 750 d1 0 0 750 750 re f")])
        r = run("pdftool.py", "text", three)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("testo non leggibile", r.stderr)

    def test_fields_resolves_indirect_options_and_stops_on_loops(self):
        src = self.raw_form("opt.pdf", [self.widget("prov", 700, "/Opt[7 0 R]", kind="Ch")], more=["[(MI) (Milano)]"])
        r = run("pdftool.py", "fields", src)
        self.assertIn("Milano", r.stdout, r.stderr)
        self.assertNotIn("IndirectObject", r.stdout)
        self.refused(self.cli("fields", self.looping_form()), "loops")

    def test_tables_never_drops_rows_of_a_table_without_vertical_lines(self):
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Table
        from reportlab.lib.styles import getSampleStyleSheet
        text = Paragraph("Fattura del 3 marzo 2027, totale 1.220,00 euro.", getSampleStyleSheet()["Normal"])
        rows = [["Voce", "Q", "Importo"], ["Licenze", "12", "2.340,50"], ["Palmari", "14", "12.460,00"]]
        for name, style, code in (  # header fill and horizontal rules, as Word and Excel export them
                ("rules", [("BACKGROUND", (0, 0), (-1, 0), "grey"), ("LINEBELOW", (0, 0), (-1, -1), .5, "black")], 2),
                ("grid", [("GRID", (0, 0), (-1, -1), .5, "black")], 0)):
            src = self.d / f"{name}.pdf"
            SimpleDocTemplate(str(src)).build([text, Table(rows, style=style), text])
            r = run("pdftool.py", "tables", src, self.d / name)
            self.assertEqual(r.returncode, code, r.stderr)
            if code:
                self.assertIn("pages [1]", r.stderr)

    def test_tables_names_the_rows_it_leaves_out(self):
        from reportlab.platypus import SimpleDocTemplate, Spacer, Table
        grid = Table([["Voce", "Q"], ["Licenze", "12"]], style=[("GRID", (0, 0), (-1, -1), .5, "black")])
        plain = Table([["Penale", "In caso di ritardo"], ["Recesso", "Con preavviso scritto"]], colWidths=[150, 200])
        for name, parts, said in (("both", [grid, Spacer(1, 40), plain], "2 rows set in columns are NOT in the files"),
                                  ("only", [grid], "No other rows set in columns")):
            src = self.d / f"{name}.pdf"
            SimpleDocTemplate(str(src)).build(parts)
            r = run("pdftool.py", "tables", src, self.d / name)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(said, r.stdout)

    def test_a_scan_under_many_stamped_lines_is_reported(self):
        from PIL import Image
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen.canvas import Canvas
        src = self.d / "stamped.pdf"
        c = Canvas(str(src))
        c.drawImage(ImageReader(Image.new("RGB", (300, 420), (240, 240, 235))), 0, 0, 595, 842)
        for k in range(6):
            c.drawString(40, 810 - 14 * k, "Protocollo generale n. 00123 del 3 marzo 2027, ufficio contratti e appalti, copia agli atti")
        c.save()
        self.assertEqual(run("pdftool.py", "text", src).returncode, 2)

    def test_flatten_redraws_a_stale_drawing_when_viewers_would(self):
        old = self.stream("/Type/XObject/Subtype/Form/BBox[0 0 150 20]/Resources<</Font<</F1 5 0 R>>>>",
                          "BT /F1 10 Tf 2 5 Td (Vecchio) Tj ET")
        src = self.raw_form("old.pdf", [self.widget("a", 700, "/V(Nuovo)/AP<</N 7 0 R>>")],
                            "/NeedAppearances true", more=[old])
        out = self.d / "old-flat.pdf"
        r = run("pdftool.py", "flatten", src, out)
        self.assertEqual(r.returncode, 0, r.stderr)
        shown = PdfReader(out).pages[0].extract_text()
        self.assertIn("Nuovo", shown)
        self.assertNotIn("Vecchio", shown)

    def test_a_few_words_around_a_scanned_picture_do_not_hide_it(self):
        from PIL import Image
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas
        picture = ImageReader(Image.new("RGB", (100, 140), "grey"))
        stamp = "Protocollo n. 0001234/2026 del 27/12/2026 - Comune di Prova - firmato digitalmente da Mario Rossi"
        src = self.d / "scan.pdf"
        c = canvas.Canvas(str(src), pagesize=(595, 842))
        c.drawImage(picture, 0, 0, 595, 842)
        c.setFont("Helvetica", 8)
        for y in (828, 400, 15):
            c.drawString(30, y, stamp if y == 828 else "COPIA CONFORME")
        c.rotate(90)
        c.drawString(60, -585, stamp)
        c.save()
        r = run("pdftool.py", "text", src)
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_flatten_draws_an_empty_box_and_reports_a_different_one(self):
        keys = "/Type/XObject/Subtype/Form/BBox[0 0 150 20]/Resources<</Font<</F1 5 0 R>>>>"
        src = self.raw_form("empty.pdf", [self.widget("a", 700, "/V(Rossi Mario)/AP<</N 8 0 R>>"),
                                          self.widget("b", 660, "/V(Nuovo)/AP<</N 9 0 R>>")],
                            more=[self.stream(keys, "/Tx BMC EMC"),
                                  self.stream(keys, "BT /F1 10 Tf 2 5 Td (Vecchio) Tj ET")])
        out = self.d / "empty-flat.pdf"
        r = run("pdftool.py", "flatten", src, out)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("field 'b'", r.stderr)
        self.assertIn("Rossi Mario", PdfReader(out).pages[0].extract_text())

    def test_long_charts_stay_on_full_pages_and_diff_groups_repeated_reasons(self):
        rows = "".join(f"{i}: {900 + i},50\n" for i in range(1, 32))
        out = self.d / "g.pdf"
        r = run("make_pdf.py", self.md_file(f"# Giorni\n\n```grafico barre\nTitolo: V\n{rows}```\n"), out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(PdfReader(out).pages), 1)
        from PIL import Image
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas
        files = []
        for alpha in (40, 200):  # same colours, different soft mask
            files.append(self.d / f"m{alpha}.pdf")
            c = canvas.Canvas(str(files[-1]))
            for _ in range(2):
                c.drawString(60, 800, "testo uguale sulle due pagine")
                c.drawImage(ImageReader(Image.new("RGBA", (20, 20), (200, 0, 0, alpha))), 60, 600, mask="auto")
                c.showPage()
            c.save()
        r = run("pdftool.py", "diff", *files)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("NOT COMPARED, pages 1, 2: masks or fill patterns differ", r.stdout)


if __name__ == "__main__":
    unittest.main()

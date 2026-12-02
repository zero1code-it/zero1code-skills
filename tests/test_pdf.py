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

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "zero1code-pdf" / "scripts"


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


if __name__ == "__main__":
    unittest.main()

# Italian cases: signatures, PEC, invoices

## Digitally signed PDF (PAdES)

A PAdES signature is embedded in the PDF and covers the bytes of the file. Any rewrite (including a "harmless" save
with different compression, adding a page number, flattening a form) invalidates it. Rules:

1. `describe.py` prints `DIGITALLY SIGNED`; `pdftool.py` refuses every writing command on that file.
2. Reading is safe: `text`, `tables`, `images`, `diff`, `fields` do not alter the file.
3. If a modified copy is needed, use `--allow-break-signature`, save under a name that says so
   (`contratto_senza_firma.pdf`), tell the user the copy has no valid signature and that the signed original must be
   kept and archived as the legal document.
4. Do not "remove the signature" to make a file editable unless the user asks for an unsigned copy knowingly.
5. Validating a signature (certificate chain, revocation, timestamp) is out of scope here: point the user to the
   viewer (Adobe Acrobat, or a qualified validation service such as the one of the signature provider).
6. A visible signature stamp (an image) is not a digital signature: `describe.py` looks for real signature fields. If
   it finds none, the PDF can be edited, but tell the user a drawn signature has no legal value.

## `.p7m` (CAdES)

A `.p7m` is a CMS/PKCS#7 signed envelope that **contains** the original file (often `nome.pdf.p7m`). It is a binary
(DER, starts with bytes `30 82` or `30 80`) or base64 text (starts with `MII...`). It is not a PDF: PDF readers cannot
open it and pypdf fails on it. `describe.py` recognises it by extension and bytes and tells whether a `%PDF-` is inside.

- Do not rename `.p7m` to `.pdf`: it does not work and it hides what the file is.
- Extracting the content (to read or process the PDF) is a separate action: **ask the user first**. The `.p7m` is the
  legally valid file and must be kept untouched; the extracted PDF is a convenience copy.
- With the user's ok, and OpenSSL available (Git for Windows ships it):

  ```powershell
  openssl smime -verify -inform DER -in fattura.pdf.p7m -noverify -out fattura.pdf    # DER
  openssl smime -verify -inform PEM -in fattura.pdf.p7m -noverify -out fattura.pdf    # base64 text
  ```

  `-noverify` skips the certificate-chain check: it extracts only, it does **not** validate the signature. Say it
  explicitly. Use a signature-validation tool (e.g. the provider's) when validity matters. Do not use a random online
  converter for confidential documents.
- Nested envelopes (`.pdf.p7m.p7m`) exist: repeat the step for each layer, after asking.

## PEC and electronic invoices

- A PEC delivers `postacert.eml` (the original message with its attachments), `daticert.xml` (certified metadata:
  sender, recipients, date, message ID: **XML, not a PDF**) and sometimes `smime.p7s` (the provider's signature on the
  envelope). The attachment you want is inside `postacert.eml`: extract it with Python's `email` module
  (`email.message_from_binary_file(f, policy=email.policy.default)` then `msg.iter_attachments()`), then `describe.py`
  each attachment.
- A FatturaPA (SDI) is **XML** (`.xml`, `.xml.p7m` if signed). A PDF with the same name is a courtesy copy for human
  reading and is not the tax document: if the numbers matter (amounts, VAT, tax IDs), read the XML, and say which
  source you used.
- Receipts from SDI (`RC`, `NS`, `MC`, `NE`) are XML too.

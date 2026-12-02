# Process Table Locator

Turn a cell in a ruled, text-based PDF table into a replayable citation. The
citation contains the input PDF hash, parser versions, the exact page and grid
position, a bounding box, and the extracted spelling. A verifier can check
that the **same parser reads the same cell from the same file** without a model
or network connection. No source filename or local path is written to JSON.

## Try it

Python 3.10+.

```sh
python -m pip install -r requirements.txt
python make_fixture.py
python locator.py inspect process-fixture.pdf
python locator.py cite process-fixture.pdf --page 2 --table 1 --row 2 --column 3 > citation.json
python locator.py verify process-fixture.pdf citation.json
python -m unittest -v
```

The included PDF generator creates a **fictional** three-page manual. Page 2,
table 1, row 2, column 3 reads `3.00`; page 3 contains another cell at the
same table/row/column with `4.00`. Locator can cite both. It does not choose
which is authoritative. Compare with the separate revision policy before even
considering an operating decision. Never use the demo values on equipment.

- `inspect`: emits a `process-table-evidence/v1` JSON tree. Page states distinguish
  `no_text_layer`, `no_supported_table` and `located`. Cells can be `text`,
  `blank` or `missing_or_spanning`; absence is not a value.
- `cite`: emits `process-table-citation/v1` JSON only for a readable cell.
- `verify`: fails on a different PDF hash, different recorded parser versions,
  duplicate JSON keys, or changed coordinates or text. Successful
  verification says nothing about who made the PDF or whether its contents
  are correct. Exit 0 means the command succeeded, exit 2 means it did not.

All indices start at 1, including header rows. Tables are sorted top-to-bottom,
then left-to-right. Bounding boxes are `[x0, top, x1, bottom]` in PDF points in
pdfplumber's page coordinate space, measured downward from the top. The
extracted text is preserved as returned by the parser; it is not OCR or a
claim about every original glyph. In particular, it does not normalize
case, decimal zeros, or units.

## What this adds over extracting table text

Plain text leaves a reviewer to guess which of the conflicting values they
are seeing. This tool stores the live cell's geometry and byte identity, then
replays that citation rather than trusting a hand-filled page label. It is a
small verification layer on [pdfplumber](https://github.com/jsvine/pdfplumber),
not a claim of better table detection. Both projects use the MIT License,
and no dependency code or PDF fixtures from third parties are bundled.
ReportLab is used only to generate the original demo and tests.

This is for text PDFs with visible ruling lines. It does not reconstruct merged
cells, rotated layouts, scanned pages, or borderless tables. Detection on a
different PDF may miss or misidentify a grid; confirm the bounding box against
the source. Limits (16 MiB, 100 pages, 30,000 returned cell positions, 64 KiB
citation) are not a sandbox. Scan only authorized, trusted documents in a
stable local folder. Outputs may contain private cell text and should not
be shared by default.

MIT · walker512

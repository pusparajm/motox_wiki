# Service Manual PDF Reference Refinement Guide

This guide explains how to compare a published MotoX Wiki service manual with
its source PDF and refine the reader safely. It is written for future agents
and editors working in `motox_wiki`, with the source PDFs kept in:

```text
/run/media/sunny/E/manuals/Service Manuals/
```

Source PDFs are the reference of record. The wiki package
(`manuals/<manual-id>/`) is a derived, reader-friendly HTML edition. Never
edit or move the source PDFs.

---

## 1. What "good enough" means

A manual page should match the PDF in substance and reading flow:

1. **Reading order** — headings, paragraphs, lists, figures, tables and
   callouts should appear in the same order a person reads the PDF page.
   Two-column pages must be read down the left column and then down the right
   column, not interleaved line by line.
2. **Formatting** — headings must stand out at the right hierarchy level;
   procedure steps and bullet lists must be real lists; notes, warnings,
   cautions and torque specifications must be callout blocks; tables must stay
   tabular; figures must keep their source captions and page references.
3. **Spelling** — OCR errors in ordinary prose should be corrected. Do not
   "correct" part numbers, model codes, DTCs, torque figures, units, fluid
   capacities, torque sequences or procedure order. If a word is uncertain,
   leave it and flag it for source-PDF review.
4. **Placement** — figures and tables should sit next to the procedure or
   paragraph they illustrate. Figure captions should use the PDF's printed
   page label (for example `4-10`, `2-1`) or a PDF page reference when the page
   has no printed number. Images must not move to a different section/page.
5. **Page furniture** — repeated running headers/footers (for example
   `1-4 GENERAL INFORMATION`, `GENERAL INFORMATION 1.5`) must not appear as
   body paragraphs.

Non-negotiables for every edit:

- preserve section `id` anchors, chapter order and `.source-page` badges;
- preserve all numeric values, technical codes, warnings, procedure step
  order, tables, figures and figure captions;
- never invent missing text or translate technical wording;
- keep `content.html`, `manual.json`, `assets/figures/` and the generated
  `index.html` consistent;
- leave original PDFs untouched.

---

## 2. Finding the source PDF for a manual

The wiki's `manual.json` stores the source filename in `source`. The canonical
list of source PDF paths is in the document digitizer mapping:

```text
/home/sunny/motox/document_digitizer/scripts/wiki_model_map.csv
/home/sunny/motox/document_digitizer/scripts/wiki_mapping_review.csv
/home/sunny/motox/document_digitizer/scripts/wiki_jobs.sqlite3   (published jobs)
```

The mapping CSVs contain `manual_id`, `source_pdf` (absolute path), and
`source_path`. Older rows may have an empty `manual_id`; match by
`source_pdf` basename or by the manual's `source` field against the PDF
folder index. The cleaner/refiner script also scans
`/run/media/sunny/E/manuals/Service Manuals/` by basename and falls back to
`/home/sunny/motox/document_digitizer/input/`.

Some manuals use a generated filename (`<manual-id>.pdf`) that does not exist
under that exact name in the saved folder; resolve these with fuzzy basename /
manufacturer / title matching and record gaps rather than guessing.

The E: drive is slow for random PDF seeks. For manual-by-manual work, copy the
one PDF into a local work directory first (the refiner does this by default):
`cp "/run/media/sunny/E/manuals/Service Manuals/.../file.pdf" /tmp/opencode/...`.
Do not parallel-copy the whole 13 GB library during routine work.

---

## 3. How the wiki HTML is produced and where it goes wrong

```text
source PDF
  -> document_digitizer/docforge (PyMuPDF text/fonts + Tesseract fallback,
     OpenCV figures, table detection, structure)
  -> docforge book HTML
  -> scripts/standardize-manuals.py (21-chapter template + stable section IDs)
  -> scripts/clean-service-manuals.py (deterministic HTML cleanup)
  -> scripts/build-service-manuals.py (static reader pages)
```

Known failure modes to check first when a page looks wrong:

| Symptom | Where it comes from | Fix |
|---|---|---|
| Left/right columns interleaved | docforge `_assign_figures()` y-sorted all text/figure blocks across both columns; `_block_order()` fallback compared `x0` instead of block centre | fixed in `docforge/extract.py`; rebuild affected pages/manual with the refiner |
| Figures/text in wrong order on a page | same column-order bug; figure blocks sorted only by top edge | fixed order: two-text-column pages use column order; single main column with margin figures uses vertical order |
| Running header/footer in body (`1-4 GENERAL INFORMATION`) | OCR pages did not recompute `header_info()` after Tesseract fallback | fixed in `docforge/extract.py`; cleanup also drops matched page-furniture paragraphs |
| OCR errors high on scanned pages | old `ocr_dpi=300` made Tesseract misread glyphs on some scans; `clean.py` deleted short lines such as `ING` / `W` | `ocr_dpi` defaults to 140; short-line deletion relaxed; re-run extraction for bad manuals |
| Mixed English/Italian paragraphs | original scanned two-column extraction + heuristic bigram deinterleaving | rebuild from PDF with the refiner; do not trust bigram guesswork for two-language manuals |
| Missing/short heading (`PRECAUTIONS FOR SERVIC-`) | upstream OCR lost the continuation line | page extraction + heading completion (`SERVIC- -> SERVICING`) and cleanup heading promotion |
| Garbled section titles in TOC (`Las Wihs`, `Fofsbm*Ogpsnbujpo`, `\) Siphon Hose`, `© (18) 2") Injectors`) | old OCR / a broken PDF font map became permanent section titles | refiner decodes legacy code-31 font titles, updates titles from clean PDF headings, cleans obvious title debris, or use a curated title override for a heavily garbled scanned manual; keep section IDs |
| Scanned specification tables flattened into paragraphs | scanned PDFs have no text layer, so PyMuPDF table detection finds nothing | `docforge.extract` now runs OpenCV ruled-grid detection on OCR pages (`extract_ocr_tables`), maps Tesseract word boxes into cells, emits real `<table class="doc-table">` HTML with row/column spans, and removes those OCR lines from body text |
| OCR/TSV silently returns zero lines on scanned manuals | Tesseract TSV contains literal `"` from OCR text; Python's default CSV quoting swallowed the rest of the rows. Also the bundled `.tessdata` has no `configs/tsv`, so `--psm 3 tsv` emits plain text with no coordinates | parse TSV with `csv.QUOTE_NONE`; call Tesseract with `-c tessedit_create_tsv=1` instead of the `tsv` config name; point `TESSDATA_PREFIX` at the bundled language data when needed |
| Italian/English scans produce mixed-language garbage or missing columns | Tesseract default `eng` cannot read Italian; two-column bilingual pages get interleaved lines, and offset scans make `page_width/2` miss the gutter | run the refiner with `--ocr-language ita+eng` (or the manual's language pair) at 300 DPI; detect the real gutter from a word-box x-projection (zero-coverage band), split OCR lines at the gutter, and keep left/right pieces in separate blocks. Tesseract paragraphs that mix columns with inner column gaps (procedure tables/diagram grids) are kept row-by-row |
| Page text truncated when a left-column figure overlaps the right text column | `extract_page` dropped any OCR line with >=45% inside a figure box; a short line crossing a left figure's x-range counted as inside | require 78% of the line box to be inside a figure (plus the existing 2pt padding) before dropping it |
| Diagrams become spurious page figures / TOC text counted as figures | OCR text boxes can look like frame lines; dense text blocks were misclassified as figures | mask OCR line boxes before OpenCV line morphology, reject grids/dense-text frames from figure detection, require a real multi-cell table grid, and tighten fallback minimum figure sizes |
| Bilingual two-column pages after OCR still alternate Italian/English or read right column first | `_detect_column_boundary` picked the widest centre gap, which could be scan noise/side labels beside the columns, or a figure spanning the gutter polluted the clusters | detect the word-box x-projection gutter with balanced left/right line counts; only use narrow item boxes (exclude wide figures/tiny noise) for block ordering; keep one split per line at the gutter |
| Ruled table rows on pages that also contain body prose lose column order | table-page flag disabled gutter splitting for the whole page | detect y-regions of horizontal rules, treat only lines inside those regions as row lines, and still split bilingual prose above/below the table; expand the region upward to include a table title/header |
| OCR headings missing or noisy | Tesseract reports point sizes relative to scan DPI, so absolute size thresholds miss headings; all-caps diagram/TOC labels get promoted by mistake | `extract.py` marks short all-caps lines larger than the page's median body size as OCR headings, skipping TOC/diagram/table fragments; cleanup demotes remaining junk headings and preserves chapter TOC entries |
| Broken line-end words around figures (`ele-` … figure … `ment`) | OCR/column layout splits a word across an illustration that sits in the text flow | cleanup merges hyphenated fragments across figures when the joined word is in the dictionary; keeps the figure in place |
| TOC entries deleted as page furniture (`MODEL IDENTIFICATION 1-3`) | broad regex treated any uppercase title + page number as a running header | cleanup only drops a header-like line when its title words match the current chapter heading (`is_page_furniture_for_chapter`) |
| OCR unit/spelling errors in table cells (`Ibf-ft`, `N'm`, `Ibs`, `PGM-Fl`) | cleanup skipped everything inside `<figure>` including `table-figure` tables | safe unit/spelling patterns now apply inside table cells; preservation validation allows text-equivalent corrections while still checking table structure, numeric tokens and technical codes |
| Strange text like `Fofsbm*Ogpsnbujpo` / `\x01` / `*UFN` | some HTML-exported PDFs use a 1-byte font map where every character is ASCII-31 (space becomes `0x01`, `General` becomes `(FOFSBM`) | `docforge.extract` detects the control-character ratio and decodes the text layer by shifting bytes `1..95` up by 31 (`decode_shifted_text`), preserving exact fonts/bboxes/tables instead of re-OCR; `force_ocr` remains available for genuinely bad scans |
| Tables stay in a foreign/garbled encoding | table extraction used `tab.extract()` raw while lines were decoded / or tables were extracted from a corrupt text layer | table cells are decoded with the same `decode_shifted_text`; `force_ocr` skips raw-text table extraction and lets OCR lines reconstruct the content |
| Procedure step numbers reset after a NOTE/figure | Tesseract makes each list line its own block; OCR list markers were stripped and separate `<ol>` blocks restarted at 1 | docforge preserves the original number as `<li value="N">`; grouped/separate ordered lists keep their printed step numbers |
| Two sections share one page and content goes to the wrong section | old text may be too garbled to score; page-start bonus or greedy scoring can put all elements in one section | refiner scores headings against decoded legacy titles, ignores unusable legacy-body token bags, and tie-breaks shared-page partitions to the latest split so a heading starts the next section |
| Missing `ING` / short heading fragment | `clean.py` deleted short paragraph lines (`<5` chars) and heading cleanup dropped `Table of Contents` headings | short text lines with letters are retained; `Table of Contents` headings are kept so title alignment works |
| Figure/table caption page is wrong (`1-1` on a `2-1` page) | old caption generator used wiki chapter numbering instead of PDF printed page header | refiner reads `printed_page` from the PDF page header; captions use that label (falling back to page count) |
| Broken list/step numbers | line-per-paragraph OCR or inline numbering (`1. ... 2. ...`) | refiner rebuilds lists; cleanup groups `<ul class="steps">` / `<ol class="steps">`; do not reorder steps |
| Missing or mismatched images | figure crop coordinates from original OCR/frame detection | refiner re-crops figures from the PDF and converts to `assets/figures/*.webp`; compare the figure asset and its PDF page |

When changing extraction/cleanup code, fix the root cause in `document_digitizer`
as well as applying the refiner to existing packages. Do not paper over a
systemic bug only in one manual.

---

## 4. PDF reference refinement tool

`scripts/refine-service-manuals-from-pdf.py` rebuilds section bodies from the
source PDF while preserving the wiki package contract.

### Requirements

Run it with the document digitizer virtual environment (it has PyMuPDF,
OpenCV, Pillow and bs4):

```bash
cd /home/sunny/motox/motox_wiki
/home/sunny/motox/document_digitizer/.venv/bin/python \
  scripts/refine-service-manuals-from-pdf.py --help
```

It imports `docforge` from `/home/sunny/motox/document_digitizer`. Keep the
docforge fixes in that checkout (column ordering, OCR DPI, page furniture).

### Safe workflow (one manual first)

```bash
# 1. Dry-run: extracts/caches the PDF, rebuilds HTML in memory, validates
#    the cleanup pass, and reports numeric differences. Writes nothing.
/home/sunny/motox/document_digitizer/.venv/bin/python \
  scripts/refine-service-manuals-from-pdf.py \
  --manual suzuki-rmz450-2005-2007-2f7f9459-service \
  --work-root /tmp/opencode/pdf_refine \
  --workers 4 --resume \
  --report /tmp/opencode/rmz_refine_report.json

# 2. Review the report, compare key pages with the PDF, then apply:
/home/sunny/motox/document_digitizer/.venv/bin/python \
  scripts/refine-service-manuals-from-pdf.py \
  --manual suzuki-rmz450-2005-2007-2f7f9459-service \
  --work-root /tmp/opencode/pdf_refine --workers 4 --resume --apply

# 3. Regenerate that manual's reader page (and metadata/search if changed):
python3 scripts/build-service-manuals.py

# 4. Run the regression tests:
python3 scripts/test-clean-service-manuals.py -q
python3 scripts/test-build-service-manuals.py -q
```

What the refiner does per manual:

1. Resolves the PDF via mapping CSVs / saved-folder basename.
2. Copies the PDF to a local work cache (unless `--no-copy`) and extracts
   pages with `docforge.pipeline.extract_pdf` (resumable per-page cache under
   `<work-root>/<manual-id>/pages/`). OCR DPI defaults to 140 and figures are
   rendered at 150 DPI.
3. Assigns every extracted page element to the existing section that names
   that page in `manual.json` `sourcePages`. Pages shared by several sections
   are partitioned by text/title alignment.
4. Consumes the leading heading that matches the section title; repairs
   obviously garbled section titles from the clean PDF heading while keeping
   the section `id`; updates `manual.json` and `quickReference` titles.
5. Rebuilds elements as semantic HTML:
   - headings -> `<h3>`;
   - paragraphs -> `<p>`;
   - lists -> `<ul class="steps">` / `<ol class="steps">`;
   - warnings/cautions/notes -> `<div class="callout ...">`;
   - OCR ruled-grid tables -> `<figure class="table-figure">` with table + caption
    (OpenCV line detection + Tesseract word boxes);
   - figures -> `<figure class="doc-figure">` with cropped webp image +
     caption using the PDF printed page label.
6. Runs `clean-service-manuals.py` on the new HTML (callout labels, list
   grouping, heading promotion, curated OCR fixes) and validates that cleanup
   preserves section IDs/titles, source-page badges, images, tables, links,
   numeric/technical tokens.
7. Optionally writes `content.html`, `manual.json` and new
   `assets/figures/*.webp` atomically (`--apply`).

Useful options:

| Option | Purpose |
|---|---|
| `--manual ID` (repeatable) | process one or more specific manuals |
| `--pdf PATH` | explicit PDF (only with one `--manual`) |
| `--pdf-dir PATH` | saved PDF folder (default `/run/media/sunny/E/manuals/Service Manuals`) |
| `--work-root PATH` | extraction cache root (default `/tmp/opencode/pdf_refine`) |
| `--resume` | reuse already-extracted page JSONs/figures |
| `--workers N` | extraction workers (keep 3–4 on 22 GB machine) |
| `--ocr-dpi N` | Tesseract render DPI (default 140; 120–160 tested best on digital/simple scans, 300 for noisy bilingual scans) |
| `--ocr-language L` | Tesseract language(s), default `eng`; use `ita+eng` for Italian/English Ducati scans (bundled `.tessdata` has `ita`, `spa`, `deu`, `fra`, `por`, `nld`) |
| `--figure-dpi N` | figure crop render DPI (default 150) |
| `--no-cleanup` | skip the deterministic HTML cleanup pass |
| `--apply` | write package changes (otherwise dry-run) |
| `--report PATH` | write a JSON report including numeric diffs and title changes |

Always inspect `numericLost` / `numericAdded` in the report. They are not
automatically failures: a re-extraction can fix a misread digit or recover a
value that old OCR dropped. But unusually large differences mean you should
open those PDF pages and confirm before committing.

### Shared-page caveat

Some sections share a source page (for example an "In (Running-in)" section
and "When Engine Parts Are Replaced" both pointing at page 12). The refiner
partitions those page elements by text/title overlap. Check shared-page
sections in the dry-run report and in the rendered reader after applying.

### Work caching and disk

Extraction writes one JSON per page and figure crops under
`<work-root>/<manual-id>/`. `--resume` skips pages with a valid cached JSON and
existing figures. Delete a manual's cache directory if its pages were extracted
with old code/settings; keep the cache if you merely re-run the HTML rebuild.
Use `/tmp/opencode` rather than repository directories.

---

## 5. Global deterministic cleanup pass

`scripts/clean-service-manuals.py` runs over existing `content.html` files
without re-reading PDFs. It is the second line of defence for:

- small OCR spelling/unit fixes in English-context prose only;
- line-fragment paragraph reflow using the corpus bigram model
  (`scripts/data/service-manual-bigrams.json.gz`);
- callout label normalization and structured callouts;
- noisy bullet/numbered-marker cleanup and list grouping;
- heading promotion and heading completion (`PRECAUTIONS FOR SERVIC-`);
- page-furniture paragraph removal (`1-4 GENERAL INFORMATION`);
- atomic writes + preservation validation.

Commands:

```bash
# dry-run one or several manuals
python3 scripts/clean-service-manuals.py --manual <id> --report /tmp/opencode/clean.json

# apply all 306 (memory-safe worker processes)
python3 scripts/clean-service-manuals.py --jobs 4 --apply \
  --report /tmp/opencode/clean_all.json

# verification: after applying, a second run should report 0 changed/0 failed
python3 scripts/clean-service-manuals.py --jobs 4 \
  --report /tmp/opencode/clean_verify.json
```

Run the cleanup after a refiner batch so newly rebuilt HTML gets consistent
spelling/list/callout handling. A clean output should be idempotent: a second
run must report `changed=0, failures=0`.

---

## 6. Manual visual comparison checklist

For each sampled manual/page (at minimum: one cover/front-matter page, one
two-column page, one procedure page with figures, one table page, one
warning/caution page):

1. Render the source PDF page locally:
   ```bash
   pdftoppm -f 10 -l 10 -r 120 -png "/path/file.pdf" /tmp/opencode/page
   ```
   Open `/tmp/opencode/page-010.png` alongside
   `manuals/<manual-id>/index.html` (or inspect the HTML section).
2. Verify reading order against the PDF: no left/right column interleaving;
   no paragraph text from another column inside a bullet or figure.
3. Verify headings match PDF font hierarchy: chapter H1, section H2, subtopic
   H3 (rendered H4 after reader demotion); no table header or page header
   promoted to a heading.
4. Verify figure placement: figure appears near the same paragraph as in the
   PDF; image is not cropped through text/frames; caption chapter/figure
   number and printed source page are right.
5. Verify tables: cell values/order preserved; torque columns and units
   intact; no table treated as a figure or flattened into paragraphs.
6. Verify callouts: `WARNING`, `CAUTION`, `NOTE` labels separated from body
   text; no label-only empty boxes unless the source genuinely has no body.
7. Verify spelling only in prose; confirm technical values/codes unchanged.
8. Verify no running headers/footers or page numbers leak into body text.

Useful quick checks:

```bash
# heading / callout / list counts in package content
python3 - <<'PY'
from bs4 import BeautifulSoup
from pathlib import Path
p = Path('manuals/<manual-id>/content.html')
s = BeautifulSoup(p.read_text(errors='ignore'), 'html.parser')
print('h3', len(s.find_all('h3')), 'callout', len(s.select('div.callout')),
      'ol', len(s.find_all('ol')), 'ul', len(s.find_all('ul')))
PY

# check source page text layer availability for one PDF
pdftotext -f 1 -l 2 -q "/path/file.pdf" - | head
```

If `pdftotext`/PyMuPDF returns no text, the PDF is scanned and needs the
Tesseract fallback (the refiner handles this via docforge).

---

## 7. Batch strategy for all 306 manuals

Do not load/re-render all manuals in one process and do not attempt a single
giant OCR job. Work in batches:

1. **Triage** with a cheap scan: list manuals whose HTML has OCR-garbled
   text, missing/short headings, interleaved columns, or many unknown words.
   Prioritize the reported/sample manuals and small-page manuals first.
2. **Pilot** 3–5 manuals across manufacturers/scanned+digital with
   `refine-service-manuals-from-pdf.py --apply` and visually verify.
3. **Batch** 10–20 manuals at a time with `--resume --workers 3` (4 max on
   this machine), keeping the per-manual extraction cache until verified.
   Each batch: apply -> rebuild readers -> inspect report numeric diffs ->
   run tests.
4. **Cleanup sweep** after the refiner batches:
   `python3 scripts/clean-service-manuals.py --jobs 4 --apply`.
5. **Verify** the whole corpus is idempotent:
   `python3 scripts/clean-service-manuals.py --jobs 4` should show `0 changed`,
   and `python3 scripts/build-service-manuals.py` should succeed.
6. **Commit/push** only after tests and sample visual checks pass. The GitHub
   Pages deployment regenerates the live readers from `manuals/*/index.html`.

Because the E: drive is slow, do not parallel-copy all 306 PDFs at once. Let
the refiner copy one PDF at a time into `/tmp/opencode/pdf_refine` and delete
old caches when not needed.

---

## 8. Do / Don't summary

**Do**

- Use the PDF as ground truth for reading order, figure placement, captions,
  and page furniture.
- Preserve IDs and all technical values.
- Use `--resume` for extraction caches; dry-run before `--apply`.
- Compare a rendered PDF page visually for every new heuristic.
- Add regression tests for every new extraction/cleanup rule.
- Update this guide when you add a new failure mode or tool.

**Don't**

- Do not invent missing text, torque values, part numbers or codes.
- Do not translate unique component/procedure wording.
- Do not flatten tables into paragraphs or turn table headers into headings.
- Do not delete source pages/figures just because a heuristic thinks they are
  noise; verify against the PDF.
- Do not commit generated working directories under `/tmp` or the repo.

---

## 9. Current refinement state and priority queue

The deterministic cleanup pass (`scripts/clean-service-manuals.py`) is intended
for every package. The PDF rebuild refiner is heavier and should be run on
manuals whose source text/layout is known to be poor, or in batches when the
source PDF is available locally.

Examples rebuilt from their PDFs as of this revision:

- `suzuki-rmz450-2005-2007-2f7f9459-service` (the originally reported example,
  scanned; OCR at 140 DPI + column ordering + numeric step values + caption
  page labels)
- `baotian-baotian-baotian-c4ee4487-service`
- `baotian-part-2-service-service`
- `baotian-part-2-365cb9ef-service`
- `unknown-gy6-50cc-38044e8e-service`
- `kasea-skyhawk-mini-50-d161de6a-service` (low-quality scan; OCR improves
  some pages but the source scan itself is rough)
- `honda-cbr1000rr-2008-b1c7d96d-service` (reported example; scanned; OCR at
  300 DPI, ruled-grid specification tables, curated section-title repair,
  symbol-table cleanup, page-furniture/TOC separation)
- `honda-common-84365149-service`
- `honda-vfr-750f-90-96-785843c5-service`
- `suzuki-rmx-250-1989-1998-49dc0ccf-service`
- `aprilia-pegaso-655-95-engine-2a46c10d-service`
- `honda-cb250rs-mc02-model-b8cb2c52-service`

For the remaining manuals:

1. Run `scripts/clean-service-manuals.py --jobs 4 --apply` (global spelling,
   running-header removal, pipes/dehyphenation, list/callout fixes).
2. Run a PDF rebuild batch for manuals whose HTML still has mixed columns or
   mojibake (start with manuals with the lowest content-quality score and a
   readable/available source PDF; keep `--workers 3` or `4`).
3. Rebuild readers with `python3 scripts/build-service-manuals.py`, run both
   test files, and visually sample at least three pages against the PDF.
4. Keep the extraction cache until you verify the rebuilt package; delete only
   the cache directory for a manual after its package is committed.

Some source PDFs are not present in the saved folder; keep those on the
deterministic cleanup path until the PDF is located. Do not substitute a
different model/year PDF: wrong manual references are worse than leaving a
noticeable OCR artefact.

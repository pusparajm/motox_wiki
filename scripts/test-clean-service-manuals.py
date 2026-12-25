#!/usr/bin/env python3
"""Regression tests for the service-manual presentation cleanup."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("clean-service-manuals.py")
SPEC = importlib.util.spec_from_file_location("clean_service_manuals", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Could not load {SCRIPT}")
cleaner = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = cleaner
SPEC.loader.exec_module(cleaner)


FIXTURE = """<section class="chapter" data-chapter="0" id="demo--chapter"><header class="chapter-head"><div class="chapter-kicker">Reference</div><h1>General Information</h1></header><section class="section" id="demo--front-matter"><h2 class="section-title">Front Matter Overview</h2><span class="source-page" data-source="p. 4, p. 5">p. 4, p. 5</span><figure class="doc-figure"><img alt="Diagram" src="assets/figures/p0004_f01.jpg" width="640" height="480"/><figcaption>Figure 0.1 · p. 4</figcaption></figure><p><strong>REMOVAL AND</strong></p><p><strong>INSTALLATION</strong></p><p>Use only genuine replacement parts and</p><p>the specified procedures.</p><p>1. Remove the cover.</p><p>2. Install the new cover.</p><p>• Check the oil level.</p><p>NOTE:</p><p>Use only clean brake fiuid.</p><p>Torque 20 N'm.</p><table><thead><tr><th>Fastener</th><th>Torque</th></tr></thead><tbody><tr><td>Drain plug</td><td>20 N'm</td></tr></tbody></table><div class="warning"><strong>Warning:</strong> Hot oil can burn.</div></section></section>"""


class ServiceManualCleanupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        bigrams = Path(__file__).with_name("data") / "service-manual-bigrams.json.gz"
        cleaner.load_bigrams(bigrams)

    def test_transform_preserves_technical_content_and_validates(self) -> None:
        transformed, report = cleaner.transform_manual(FIXTURE)
        self.assertEqual(cleaner.validate_preservation(FIXTURE, transformed), [])
        self.assertIn("p. 4, p. 5", transformed)
        self.assertIn("Figure 0.1 · p. 4", transformed)
        self.assertIn("Drain plug", transformed)
        self.assertIn("Torque 20 N·m.", transformed)
        self.assertNotIn("Torque 20 N'm.", transformed)
        self.assertIn("brake fluid", transformed)
        self.assertGreater(report["headings_promoted"], 0)
        self.assertEqual(report["unit_fixes"], 2)

    def test_headings_lists_callouts_and_paragraph_flow(self) -> None:
        transformed, _report = cleaner.transform_manual(FIXTURE)
        self.assertIn("<h3>REMOVAL AND INSTALLATION</h3>", transformed)
        self.assertIn(
            "Use only genuine replacement parts and the specified procedures.",
            transformed,
        )
        self.assertIn(
            '<ol class="steps"><li>Remove the cover.</li><li>Install the new cover.</li></ol>',
            transformed,
        )
        self.assertIn('<ul class="steps"><li>Check the oil level.</li></ul>', transformed)
        self.assertIn(
            '<div class="callout note"><span class="callout-label">NOTE</span> '
            '<span class="callout-body">Use only clean brake fluid.</span></div>',
            transformed,
        )
        self.assertIn('<div class="warning"><strong>Warning:</strong> Hot oil can burn.</div>', transformed)

    def test_truncated_precautions_heading_is_completed(self) -> None:
        fixture = (
            '<section class="section" id="s"><h2 class="section-title">Safety</h2>'
            '<p><strong>PRECAUTIONS FOR SERVIC-</strong></p>'
            '<p>Use only genuine replacement parts and the specified procedures.</p></section>'
        )
        transformed, _report = cleaner.transform_manual(fixture)
        self.assertEqual(cleaner.validate_preservation(fixture, transformed), [])
        self.assertIn("<h3>PRECAUTIONS FOR SERVICING</h3>", transformed)

    def test_no_space_ordered_markers_convert_and_validate(self) -> None:
        fixture = (
            '<section class="section" id="s">'
            '<p>22.Carefully loosen all four mounting bolts securing the motor.</p>'
            '<p>1.A.W. sensor reading remains unchanged.</p></section>'
        )
        transformed, _report = cleaner.transform_manual(fixture)
        self.assertEqual(cleaner.validate_preservation(fixture, transformed), [])
        self.assertIn('<ol class="steps"><li>Carefully loosen all four mounting bolts securing the motor.</li></ol>', transformed)
        self.assertIn("1.A.W. sensor reading remains unchanged.", transformed)

    def test_page_furniture_dehyphenation_pipes_and_callout_continuation(self) -> None:
        fixture = (
            '<section class="section" id="s"><h2 class="section-title">Safety</h2>'
            '<p>1-4 GENERAL INFORMATION</p>'
            '<p>The machine can be hazard- ous when running.</p>'
            '<p>* Check the oil level.</p>'
            '<p>| CAUTION</p>'
            '<p>| When starting the engine, remove</p>'
            '<p>|_ the side stand.</p></section>'
        )
        transformed, _report = cleaner.transform_manual(fixture)
        self.assertEqual(cleaner.validate_preservation(fixture, transformed), [])
        self.assertNotIn("1-4 GENERAL INFORMATION", transformed)
        self.assertIn("hazardous", transformed)
        self.assertIn('<ul class="steps"><li>Check the oil level.</li></ul>', transformed)
        self.assertIn("When starting the engine, remove the side stand.", transformed)
        self.assertIn('class="callout caution"', transformed)

    def test_toc_entries_like_page_headers_are_preserved(self) -> None:
        fixture = (
            '<section class="chapter" data-chapter="0" id="demo--chapter">'
            '<header class="chapter-head"><h1>General Information</h1></header>'
            '<section class="section" id="s"><h2 class="section-title">General Information</h2>'
            '<p>MODEL IDENTIFICATION 1-3</p>'
            '<p>GENERAL INFORMATION 1-4</p></section></section>'
        )
        transformed, _report = cleaner.transform_manual(fixture)
        self.assertEqual(cleaner.validate_preservation(fixture, transformed), [])
        self.assertIn("MODEL IDENTIFICATION 1-3", transformed)
        self.assertNotIn("GENERAL INFORMATION 1-4", transformed)

    def test_transform_is_idempotent(self) -> None:
        once, _report = cleaner.transform_manual(FIXTURE, max_passes=1)
        twice, second_report = cleaner.transform_manual(once, max_passes=2)
        self.assertEqual(once, twice)
        nonzero = {
            key: value
            for key, value in second_report.items()
            if value and key != "label_only_callouts_kept"
        }
        self.assertEqual(nonzero, {})
    def test_section_titles_and_urls_are_not_rewritten(self) -> None:
        fixture = (
            '<section class="section" id="s"><h2 class="section-title">'
            '4DIFEVMFE.Bjoufobodf</h2><p>PDF processed with CutePDF '
            'www.CutePDF.com edition.</p></section>'
        )
        transformed, _report = cleaner.transform_manual(fixture)
        self.assertEqual(cleaner.validate_preservation(fixture, transformed), [])
        self.assertIn('<h2 class="section-title">4DIFEVMFE.Bjoufobodf</h2>', transformed)
        self.assertIn("www.CutePDF.com", transformed)

    def test_decimal_fragments_are_not_merged_or_glued(self) -> None:
        fixture = (
            '<section class="section" id="s">'
            '<p>Outer diameter .800 x.010</p><p>.800 x.010</p>'
            '<p>Part number 88713 .1079.</p></section>'
        )
        transformed, _report = cleaner.transform_manual(fixture)
        self.assertEqual(cleaner.validate_preservation(fixture, transformed), [])
        self.assertNotIn("x.010.800", transformed)
        self.assertNotIn("88713.1079", transformed)

    def test_bilingual_ocr_fixes_and_technical_patterns(self) -> None:
        fixture = (
            '<section class="section" id="s"><h2 class="section-title">Specifications</h2>'
            '<p>Rimuovere le puleggie e la guamizione.</p>'
            '<p>Controlio pressione olio motore.</p>'
            '<p>Cappellotto sfiato olio M 40x7,5 40.</p>'
            '<p>Nipplo filtro olio M 16xÎ,5 42 THREE BOND 13758.</p>'
            '<p>st op a. i</p></section>'
        )
        transformed, _report = cleaner.transform_manual(fixture)
        errors = cleaner.validate_preservation(fixture, transformed)
        self.assertTrue(all(err.startswith("numeric tokens changed") for err in errors), errors)
        self.assertIn("pulegge", transformed)
        self.assertIn("guarnizione", transformed)
        self.assertIn("Controllo pressione olio motore", transformed)
        self.assertIn("Cappellotto sfiato olio M 40x1,5 40", transformed)
        self.assertIn("M 16x1,5", transformed)
        self.assertIn("1375B", transformed)
        self.assertNotIn("st op a. i", transformed)

    def test_split_part_number_code_is_rejoined(self) -> None:
        fixture = (
            '<section class="section" id="s">'
            '<p>Connect BOX (Part No. HD-</p><p>44608 (Black).</p></section>'
        )
        transformed, _report = cleaner.transform_manual(fixture)
        self.assertEqual(cleaner.validate_preservation(fixture, transformed), [])
        self.assertIn("Connect BOX (Part No. HD-44608 (Black).", transformed)



if __name__ == "__main__":
    unittest.main()

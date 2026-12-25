#!/usr/bin/env python3
"""Focused tests for the service-manual build integration."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

SCRIPT = Path(__file__).with_name("build-service-manuals.py")
SPEC = importlib.util.spec_from_file_location("build_service_manuals", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Could not load {SCRIPT}")
builder = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = builder
SPEC.loader.exec_module(builder)


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


class ServiceManualBuildTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="motox-manuals-")
        self.root = Path(self.temp.name)
        (self.root / "CNAME").write_text("example.test\n", encoding="utf-8")
        write_json(self.root / "data" / "settings.json", {
            "site": {"title": "Test Wiki", "footer": "Test footer"},
        })
        write_json(self.root / "data" / "service-manuals.json", {"version": 1, "manuals": []})
        write_json(self.root / "data" / "wiki-associations.json", {"version": 1, "associations": []})
        write_json(self.root / "data" / "search-index.json", {
            "items": [{"type": "motorcycle", "id": "bike", "title": "Bike", "url": "motorcycle/bike.html"}],
        })
        (self.root / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            '  <sitemap><loc>https://example.test/sitemap-core.xml</loc></sitemap>\n'
            '  <sitemap><loc>https://example.testsitemap-manuals.xml</loc></sitemap>\n'
            '</sitemapindex>\n',
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def add_manual(self) -> None:
        write_json(self.root / "data" / "service-manuals.json", {
            "version": 1,
            "manuals": [{"id": "demo-manual", "published": True}],
        })
        metadata = {
            "id": "demo-manual",
            "title": "Demo Service Manual",
            "manufacturer": "Example Manufacturer",
            "model": "Demo 500",
            "years": "2021–2023",
            "language": "en",
            "edition": "Third edition",
            "source": {"title": "Workshop manual", "url": "https://example.test/source"},
            "coverage": ["Maintenance", "Fuel system"],
            "chapters": [
                {
                    "id": "chapter-maintenance",
                    "title": "Maintenance",
                    "sections": [
                        {"id": "demo-manual--section-oil", "title": "Engine oil"},
                        {"id": "section-torque", "title": "Torque values"},
                    ],
                },
                {"id": "chapter-fuel", "title": "Fuel system", "sections": []},
            ],
            "quickReference": [{
                "label": "Fluids & Consumables",
                "topics": [{
                    "id": "demo-manual--section-oil",
                    "title": "Engine oil",
                    "chapter": "Maintenance",
                }],
            }],
        }
        package = self.root / "manuals" / "demo-manual"
        write_json(package / "manual.json", metadata)
        package.joinpath("assets", "figures").mkdir(parents=True)
        package.joinpath("assets", "figures", "diagram.png").write_bytes(b"png")
        package.joinpath("content.html").write_text(
            '<section class="chapter" id="chapter-maintenance"><h2>Maintenance</h2>'
            '<section class="section" id="demo-manual--section-oil"><h3>Engine oil</h3>'
            '<p>Use the specified oil grade. <span class="source-page">Source p. 12</span></p>'
            '<div class="warning"><strong>Warning:</strong> Hot oil can burn.</div></section>'
            '<section class="section" id="section-torque"><h3>Torque values</h3>'
            '<div class="service-manual-table-wrap"><table><thead><tr><th>Fastener</th><th>Torque</th></tr></thead>'
            '<tbody><tr><td>Drain plug</td><td>20 N·m</td></tr></tbody></table></div></section></section>'
            '<section class="chapter" id="chapter-fuel"><h2>Fuel system</h2>'
            '<figure><img src="assets/figures/diagram.png" alt="Fuel diagram"><figcaption>Fuel diagram</figcaption></figure>'
            '</section>',
            encoding="utf-8",
        )
        model = self.root / "motorcycle" / "demo-bike.html"
        model.parent.mkdir(parents=True)
        model.write_text(
            '<!DOCTYPE html><html><head><link rel="stylesheet" href="../css/site.min.css?v=12"></head>'
            '<body><main><article class="model-content">\n'
            '      <h2 class="section-heading">Specifications</h2>\n'
            '      <div class="spec-section-grid"></div>\n'
            '    </article></main></body></html>\n',
            encoding="utf-8",
        )
        write_json(self.root / "data" / "wiki-associations.json", {
            "version": 1,
            "associations": [{
                "id": "demo-manual:demo-bike",
                "manualId": "demo-manual",
                "motorcycleId": "demo-bike",
                "relation": "primary",
                "order": 1,
                "createdAt": "2026-11-30T00:00:00Z",
                "updatedAt": "2026-11-30T00:00:00Z",
            }],
        })

    def test_empty_registries_build_without_touching_search_or_models(self) -> None:
        search = self.root / "data" / "search-index.json"
        before = search.read_bytes()
        result = builder.build(self.root)
        self.assertEqual(result, {"manuals": 0, "motorcycles": 0, "searchEntries": 0})
        self.assertEqual(search.read_bytes(), before)
        index = (self.root / "manuals" / "index.html").read_text(encoding="utf-8")
        self.assertIn("No service manuals have been published yet.", index)
        self.assertIn("https://example.test/manuals/", index)
        self.assertIn(f'href="../css/site.min.css?v={builder.SITE_CSS_VERSION}"', index)
        self.assertIn(
            f'href="../css/service-manual.css?v={builder.SERVICE_MANUAL_CSS_VERSION}"', index
        )
        sitemap_index = (self.root / "sitemap.xml").read_text()
        self.assertIn("https://example.test/sitemap-manuals.xml", sitemap_index)
        self.assertNotIn("example.testsitemap-manuals.xml", sitemap_index)
        self.assertEqual(sitemap_index.count("sitemap-manuals.xml"), 1)
        ET.parse(self.root / "sitemap-manuals.xml")

    def test_package_rendering_injection_search_and_idempotency(self) -> None:
        self.add_manual()
        search = self.root / "data" / "search-index.json"
        payload = json.loads(search.read_text())
        payload["items"].append({
            "type": "manual", "id": "manual:old:old", "title": "Old", "url": "manuals/old/index.html#old",
        })
        write_json(search, payload)

        result = builder.build(self.root)
        self.assertEqual(result, {"manuals": 1, "motorcycles": 1, "searchEntries": 4})
        index = (self.root / "manuals" / "index.html").read_text(encoding="utf-8")
        self.assertIn("data-manual-index-search", index)
        self.assertIn("Total manuals", index)
        self.assertIn("Missing manuals", index)
        self.assertIn("Manuals by company", index)
        self.assertIn('data-brand-filter="Example Manufacturer"', index)
        self.assertIn('data-manufacturer="Example Manufacturer"', index)
        self.assertIn("data-manual-card", index)
        self.assertIn("data-manual-index-count", index)
        page = (self.root / "manuals" / "demo-manual" / "index.html").read_text(encoding="utf-8")
        self.assertIn(f'href="../../css/site.min.css?v={builder.SITE_CSS_VERSION}"', page)
        self.assertIn(
            f'href="../../css/service-manual.css?v={builder.SERVICE_MANUAL_CSS_VERSION}"', page
        )
        self.assertIn('href="../../index.html"', page)
        self.assertIn('class="service-manual service-manual-body"', page)
        self.assertIn("Demo Service Manual", page)
        self.assertNotIn("service-manual-metadata", page)
        self.assertNotIn("Third edition", page)
        self.assertNotIn("<dt>Manufacturer</dt>", page)
        self.assertIn("Source p. 12", page)
        self.assertIn('href="#demo-manual--section-oil"', page)
        self.assertIn('class="service-manual-quick-reference"', page)
        self.assertIn('href="#demo-manual--section-oil" title="Chapter: Maintenance">Engine oil</a>', page)
        self.assertLess(
            page.index('class="service-manual-quick-reference"'),
            page.index("data-service-manual-contents"),
        )
        self.assertEqual(page.count('class="service-manual-contents"'), 1)
        self.assertIn("data-service-manual-search", page)
        self.assertIn('class="service-manual-sidebar-scroll"', page)
        self.assertIn("reader?.closest('.service-manual-page')", page)
        self.assertIn("https://example.test/manuals/demo-manual/index.html", page)

        model = (self.root / "motorcycle" / "demo-bike.html").read_text(encoding="utf-8")
        self.assertEqual(model.count("data-service-manual-links"), 1)
        self.assertIn('href="../manuals/demo-manual/index.html"', model)
        self.assertIn('class="service-manual-links related-section"', model)
        specs_heading = '<h2 class="section-heading">Specifications</h2>'
        self.assertIn(specs_heading, model)
        self.assertLess(model.index("data-service-manual-links"), model.index(specs_heading))
        self.assertIn(f'href="../css/site.min.css?v={builder.SITE_CSS_VERSION}"', model)
        self.assertNotIn('css/site.min.css?v=12', model)
        self.assertNotIn("In progress", model)

        items = json.loads(search.read_text())["items"]
        manual_items = [item for item in items if item.get("type") == "manual"]
        self.assertEqual(len(manual_items), 4)
        self.assertEqual({item["url"] for item in manual_items}, {
            "manuals/demo-manual/index.html#chapter-maintenance",
            "manuals/demo-manual/index.html#chapter-fuel",
            "manuals/demo-manual/index.html#demo-manual--section-oil",
            "manuals/demo-manual/index.html#section-torque",
        })
        self.assertTrue(any(item.get("id") == "bike" for item in items))
        self.assertFalse(any(item.get("id") == "manual:old:old" for item in items))

        sitemap = ET.parse(self.root / "sitemap-manuals.xml")
        locations = [node.text for node in sitemap.findall(".//{*}loc")]
        self.assertEqual(locations, [
            "https://example.test/manuals/",
            "https://example.test/manuals/demo-manual/index.html",
        ])
        sitemap_index = (self.root / "sitemap.xml").read_text(encoding="utf-8")
        self.assertEqual(sitemap_index.count("sitemap-manuals.xml"), 1)

        tracked = [
            self.root / "manuals" / "index.html",
            self.root / "manuals" / "demo-manual" / "index.html",
            self.root / "motorcycle" / "demo-bike.html",
            search,
            self.root / "sitemap.xml",
            self.root / "sitemap-manuals.xml",
        ]
        before = {path: path.read_bytes() for path in tracked}
        builder.build(self.root)
        self.assertEqual(before, {path: path.read_bytes() for path in tracked})

    def test_multilingual_language_name_is_accepted(self) -> None:
        self.add_manual()
        metadata_path = self.root / "manuals" / "demo-manual" / "manual.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["language"] = "Multilingual"
        write_json(metadata_path, metadata)
        builder.build(self.root)
        page = (self.root / "manuals" / "demo-manual" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="mul"', page)
        self.assertIn('"inLanguage":"mul"', page)
        self.assertNotIn("service-manual-metadata", page)
        self.assertNotIn("Multilingual", page)

    def test_unassociated_motorcycle_gets_in_progress_section(self) -> None:
        page = self.root / "motorcycle" / "no-manual.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(
            '<!DOCTYPE html><html><head><link rel="stylesheet" href="../css/site.min.css?v=12"></head>'
            '<body><main><article class="model-content">\n'
            '      <h2 class="section-heading">Specifications</h2>\n'
            '    </article></main></body></html>\n',
            encoding="utf-8",
        )
        builder.build(self.root)
        model = page.read_text(encoding="utf-8")
        self.assertEqual(model.count("data-service-manual-links"), 1)
        self.assertIn('class="service-manual-links related-section"', model)
        self.assertIn('<h2 class="related-title">Service manuals</h2>', model)
        self.assertIn('<p class="service-manual-progress">In progress</p>', model)
        self.assertNotIn("data-service-manual-id", model)
        specs_heading = '<h2 class="section-heading">Specifications</h2>'
        self.assertLess(model.index("data-service-manual-links"), model.index(specs_heading))
        self.assertIn(f'href="../css/site.min.css?v={builder.SITE_CSS_VERSION}"', model)
        before = page.read_bytes()
        builder.build(self.root)
        self.assertEqual(before, page.read_bytes())

    def test_existing_bottom_manual_links_move_before_specifications(self) -> None:
        self.add_manual()
        page = self.root / "motorcycle" / "demo-bike.html"
        text = page.read_text(encoding="utf-8")
        old_section = (
            '      <section class="service-manual-links related-section" data-service-manual-links>\n'
            '        <h2 class="related-title">Service manuals</h2>\n'
            '        <p class="service-manual-progress">In progress</p>\n'
            '      </section>\n'
        )
        text = text.replace("    </article>", old_section + "    </article>")
        page.write_text(text, encoding="utf-8")
        builder.build(self.root)
        model = page.read_text(encoding="utf-8")
        self.assertEqual(model.count("data-service-manual-links"), 1)
        self.assertLess(
            model.index("data-service-manual-links"),
            model.index('<h2 class="section-heading">Specifications</h2>'),
        )
        self.assertIn('href="../manuals/demo-manual/index.html"', model)

    def test_missing_manual_package_is_skipped(self) -> None:
        self.add_manual()
        write_json(self.root / "data" / "service-manuals.json", {
            "version": 1,
            "manuals": [
                {"id": "demo-manual", "published": True},
                {"id": "broken-manual", "published": True},
            ],
        })
        builder.build(self.root)
        self.assertTrue((self.root / "manuals" / "demo-manual" / "index.html").exists())
        self.assertFalse((self.root / "manuals" / "broken-manual").exists())

    def test_quick_reference_is_optional(self) -> None:
        self.add_manual()
        metadata_path = self.root / "manuals" / "demo-manual" / "manual.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        del metadata["quickReference"]
        write_json(metadata_path, metadata)
        builder.build(self.root)
        page = (self.root / "manuals" / "demo-manual" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("service-manual-quick-reference", page)
        self.assertIn("data-service-manual-contents", page)

    def test_rejects_unknown_quick_reference_section(self) -> None:
        self.add_manual()
        metadata_path = self.root / "manuals" / "demo-manual" / "manual.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["quickReference"][0]["topics"][0]["id"] = "missing-section"
        write_json(metadata_path, metadata)
        with self.assertRaisesRegex(builder.BuildError, "does not match a manual section"):
            builder.build(self.root)

    def test_rejects_unsafe_ids_and_missing_content_anchors(self) -> None:
        write_json(self.root / "data" / "service-manuals.json", {
            "version": 1, "manuals": [{"id": "../escape"}],
        })
        with self.assertRaises(builder.BuildError):
            builder.build(self.root)

        self.add_manual()
        content = self.root / "manuals" / "demo-manual" / "content.html"
        content.write_text(content.read_text().replace('id="demo-manual--section-oil"', ""), encoding="utf-8")
        with self.assertRaisesRegex(builder.BuildError, "missing declared anchors"):
            builder.build(self.root)


if __name__ == "__main__":
    unittest.main()

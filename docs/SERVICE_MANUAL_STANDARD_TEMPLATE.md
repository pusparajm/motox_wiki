# MotoX Service Manual Standard Template (v1.0)

This document is the canonical editorial and structural specification for every
service/workshop manual published in `motox_wiki/manuals/<manual-id>/`.

All manuals use the **same reader template**, **same chapter order**, **same
heading hierarchy**, and **same quick-reference structure**. Chapters and topics
are included only where the motorcycle/manual needs them, so electric, vintage,
air-cooled, carburettor, EFI, ABS, scooter/CVT, shaft-drive, three-wheeler/ATV
and special-component manuals follow the same skeleton with justified additions
and omissions.

---

## 1. Non-negotiable content rules

1. **Never invent or rewrite technical content.** Preserve every torque value,
   clearance, part number, fluid quantity, warning, DTC, procedure step, table,
   figure caption and source-page reference from the source manual.
2. **Preserve procedure order** inside a topic. Standardization changes menu
   grouping, wrappers and heading text; it never reorders steps or tables.
3. **Keep original stable section anchors** (`id`) wherever possible. Existing
   deep links and source-page badges must continue to work.
4. **Keep the original content language.** Standard chapter titles and generic
   interface labels are always English; model names, technical terms and source
   topic wording keep their original language where translation could change
   meaning.
5. **Do not invent missing sections.** Omit an inapplicable chapter instead of
   adding an empty or generic stub.

---

## 2. Canonical chapter menu

Chapters always appear in this order. Include only chapters that have at least
one content-bearing topic for the motorcycle.

| # | Slug | Chapter title (H1) | Kicker | Include when |
|---:|---|---|---|---|
| 1 | `front-matter` | Front Matter | Reference | Always if cover/foreword/safety/contents/abbreviation material exists |
| 2 | `general-information` | General Information | Reference | Model identification, precautions, layout, vehicle views, features or general operation |
| 3 | `specifications` | Specifications & Torque Data | Reference | Technical data, dimensions, capacities, service data, torque tables or conversion tables |
| 4 | `special-tools` | Special Tools & Consumables | Reference | Tools, special tools, lubricants/fluids/sealants tables or tooling |
| 5 | `maintenance` | Maintenance & Periodic Checks | Service | Schedules, periodic checks, inspections, adjustments, tune-up, lubrication points |
| 6 | `engine-mechanical` | Engine Mechanical | Powertrain | ICE only: engine removal/installation, top/bottom end, cylinder head, valves, piston, crankshaft, crankcase, balancer, overhaul |
| 7 | `engine-lubrication` | Engine Lubrication | Powertrain | ICE only: engine oil, oil pump/filter/cooler, oil circuit, pressure checks |
| 8 | `cooling-system` | Cooling System | Powertrain | Liquid-cooled models only: radiator, coolant, water pump, thermostat, fan, hoses |
| 9 | `fuel-air-exhaust` | Fuel, Air & Exhaust | Powertrain | ICE only: carburettor/EFI/DFI, fuel tank/pump/lines, air cleaner/intake, exhaust, emissions/EVAP |
| 10 | `transmission-final-drive` | Transmission, Clutch & Final Drive | Powertrain | Clutch, gearbox, shift mechanism, primary drive, CVT/variator, chain/belt/shaft final drive, sprockets |
| 11 | `frame-bodywork` | Frame & Bodywork | Chassis | Frame, subframe, fairing, panels, seat, mudguards/fenders, luggage, guards, top case, stands, accessories |
| 12 | `suspension` | Suspension | Chassis | Front fork, rear shock, swingarm, linkage, suspension adjustment |
| 13 | `steering-controls` | Steering & Controls | Chassis | Steering stem/head bearings, handlebar, levers, cables, throttle controls, switchgear |
| 14 | `wheels-tyres` | Wheels & Tyres | Chassis | Wheels, rims, spokes, hubs, bearings, tyres, balancing, alignment |
| 15 | `brakes` | Brakes | Chassis | Disc/drum brakes, calipers, pads, discs, master cylinder, fluid/bleeding; ABS/combined-brake topics only when fitted |
| 16 | `electrical-system` | Electrical System | Electrical | Battery, charging, ignition, starter, lighting, instruments, switches, relays, fuses, horn, 12 V accessories |
| 17 | `diagnostics` | Diagnostics & Fault Codes | Electrical | Only for EFI/ECU/electronic-diagnostic/managed systems: self-diagnosis, DTCs, sensors, actuators, ride-by-wire, rider modes |
| 18 | `wiring-diagrams` | Wiring Diagrams | Reference | Only when wiring diagrams, schematics, connector/pinout/terminal or harness routing material exists |
| 19 | `electric-powertrain` | Electric Powertrain | Electric | EV only: high-voltage safety, battery pack/BMS, charger/charge port, traction motor, motor controller/inverter, HV harness, thermal management |
| 20 | `troubleshooting` | Troubleshooting | Reference | Troubleshooting guides, symptom charts, fault-finding tables |
| 21 | `appendix-index` | Appendix & Index | Reference | Index, glossary, supplements, conversion appendices, standard-torque appendices, addenda |

### Template rule for additions and omissions

- **Core structure** is the chapter list above; chapter titles, order, slugs and
  kickers are fixed.
- **Omissions:** omit any chapter with no applicable topics. Never emit an empty
  chapter. An air-cooled vintage bike omits `cooling-system`; a carburettor bike
  usually omits `diagnostics`; an EV omits ICE-only chapters.
- **Additions:** manufacturer-specific or special-component topics are added
  inside the closest standard chapter. Only add an extra chapter when a whole
  major system cannot fit any standard chapter; keep the standard order, use a
  descriptive Title Case title, and document the addition in the manual review.

### Motorcycle-profile matrix

| Motorcycle type | Include | Omit / adapt |
|---|---|---|
| **Electric (EV)** | `electric-powertrain`, brakes, suspension, steering, wheels, frame/bodywork, electrical-system (12 V), diagnostics/wiring if present, troubleshooting, appendix | Omit `engine-mechanical`, `engine-lubrication`, `fuel-air-exhaust`, `cooling-system` (unless battery/motor thermal system → put under `electric-powertrain`), clutch/gearbox if none. Keep `transmission-final-drive` only for reduction gear/final belt/chain/shaft. |
| **Vintage / classic** | Front matter, general info, specifications, maintenance, engine, lubrication, fuel/air/exhaust, transmission/final drive, chassis, suspension, steering, wheels, brakes, electrical | Omit `diagnostics` and usually `wiring-diagrams` unless present; omit `cooling-system` for air-cooled engines. Include period ignition/carburettor/magneto/points/charging topics. |
| **Air-cooled ICE** | All ICE chapters except `cooling-system` | Omit `cooling-system` entirely; do not create an empty chapter. |
| **Liquid-cooled ICE** | ICE chapters including `cooling-system` | — |
| **Carburettor** | `fuel-air-exhaust` with carburettor, jetting, choke, float chamber, synchronisation topics | Do not add EFI/DFI diagnostics unless the bike also has an ECU/electronic module. |
| **EFI / DFI / ECU** | `fuel-air-exhaust` + `diagnostics` + `wiring-diagrams` when present | Keep sensors/actuators/DTCs/self-diagnosis in `diagnostics`, not in fuel or electrical. |
| **ABS / combined brakes** | ABS/caliper/modulator topics inside `brakes` | Do not add ABS topics to non-ABS models; omit them when absent. |
| **Scooter / CVT** | CVT/variator/belt/driven pulley topics inside `transmission-final-drive` | Omit manual-gearbox/clutch chapters if no clutch/gearbox exists. |
| **Shaft / belt / chain drive** | Chain, belt, shaft, sprockets, coupling, final reduction in `transmission-final-drive` | Omit irrelevant final-drive topics. |
| **Special parts** (turbo, supercharger, quickshifter, ride modes, steering damper, air suspension, reverse, DCT, three-wheeler/ATV features, winch, cargo bed) | Add topic(s) in closest standard chapter: forced induction → `engine-mechanical` and/or `fuel-air-exhaust`; rider aids/electronics → `diagnostics`/`electrical-system`; damper → `steering-controls`; air suspension → `suspension`; reverse/DCT → `transmission-final-drive`; cargo/winch/body accessories → `frame-bodywork` | Never create generic “Special Parts” headings: use descriptive Title Case topic names. |

---

## 3. Heading hierarchy and topic heading rules

Every manual uses exactly this heading hierarchy:

```html
<section class="chapter" data-chapter="0" id="<manual-id>--std-front-matter">
  <header class="chapter-head">
    <div class="chapter-kicker">Reference</div>
    <h1>Front Matter</h1>
  </header>

  <section class="section" id="<original-section-id>">
    <h2 class="section-title">How to Use This Manual</h2>
    <span class="source-page" data-source="p. 4">p. 4</span>
    ...
    <h3>Important Safety Information</h3>
    ...
  </section>
</section>
```

Rules:

1. **Chapter title:** always `h1` inside `.chapter-head`; use the exact canonical
   title from the table above and the canonical kicker.
2. **Topic title:** always `h2.section-title` inside `section.section`; one topic
   per menu entry. Use Title Case. Do not use `strong`, `h1`, `h2` inside body
   content for topic headings.
3. **Subtopic heading:** use `h3` for generic sub-steps/subheads that belong
   inside the current topic (`General`, `Procedure`, `Removal`, `Installation`,
   `Inspection`, `Cleaning`, `Assembly`, `Disassembly`, `Caution`, `Warning`,
   `Note`). These do not appear as separate top-level menu topics.
4. **Stable IDs:** section IDs stay from the source where possible; new chapter
   IDs are `<manual-id>--std-<chapter-slug>` and must be unique.
5. **Source pages:** keep the existing `.source-page` badge(s) and preserve
   `sourcePages` integer arrays in `manual.json`. When sections are merged,
   union and sort their source pages.
6. **No empty headings:** drop heading-only sections with no body, figure or
   table content. Never fabricate a replacement body.

### Title normalization rules

Apply to chapter and topic titles (and `h3` headings):

- Convert `ALL CAPS` and `snake_case` to Title Case; preserve small words
  (`and`, `of`, `for`, `with`, `to`, `in`, `on`, `a`, `an`, `the`) unless first.
- Preserve technical acronyms and model codes: `ABS`, `ECU`, `EFI`, `DFI`, `DTC`,
  `LED`, `HID`, `DOHC`, `SOHC`, `OHV`, `TPS`, `MAP`, `O2`, `CVT`, `DCT`, `BMS`,
  `HV`, `EV`, `VIN`, `YZF-R1`, `ZX-10R`, `K1100LT`, `4T`, `2WD`, etc.
- Strip numbering/labels: `1.`, `2.3`, `Section 02 -`, `Chapter 4`, `Page 12`,
  `1 - 1`, `Cap:...`, Roman numerals, and source-file names such as
  `SKMBTC….pdf`, `Section 2.pdf`.
- Strip manufacturer/chapter prefix repetition, e.g.
  `Sym 3. Lubrication System Sym Oil Pump` → `Oil Pump`.
- Use consistent British generic spelling in titles: `Tyre/Tyres`,
  `Carburettor(s)`, `Centre`, `Colour`.
- Use ` / ` for alternatives (`Removal / Installation`), hyphen for compounds
  (`Anti-Lock`, `Self-Diagnosis`, `Tie-Rod`), and parentheses for qualifiers
  (`Wiring Diagram (ZX1002M)`).
- Remove trailing dangling punctuation/conjunctions (`&`, `and`, `or`, `of`).
- Normalize common OCR/variant spellings only when unambiguous:
  `Gen Info` → `General Information`, `Trouble Diagnosis` → `Troubleshooting`,
  `Chk Adj` → `Checks and Adjustments`, `Special Tool` → `Special Tools`,
  `Tire(s)` → `Tyre(s)`, `Carburetor(s)` → `Carburettor(s)`.
- **Do not translate unique procedure names into invented wording.** If the
  source heading is valid, keep its words; only fix case, punctuation, numbering
  and known generic variants.

### Noise / generic-subheading handling

A source section is merged into the current topic (or the previous topic in the
same canonical chapter) when it is:

- an empty heading with no body content;
- a page label, filename, section/chapter number, pure symbol or model/year
  running header (`C B 4 0 0 T`, `1 - 1`, `Page 43`, `Section 2.pdf`);
- a duplicate of the immediately preceding topic title in the same chapter;
- a generic subheading such as `General`, `Procedure`, `Removal`, `Installation`,
  `Inspection`, `Cleaning`, `Assembly`, `Disassembly`, `Caution`, `Warning`,
  `Note`, `Overview` repeated inside the same topic.

When a meaningful generic subheading is merged, keep its wording as an `<h3>`
inside the surviving topic. When it is pure scan noise, drop only that heading
node and keep all body nodes. When a generic/noisy topic is the first/only
content in a chapter, use the chapter title or `<Chapter Title> Overview` as the
fallback topic title.

---

## 4. `manual.json` contract

Each `manuals/<manual-id>/manual.json` must contain:

```json
{
  "id": "<manual-id>",
  "title": "...",
  "manufacturer": "...",
  "model": "...",
  "years": "...",
  "language": "...",
  "edition": "...",
  "source": "...",
  "coverage": {"years": "...", "motorcycleId": "..."},
  "templateVersion": "1.0",
  "chapters": [
    {
      "_comment": "do not store _slug in the file; shown only for mapping",
      "id": "<manual-id>--std-<chapter-slug>",
      "title": "<canonical chapter title>",
      "sourcePageStart": 1,
      "sourcePageEnd": 20,
      "sections": [
        {
          "id": "<original-section-id>",
          "title": "<normalized topic title>",
          "sourcePages": [1, 2]
        }
      ]
    }
  ],
  "quickReference": [
    {
      "label": "Specifications",
      "topics": [
        {"id": "<section-id>", "title": "...", "chapter": "...", "sourcePages": [1]}
      ]
    }
  ],
  "stats": {"chapters": 0, "sections": 0, "pages": 0, "figures": 0, "tables": 0, "words": 0},
  "generatedAt": "...",
  "generator": "docforge-wiki-export"
}
```

- `data/service-manuals.json` keeps the same `chapters` and `quickReference`
  copies for each manual. Sync both files after reformatting.
- `stats.chapters` and `stats.sections` must match the standardized structure.
- Quick-reference groups, in order and only when non-empty:
  `Specifications`, `Torque & Tightening`, `Fluids & Consumables`,
  `Maintenance`, `Special Tools`, `Diagnostics & DTCs`,
  `Wiring & Connectors`, `Troubleshooting`, `Electric Powertrain`.
- Every quick-reference topic `id` must exist in `chapters[].sections[].id`.
- Run `python3 scripts/build-service-manuals.py` after reformatting so that
  `index.html`, `data/search-index.json`, and `sitemap-manuals.xml` are rebuilt.
- Do not add a metadata summary card block (`Manufacturer`, `Model`, `Years`,
  `Language`, `Edition`, `Source`, `Coverage`) to the reader or manual body.
  `manual.json` keeps this data for search, structured data and maintenance,
  but the reader page starts directly with chapters after its title header.

---

## 5. Reformatting a new manual (AI / maintainer workflow)

1. Inspect the manual package:
   `manuals/<manual-id>/manual.json` and `manuals/<manual-id>/content.html`.
2. Run the deterministic standardizer first:
   ```bash
   python3 scripts/standardize-manuals.py --manual <manual-id>
   ```
   Use `--dry-run` to preview counts without writing. For a brand-new manual,
   the standardizer preserves all section body HTML and creates canonical
   wrappers, but OCR-heavy/manually drafted titles may still need review.
3. Review the resulting chapter/topic titles for the specific motorcycle:
   - Verify motor type (ICE/EV), cooling, fuel system (carb/EFI), ABS, final
     drive (chain/belt/shaft), CVT/DCT and special parts.
   - Add/keep only applicable conditional chapters/topics; omit chapters with
     no relevant topics.
   - Place manufacturer-specific/special systems in the closest standard
     chapter as described in the profile matrix.
   - Confirm every source section with body content is represented and every
     figure/table/warning/source-page badge is retained.
4. If a manual has heavy OCR garbage or missing chapter/topic mapping, make
   targeted edits to its `manual.json` + `content.html` following Section 2–4,
   keeping technical values and procedure order untouched. Never invent text.
5. Rebuild and validate:
   ```bash
   python3 scripts/build-service-manuals.py
   python3 scripts/test-build-service-manuals.py
   ```
6. Commit the manual package, `data/service-manuals.json`,
   `data/search-index.json`, and `sitemap-manuals.xml` together.

### Acceptance checklist

- [ ] Chapter titles/order match the canonical table; only present chapters appear.
- [ ] Every chapter has ≥1 content-bearing topic; no empty chapter.
- [ ] Every topic is H2 Title Case; `h3` only for subtopics.
- [ ] No page numbers, PDF filenames, section/chapter numbering, ALL CAPS noise
      or duplicate generic titles in the menu.
- [ ] Figures/tables/images and source-page references are preserved.
- [ ] Conditional chapters/topics match the motorcycle profile.
- [ ] `manual.json`, `data/service-manuals.json`, `content.html` and generated
      reader agree.
- [ ] `build-service-manuals.py` and its tests pass.

---

## 6. Reference implementation

`scripts/standardize-manuals.py` implements this template for the published
library. Its constants (`CHAPTERS`, `KEYWORDS`, `TITLE_ALIASES`, `GENERIC_SUB`,
`QUICK_REFERENCE_GROUPS`) are the executable source of truth if this document and
the script ever diverge.

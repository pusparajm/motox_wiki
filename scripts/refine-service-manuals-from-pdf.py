#!/usr/bin/env python3
"""Refine a published service-manual package using its source PDF as reference.

Unlike the deterministic HTML cleanup pass, this script re-reads the source
PDF with docforge's layout extraction (fixed column reading order, page headers
removed, 140-dpi OCR fallback), then rebuilds each existing section's body while
keeping the wiki package's section IDs, chapter wrappers, source-page badges
and metadata.  Figures/tables are re-cropped from the PDF, figure/table source
labels use the PDF's printed page numbers, and section titles that were garbled
by the first OCR pass are repaired from the new PDF headings.

Run with the document_digitizer virtualenv (PyMuPDF/OpenCV/Pillow):
  /home/sunny/motox/document_digitizer/.venv/bin/python \
      scripts/refine-service-manuals-from-pdf.py --manual <id> --apply
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
import re
import shutil
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SIBLING = ROOT.parent / "document_digitizer"
if str(SIBLING) not in sys.path:
    sys.path.insert(0, str(SIBLING))

from bs4 import BeautifulSoup, NavigableString, Tag  # noqa: E402
from PIL import Image  # noqa: E402

DEFAULT_PDF_DIR = Path("/run/media/sunny/E/manuals/Service Manuals")

# Curated technical words allowed in titles and used when checking for garbled OCR.
TITLE_ALLOW = {
    "abs", "ac", "dc", "ecu", "efi", "dfi", "dtc", "led", "tci", "cdi", "imu",
    "can", "cvt", "dct", "ohv", "dohc", "sohc", "rpm", "ps", "hp", "kg", "nm",
    "mm", "cc", "uk", "us", "usa", "eu", "sea", "cal", "vin", "zx", "rr", "yz",
    "rmz", "atv", "tps", "map", "iac", "ect", "iat", "ckp", "fim", "krt", "st4s",
    "sport", "superbike", "motocross", "enduro", "atv", "quad", "scooter",
    "motor", "motorcycle", "motorcycles", "engine", "gearbox", "clutch",
    "carburettor", "carburetor", "tyre", "tyres", "tire", "tires", "brake",
    "brakes", "suspension", "fork", "forks", "shock", "absorber", "swingarm",
    "wiring", "harness", "relay", "fuse", "fuses", "battery", "starter",
    "stator", "rotor", "flywheel", "magneto", "regulator", "rectifier",
    "radiator", "coolant", "thermostat", "hose", "hoses", "pump", "oil",
    "filter", "strainer", "spark", "plug", "plugs", "injector", "injectors",
    "throttle", "body", "valve", "valves", "cylinder", "cylinders", "piston",
    "pistons", "ring", "rings", "crankshaft", "crankcase", "camshaft",
    "camshafts", "chain", "sprocket", "sprockets", "axle", "sprocket", "frame",
    "fairing", "fairings", "fender", "fenders", "mudguard", "seat", "seats",
    "tank", "handlebar", "handlebars", "lever", "levers", "cable", "cables",
    "grip", "grips", "mirror", "mirrors", "wheel", "wheels", "rim", "rims",
    "spoke", "spokes", "hub", "bearing", "bearings", "seal", "seals", "gasket",
    "gaskets", "bolt", "bolts", "nut", "nuts", "screw", "screws", "washer",
    "washers", "pin", "pins", "clip", "clips", "circlip", "circlips",
    "tool", "tools", "torque", "specification", "specifications", "data",
}
CURATED_SECTION_TITLES = {
    "ducati-998-s-2002-be38f4c5-service": {
        "ch01-overview": "General Summary & Index",
        "ch01-generalita": "General Information",
        "ch01-informazioni-sul": "Model-Specific Information",
        "ch01-caratteristiche-tecniche": "Specifications",
        "ch01-use-and-maintenance": "Use and Maintenance",
        "ch01-vestizione": "Fairing",
        "ch01-comandi-disposizione": "Controls - Devices",
        "ch01-coolant-radiator": "Cooling System",
        "ch01-mobile-mobile-27": "Engine Overhaul & Diagnostics",
        "ch01-imipianto-di-alimentazione": "General Information, Maintenance & Chassis",
        "ch01-breather-t": "Fuel & Injection Systems",
    },
}

SMALL_WORDS = {"and", "or", "of", "the", "to", "for", "in", "on", "with", "at", "by", "from", "a", "an", "as"}
ACRONYMS = {"abs", "ac", "dc", "ecu", "efi", "dfi", "dtc", "led", "tci", "cdi", "imu", "can", "cvt", "dct", "ohv", "dohc", "sohc", "rpm", "ps", "uk", "us", "usa", "eu", "vin", "zx", "rr", "yz", "atv", "tps", "map"}


def norm_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def norm_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def plain_html(value: str) -> str:
    return norm_text(BeautifulSoup(value or "", "html.parser").get_text(" ", strip=True))


def words_of(value: str) -> list[str]:
    return re.findall(r"[A-Za-z]+(?:[-'][A-Za-z]+)*", value or "")


def title_case(value: str) -> str:
    """Title-case an ALL-CAPS PDF heading, preserving acronyms/codes."""
    value = re.sub(r"\s+", " ", value).strip(" _|:;.-—–")
    if not value:
        return value
    if not value.isupper():
        return value
    tokens = re.split(r"(\s+|/|\(|\))", value)
    out: list[str] = []
    word_index = 0
    for token in tokens:
        if not token or token.isspace() or token in "/()":
            out.append(token)
            continue
        if any(ch.isdigit() for ch in token) or token.lower().strip("-") in ACRONYMS:
            out.append(token)
            continue
        pieces = re.split(r"([-–—])", token)
        capped = []
        for piece in pieces:
            if not piece or piece in "-–—":
                capped.append(piece)
                continue
            low = piece.lower()
            if word_index > 0 and low in SMALL_WORDS:
                capped.append(low)
            else:
                capped.append(low[:1].upper() + low[1:])
            word_index += 1
        out.append("".join(capped))
    result = "".join(out)
    result = re.sub(r"\s+", " ", result).strip()
    return result


def word_dict() -> set[str]:
    result = set(TITLE_ALLOW)
    for path in ("/usr/share/dict/words", "/usr/share/dict/american-english", "/usr/share/dict/british-english"):
        p = Path(path)
        if p.exists():
            for w in p.read_text(errors="ignore").splitlines():
                w = w.strip().lower()
                if w.isalpha():
                    result.add(w)
    return result


DICT_WORDS = word_dict()


def title_needs_fix(title: str) -> bool:
    if re.search(r"[=*_#|<>\[\]{}~`]", title or ""):
        return True
    for w in words_of(title):
        wl = w.lower()
        if wl in DICT_WORDS or wl in TITLE_ALLOW:
            continue
        if any(ch.isdigit() for ch in w) or w.isupper() and len(w) <= 6:
            continue
        return True
    return False


def decode_legacy_title(value: str) -> str:
    """Decode legacy code-31 shifted title strings used by some PDF exports."""
    out: list[str] = []
    for ch in value:
        code = ord(ch)
        if "a" <= ch <= "z":
            code = ord(ch.upper())
        if 1 <= code <= 95:
            out.append(chr(code + 31))
        else:
            out.append(ch)
    decoded = "".join(out)
    # Insert spaces at CamelCase boundaries and replace punctuation glitches.
    decoded = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", decoded)
    decoded = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", decoded)
    decoded = re.sub(r"\s*[?|]+\s*", " ", decoded)
    return norm_text(decoded)


def legacy_title_tokens(title: str) -> set[str]:
    raw = set(re.findall(r"[a-z]+", (title or "").lower()))
    decoded = decode_legacy_title(title or "")
    decoded_tokens = set(re.findall(r"[a-z]+", decoded.lower()))
    # Ignore tokens that still look like the undecoded prefix.
    decoded_tokens = {t for t in decoded_tokens if len(t) >= 2}
    return raw | decoded_tokens


def clean_legacy_title(title: str) -> str | None:
    decoded = decode_legacy_title(title)
    if not decoded or not re.fullmatch(r"[A-Za-z0-9 &()/.,:+-]+", decoded):
        return None
    words = [w for w in re.findall(r"[A-Za-z]{2,}", decoded)]
    if len(words) < 2:
        return None
    known = sum(1 for w in words if w.lower() in DICT_WORDS or w.lower() in SMALL_WORDS)
    if known / len(words) < 0.75:
        return None
    return decoded


def clean_malformed_title(title: str) -> str | None:
    """Conservative cleanup for obviously malformed section titles."""
    original = norm_text(title)
    if not original:
        return None
    t = original
    # Keep an explicit leading make/region tag such as [RT].
    tag = ""
    m = re.match(r"^(\[[A-Z0-9 /-]{1,12}\])\s*(.*)$", t)
    if m:
        tag, t = m.group(1) + " ", m.group(2)
    t = re.sub(r'^[\s\\/|()\[\]{}@©®™"\'“”‘’~*+=_\-—–.,:;]+', "", t).strip()
    t = re.sub(r"\s*\\\s*[@&]?\s*", " / ", t)
    t = re.sub(r"\s*[@©®™]\s*", " ", t)
    t = re.sub(r"\s*={2,}\s*", " / ", t)
    t = re.sub(r"\s*[-–—]{2,}\s*", " / ", t)
    t = re.sub(r"\s*[\]\[]\s*", " ", t)
    t = re.sub(r"\s+([,.;:])", r"\1", t)
    t = re.sub(r"^[\s/|:,;.\-]+", "", t).strip()
    t = t.strip()
    if not t or not re.search(r"[A-Za-z]", t):
        return None
    # Remove a trailing unmatched quote / stray single-character symbol.
    t = re.sub(r'\s+["\'“”‘’`]+$', "", t).strip()
    t = re.sub(r"\s+[a-zA-Z]$", "", t).strip()
    if t == original:
        return None
    if not t:
        return None
    # Avoid returning a fragment that is too short to be a title.
    if len(t) < 3:
        return None
    return tag + t


def title_looks_clean(value: str) -> bool:
    if not value or re.search(r"[\x00-\x1f\x7f-\x9f]", value):
        return False
    words = re.findall(r"[A-Za-z]{2,}", value)
    if not words:
        return False
    if not any(len(w) >= 4 for w in words):
        return False
    unknown = [
        w for w in words
        if w.lower() not in DICT_WORDS
        and w.lower() not in TITLE_ALLOW
        and not (w.isupper() and len(w) <= 5)
    ]
    return not unknown


def build_pdf_index(pdf_dir: Path, manual_map: dict[str, dict[str, Any]]) -> dict[str, list[Path]]:
    index: dict[str, list[Path]] = {}
    roots = [pdf_dir]
    for extra in (SIBLING / "input",):
        if extra.is_dir():
            roots.append(extra)
    seen: set[str] = set()
    for root in roots:
        if not root.is_dir():
            continue
        for dp, _dn, fn in os.walk(root):
            for f in fn:
                if f.lower().endswith(".pdf"):
                    p = Path(dp) / f
                    if str(p) in seen:
                        continue
                    seen.add(str(p))
                    index.setdefault(f.lower(), []).append(p)
    # mapping CSVs can point to PDFs outside the scanned directory
    for rel in ("scripts/wiki_mapping_review.csv", "scripts/wiki_model_map.csv"):
        p = SIBLING / rel
        if not p.exists():
            continue
        import csv
        with p.open(encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                sp = (row.get("source_pdf") or "").strip()
                if not sp:
                    continue
                q = Path(sp)
                if not q.is_absolute():
                    q = Path("/run/media/sunny/E/manuals") / sp
                if q.is_file():
                    index.setdefault(q.name.lower(), []).append(q)
    return index


def resolve_pdf(manual_meta: dict[str, Any], manual_id: str, index: dict[str, list[Path]]) -> Path | None:
    source = Path(str(manual_meta.get("source") or "")).name
    candidates = index.get(source.lower(), [])
    if not candidates:
        # Some generated sources use the manual id as the filename.
        alt = f"{manual_id}.pdf"
        candidates = index.get(alt.lower(), [])
    if not candidates:
        return None
    # Prefer the path matching the manufacturer folder, otherwise first.
    maker = str(manual_meta.get("manufacturer") or "").lower().replace("-", "")
    if maker:
        for c in candidates:
            if maker in str(c).lower().replace("-", ""):
                return c
    return candidates[0]


def atomic_write(path: Path, text: str) -> None:
    import tempfile
    import stat
    mode = stat.S_IMODE(path.stat().st_mode)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix="." + path.name + ".", suffix=".tmp")
    tmp_path = Path(tmp)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def load_cleaner():
    script = ROOT / "scripts" / "clean-service-manuals.py"
    spec = importlib.util.spec_from_file_location("clean_service_manuals", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    bigrams = ROOT / "scripts" / "data" / "service-manual-bigrams.json.gz"
    mod.load_bigrams(bigrams)
    return mod


def extract_reference(pdf: Path, manual_id: str, work_root: Path, args: argparse.Namespace, book_title: str):
    from docforge.config import BookConfig
    from docforge.pipeline import extract_pdf
    work = work_root / manual_id
    work.mkdir(parents=True, exist_ok=True)
    input_pdf = pdf
    if not args.no_copy:
        copied = work / "source.pdf"
        if not copied.exists() or copied.stat().st_size != pdf.stat().st_size:
            shutil.copyfile(pdf, copied)
        input_pdf = copied
    cfg = BookConfig(
        title=book_title or manual_id,
        ocr_dpi=args.ocr_dpi,
        figure_dpi=args.figure_dpi,
        workers=args.workers,
        force_ocr=bool(args.force_ocr),
        ocr_language=args.ocr_language,
    )
    started = time.time()
    pages, meta = extract_pdf(str(input_pdf), str(work), cfg, resume=args.resume)
    return pages, work, meta, round(time.time() - started, 1)


def element_text(el: dict[str, Any]) -> str:
    return norm_text(el.get("text") or plain_html(el.get("html") or ""))


def tokens_for(text: str) -> Counter[str]:
    return Counter(w.lower() for w in re.findall(r"[A-Za-z]{2,}", text or ""))


def is_title_candidate(el: dict[str, Any]) -> bool:
    kind = el.get("kind")
    if kind in ("figure", "table", "list", "callout"):
        return False
    text = element_text(el)
    if not text or len(text) > 100:
        return False
    if kind == "heading":
        return True
    if len(text.split()) <= 12 and text.upper() == text and any(c.isalpha() for c in text):
        return True
    return False


def assign_page_elements(
    page_no: int,
    elements: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    old_sections: dict[str, dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Assign elements from a shared source page to the sections using it."""
    if not candidates:
        return {}
    if len(candidates) == 1:
        sid = candidates[0]["id"]
        return {sid: [dict(el, _page=page_no) for el in elements]}
    # Score each element against each candidate section's old body + title.
    sec_tokens: list[Counter[str]] = []
    sec_title_tokens: list[set[str]] = []
    for sec in candidates:
        info = old_sections[sec["id"]]
        body_text = info["old_text"]
        bad_ctrl = sum(1 for ch in body_text if ord(ch) < 32 and ch not in "\n\r\t")
        legacy_body = bool(body_text) and bad_ctrl / max(1, len(body_text)) > 0.002
        body = Counter() if legacy_body else tokens_for(body_text)
        title_tokens = legacy_title_tokens(info["title"])
        title = Counter({w: 1 for w in title_tokens})
        combined = body.copy()
        for word, count in title.items():
            combined[word] += count * 3
        # For a title heading, old title match should dominate.
        sec_tokens.append(combined)
        sec_title_tokens.append(title_tokens)
    scores: list[list[int]] = []
    for el in elements:
        txt = element_text(el)
        tok = tokens_for(txt)
        row = []
        for i, sec in enumerate(candidates):
            overlap = sum((tok & sec_tokens[i]).values())
            score = overlap
            if is_title_candidate(el):
                old_key = norm_key(sec["title"])
                new_key = norm_key(txt)
                if old_key and (old_key == new_key or old_key in new_key or new_key in old_key):
                    score += 12
                elif overlap >= 1:
                    score += 3
                heading_tokens = set(re.findall(r"[a-z]+", txt.lower()))
                title_overlap = len(heading_tokens & sec_title_tokens[i])
                if title_overlap:
                    score += title_overlap * 5
            row.append(score)
        scores.append(row)
    n = len(elements)
    k = len(candidates)
    # DP partition into k contiguous segments; allow empty only when no evidence.
    neg = -10**9
    dp = [[neg] * (n + 1) for _ in range(k + 1)]
    back = [[0] * (n + 1) for _ in range(k + 1)]
    dp[0][0] = 0
    prefix = [[0] * (n + 1) for _ in range(k)]
    for s in range(k):
        for j in range(1, n + 1):
            prefix[s][j] = prefix[s][j - 1] + scores[j - 1][s]
    for s in range(1, k + 1):
        for j in range(n + 1):
            best = neg
            best_i = 0
            for i in range(j + 1):
                if dp[s - 1][i] == neg:
                    continue
                val = dp[s - 1][i] + prefix[s - 1][j] - prefix[s - 1][i]
                if i == j and old_sections[candidates[s - 1]["id"]]["old_text"].strip():
                    val -= 1
                if val >= best:
                    best = val
                    best_i = i
            dp[s][j] = best
            back[s][j] = best_i
    # Backtrack boundaries.
    bounds = [n]
    j = n
    for s in range(k, 0, -1):
        i = back[s][j]
        bounds.append(i)
        j = i
    bounds.reverse()  # [0, b1, b2, ..., n]
    result: dict[str, list[dict[str, Any]]] = {sec["id"]: [] for sec in candidates}
    for s, sec in enumerate(candidates):
        seg = bounds[s:s + 2]
        for el in elements[seg[0]:seg[1]]:
            result[sec["id"]].append(dict(el, _page=page_no))
    return result


TITLE_OCR_FIXES = {
    "specimcations": "Specifications",
    "specilcations": "Specifications",
    "specifcations": "Specifications",
    "specifications": "Specifications",
    "boltwasher": "Bolt / Washer",
    "outerrace": "Outer Race",
    "alternat": "Alternator",
    "gine": "Engine",
}


def format_title_from_element(text: str) -> str:
    cleaned = "".join(ch for ch in text if ch in "\t\n\r" or ord(ch) >= 32).strip()
    cleaned = re.sub(r"^[_\W]+", "", norm_text(cleaned)).strip()
    # Strip leading chapter/topic numbers (template headings do not keep them).
    cleaned = re.sub(r"^\d{1,2}\s*[.)]\s*", "", cleaned).strip()
    if cleaned.isupper():
        cleaned = re.sub(r"^\d{1,2}\s+(?=[A-Z][A-Za-z])", "", cleaned).strip()
    for wrong, right in TITLE_OCR_FIXES.items():
        cleaned = re.sub(r"\b" + re.escape(wrong) + r"\b", right, cleaned, flags=re.I)
    # Remove unmatched quote/bracket debris around OCR section headings.
    cleaned = cleaned.strip(" _|\t")
    if cleaned.count('"') % 2 == 1 and cleaned.endswith('"'):
        cleaned = cleaned[:-1].rstrip()
    if cleaned.startswith(("“", "”", "'", "‘", "’")) and (cleaned.count("“") + cleaned.count("”")) % 2 == 1:
        cleaned = cleaned[1:].lstrip()
    if cleaned.isupper():
        return title_case(cleaned)
    return cleaned


def make_figure_html(
    soup: BeautifulSoup,
    el: dict[str, Any],
    chapter_title: str,
    caption_prefix: int,
    fig_no: int,
    page_label: str,
) -> Tag:
    img = el.get("image")
    src_name = str(img)
    stem = Path(src_name).stem
    webp_name = stem + ".webp"
    fig = soup.new_tag("figure")
    fig["class"] = ["doc-figure"]
    im = soup.new_tag("img")
    im["src"] = f"assets/figures/{webp_name}"
    im["alt"] = f"{chapter_title} illustration"
    im["loading"] = "lazy"
    im["decoding"] = "async"
    crop_path = Path(el.get("_work_figures", "")) / src_name if el.get("_work_figures") else None
    if crop_path and crop_path.exists():
        try:
            with Image.open(crop_path) as pic:
                im["width"] = str(pic.width)
                im["height"] = str(pic.height)
        except Exception:
            pass
    fig.append(im)
    cap = soup.new_tag("figcaption")
    cap.string = f"Figure {caption_prefix}.{fig_no} · {page_label}"
    fig.append(cap)
    return fig


def make_table_html(
    soup: BeautifulSoup,
    el: dict[str, Any],
    caption_prefix: int,
    table_no: int,
    page_label: str,
) -> Tag:
    fig = soup.new_tag("figure")
    fig["class"] = ["table-figure"]
    wrap = soup.new_tag("div")
    wrap["class"] = ["table-wrap"]
    inner = BeautifulSoup(el.get("html") or "", "html.parser")
    for child in list(inner.contents):
        wrap.append(child)
    fig.append(wrap)
    cap = soup.new_tag("figcaption")
    cap.string = f"Table {caption_prefix}.{table_no} · {page_label}"
    fig.append(cap)
    return fig


def replace_section_body(sec_dom: Tag, new_nodes: list[Tag]) -> None:
    # Keep h2 and source-page span; drop old body children.
    keep = []
    for child in list(sec_dom.children):
        if isinstance(child, Tag) and child.name == "h2":
            keep.append(child)
        elif isinstance(child, Tag) and "source-page" in (child.get("class") or []):
            keep.append(child)
        elif isinstance(child, NavigableString) and not str(child).strip():
            pass
    sec_dom.clear()
    for k in keep:
        sec_dom.append(k.extract())
    for node in new_nodes:
        sec_dom.append(node)


def refine_manual(
    manual_id: str,
    args: argparse.Namespace,
    pdf_index: dict[str, list[Path]],
    work_root: Path,
    cleaner_mod,
) -> dict[str, Any]:
    pkg = ROOT / "manuals" / manual_id
    content_path = pkg / "content.html"
    meta_path = pkg / "manual.json"
    if not content_path.exists() or not meta_path.exists():
        return {"id": manual_id, "status": "ERROR", "errors": ["package not found"]}
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    pdf = Path(args.pdf) if args.pdf else resolve_pdf(meta, manual_id, pdf_index)
    if pdf is None:
        return {"id": manual_id, "status": "SKIP", "errors": ["source PDF not found"]}
    if not pdf.is_file():
        return {"id": manual_id, "status": "SKIP", "errors": [f"source PDF missing: {pdf}"]}

    original = content_path.read_text(encoding="utf-8")
    pages, work, ext_meta, ext_seconds = extract_reference(pdf, manual_id, work_root, args, meta.get("title") or manual_id)
    max_page = max(pages.keys()) + 1 if pages else 0

    soup = BeautifulSoup(original, "html.parser")
    chapters_dom = soup.select("section.chapter")
    chapters_meta = meta.get("chapters") or []
    if len(chapters_dom) != len(chapters_meta):
        return {"id": manual_id, "status": "ERROR", "errors": [f"chapter count mismatch DOM={len(chapters_dom)} json={len(chapters_meta)}"]}

    # Map every wiki section id to DOM + metadata + old body text.
    old_sections: dict[str, dict[str, Any]] = {}
    ordered_sections: list[dict[str, Any]] = []
    for ci, (ch_dom, ch_meta) in enumerate(zip(chapters_dom, chapters_meta)):
        for sec_dom in ch_dom.select("section.section"):
            sid = sec_dom.get("id", "")
            h2 = sec_dom.find("h2")
            old_title = norm_text(h2.get_text(" ", strip=True)) if h2 else ""
            if not old_title:
                smeta = next((s for s in (ch_meta.get("sections") or []) if s.get("id") == sid), None)
                old_title = (smeta or {}).get("title", sid)
            body_text = " ".join(
                norm_text(x.get_text(" ", strip=True))
                for x in sec_dom.find_all(recursive=False)
                if isinstance(x, Tag) and x.name != "h2" and "source-page" not in (x.get("class") or [])
            )
            old_headings = set()
            for h in sec_dom.find_all(["h3", "h4"]):
                ht = norm_text(h.get_text(" ", strip=True))
                if ht and len(ht) <= 100:
                    old_headings.add(norm_key(ht))
            info = {
                "old_headings": old_headings,
                "id": sid,
                "dom": sec_dom,
                "h2": h2,
                "chapter_index": ci,
                "chapter_dom": ch_dom,
                "chapter_meta": ch_meta,
                "title": old_title,
                "old_text": body_text,
                "source_pages": [],
                "elements": [],
                "title_changed": False,
            }
            # Prefer sourcePages from manual.json metadata.
            smeta = next((s for s in (ch_meta.get("sections") or []) if s.get("id") == sid), None)
            if smeta and smeta.get("sourcePages"):
                info["source_pages"] = [int(x) for x in smeta["sourcePages"]]
            else:
                badge = sec_dom.find("span", class_="source-page")
                if badge and badge.get("data-source"):
                    info["source_pages"] = [int(x) for x in re.findall(r"\d+", badge.get("data-source"))]
            old_sections[sid] = info
            ordered_sections.append(info)

    # Assign every extracted page to the section(s) that reference it.
    page_to_sections: dict[int, list[dict[str, Any]]] = {}
    for info in ordered_sections:
        for p in info["source_pages"]:
            page_to_sections.setdefault(p, []).append(info)
    by_section: dict[str, list[dict[str, Any]]] = {info["id"]: [] for info in ordered_sections}
    warning_pages: list[int] = []
    for p in sorted(page_to_sections):
        page = pages.get(p - 1)
        if not page:
            warning_pages.append(p)
            continue
        elements = page.get("elements") or []
        # attach page number to each element
        elements = [dict(el) for el in elements]
        assignment = assign_page_elements(p, elements, page_to_sections[p], old_sections)
        for sid, els in assignment.items():
            by_section[sid].extend(els)

    work_figures = work / "figures"
    # Build new HTML for every section, with chapter-level counters.
    title_changes: list[dict[str, str]] = []
    needed_figures: dict[str, Path] = {}
    new_section_nodes: dict[str, list[Tag]] = {}
    new_section_titles: dict[str, str] = {}
    chapter_state: dict[int, dict[str, Any]] = {}
    for info in ordered_sections:
        ci = info["chapter_index"]
        ch_meta = info["chapter_meta"]
        if ci not in chapter_state:
            chapter_state[ci] = {"f": 0, "t": 0, "prefix": None, "start": ch_meta.get("sourcePageStart")}
        state = chapter_state[ci]
        els = by_section.get(info["id"], [])
        # Decide section title handling from the first title-like element.
        title_consumed = False
        if els:
            first_idx = None
            for idx, el in enumerate(els):
                if el.get("kind") in ("figure", "table"):
                    continue
                first_idx = idx
                break
            list_title_candidate = False
            if first_idx is not None and els[first_idx].get("kind") == "list" and title_needs_fix(info["title"]):
                frag = BeautifulSoup(els[first_idx].get("html") or "", "html.parser")
                lis = frag.find_all("li")
                if len(lis) == 1:
                    ltxt = norm_text(lis[0].get_text(" ", strip=True))
                    if ltxt and len(ltxt) <= 90 and len(ltxt.split()) <= 10 and not ltxt.endswith((".", ",", ";")):
                        cand_raw = ltxt
                        cand_title = format_title_from_element(cand_raw)
                        list_title_candidate = True
                        if not re.search(r"[\x00-\x1f\x7f-\x9f]", cand_raw) and "\ufffd" not in cand_raw:
                            old_key = norm_key(info["title"]); new_key = norm_key(cand_title)
                            old_tokens = set(re.findall(r"[a-z]+", info["title"].lower()))
                            new_tokens = set(re.findall(r"[a-z]+", cand_title.lower()))
                            leg_tokens = legacy_title_tokens(info["title"])
                            if cand_title and title_looks_clean(cand_title) and (old_tokens & new_tokens or leg_tokens & new_tokens):
                                new_section_titles[info["id"]] = cand_title
                                title_consumed = True
                        if title_consumed:
                            els = els[:first_idx] + els[first_idx + 1:]
                        first_idx = None
            if not list_title_candidate and first_idx is not None and is_title_candidate(els[first_idx]):
                cand_raw = element_text(els[first_idx])
                cand_title = format_title_from_element(cand_raw)
                if re.search(r"[\x00-\x1f\x7f-\x9f]", cand_raw) or "\ufffd" in cand_raw:
                    cand_title = ""
                old_key = norm_key(info["title"])
                new_key = norm_key(cand_title)
                old_tokens = set(re.findall(r"[a-z]+", info["title"].lower()))
                leg_tokens = legacy_title_tokens(info["title"])
                new_tokens = set(re.findall(r"[a-z]+", cand_title.lower()))
                if not cand_title or not old_key:
                    pass
                elif old_key and old_key == new_key:
                    title_consumed = True
                elif title_needs_fix(info["title"]) and title_looks_clean(cand_title) and (old_tokens & new_tokens or leg_tokens & new_tokens):
                    new_section_titles[info["id"]] = cand_title
                    title_consumed = True
                elif title_needs_fix(info["title"]) and title_looks_clean(cand_title) and new_key and old_tokens and old_tokens <= new_tokens and len(new_tokens) > len(old_tokens):
                    new_section_titles[info["id"]] = cand_title
                    title_consumed = True
                elif title_needs_fix(info["title"]):
                    fallback = clean_legacy_title(info["title"])
                    if not fallback:
                        fallback = clean_malformed_title(info["title"])
                    if fallback and title_looks_clean(fallback) and norm_key(fallback) != old_key:
                        new_section_titles[info["id"]] = fallback
            if title_consumed and first_idx is not None:
                els = els[:first_idx] + els[first_idx + 1:]
            elif title_needs_fix(info["title"]) and info["id"] not in new_section_titles:
                fallback = clean_legacy_title(info["title"])
                if not fallback:
                    fallback = clean_malformed_title(info["title"])
                old_key = norm_key(info["title"])
                if fallback and title_looks_clean(fallback) and norm_key(fallback) != old_key:
                    new_section_titles[info["id"]] = fallback
        if not els:
            # Nothing extracted for this section; keep original content as fallback.
            new_section_nodes[info["id"]] = None
            continue
        nodes: list[Tag] = []
        for el in els:
            kind = el.get("kind")
            page_no = int(el.get("_page") or 0)
            page = pages.get(page_no - 1, {})
            for k in ("chapter_hint",):
                if state["prefix"] is None and page.get(k) is not None:
                    try:
                        state["prefix"] = int(page[k])
                    except Exception:
                        pass
            # Figure/table numbering prefix.
            if state["prefix"] is None:
                state["prefix"] = int(info["chapter_dom"].get("data-chapter") or 0)
            page_label = page.get("printed_page")
            if not page_label:
                if state["prefix"] and state["start"]:
                    page_label = f"{state['prefix']}-{max(1, page_no - int(state['start']) + 1)}"
                else:
                    page_label = f"p. {page_no}"
            if kind == "figure" and el.get("image"):
                src = Path(el["image"])
                # figure files live in work/figures
                crop = work_figures / src.name
                if not crop.exists():
                    continue
                el["_work_figures"] = str(work_figures)
                state["f"] += 1
                nodes.append(make_figure_html(soup, el, ch_meta.get("title") or "", state["prefix"], state["f"], page_label))
                needed_figures[src.stem] = crop
            elif kind == "table" and el.get("html"):
                state["t"] += 1
                nodes.append(make_table_html(soup, el, state["prefix"], state["t"], page_label))
            elif kind == "callout":
                raw = el.get("html") or ""
                label_match = re.search(r"NOTE|NOTICE|WARNING|CAUTION|DANGER", el.get("label") or element_text(el), re.I)
                label = (label_match.group(0).upper() if label_match else "NOTE")
                severity = label.lower()
                body_html = re.sub(r'<span class="callout-label">.*?</span>\s*', "", raw, flags=re.S | re.I)
                body_html = re.sub(r"^\s*[|:;.\-—]+\s*", "", body_html)
                div = soup.new_tag("div")
                div["class"] = ["callout", severity]
                span = soup.new_tag("span")
                span["class"] = ["callout-label"]
                span.string = label
                div.append(span)
                if body_html.strip():
                    div.append(NavigableString(" "))
                    body_frag = BeautifulSoup(body_html, "html.parser")
                    for child in list(body_frag.contents):
                        div.append(child)
                nodes.append(div)
            elif kind == "heading" or (
                kind not in ("list", "figure", "table")
                and len(element_text(el)) <= 90
                and norm_key(element_text(el)) in info.get("old_headings", set())
                and not re.search(r"[.,;]$", element_text(el))
            ):
                h3 = soup.new_tag("h3")
                inner = BeautifulSoup(el.get("html") or plain_html(element_text(el)), "html.parser")
                for child in list(inner.contents):
                    h3.append(child)
                nodes.append(h3)
            else:
                html = el.get("html") or ""
                text = element_text(el)
                if not text:
                    continue
                if kind == "list" and ("<ul" in html or "<ol" in html):
                    frag = BeautifulSoup(html, "html.parser")
                    for child in list(frag.contents):
                        if isinstance(child, Tag):
                            nodes.append(child.extract())
                    continue
                p = soup.new_tag("p")
                inner = BeautifulSoup(html or plain_html(text), "html.parser")
                for child in list(inner.contents):
                    p.append(child)
                nodes.append(p)
        new_section_nodes[info["id"]] = nodes

    curated_titles = CURATED_SECTION_TITLES.get(manual_id, {})
    if curated_titles:
        for info in ordered_sections:
            suffix = info["id"].rsplit("--", 1)[-1]
            if suffix in curated_titles and info["title"] != curated_titles[suffix]:
                new_section_titles[info["id"]] = curated_titles[suffix]

    # Build the new content HTML: update section bodies and titles.
    new_soup = BeautifulSoup(original, "html.parser")
    for info in ordered_sections:
        sec_dom = new_soup.find("section", class_="section", id=info["id"])
        if sec_dom is None:
            continue
        if info["id"] in new_section_titles:
            new_title = new_section_titles[info["id"]]
            h2 = sec_dom.find("h2")
            if h2 is not None:
                # Preserve class; replace heading text only.
                h2.string = new_title
            title_changes.append({"id": info["id"], "old": info["title"], "new": new_title})
            info["title"] = new_title
        nodes = new_section_nodes.get(info["id"])
        if nodes is not None:
            replace_section_body(sec_dom, nodes)

    new_html = str(new_soup)
    # Apply the existing deterministic cleanup (callouts/lists/headings/spelling).
    cleanup_warnings: list[str] = []
    if not args.no_cleanup:
        cleaned, cleanup_report = cleaner_mod.transform_manual(new_html)
        try:
            errs = cleaner_mod.validate_preservation(new_html, cleaned)
        except Exception as exc:
            errs = [f"cleanup validation error: {exc}"]
        if errs:
            # The rebuilt PDF content has different list/furniture markers than
            # the old package; record cleanup differences for review instead of
            # rejecting an otherwise complete PDF-based rebuild.
            cleanup_warnings.extend(errs)
            try:
                (work / "debug_pre_cleanup.html").write_text(new_html, encoding="utf-8")
                (work / "debug_post_cleanup.html").write_text(cleaned, encoding="utf-8")
            except Exception:
                pass
        new_html = cleaned

    # Update manual.json titles for renamed sections and quick-reference topics.
    if title_changes:
        title_map = {x["id"]: x["new"] for x in title_changes}
        for ch in meta.get("chapters") or []:
            for sec in ch.get("sections") or []:
                if sec.get("id") in title_map:
                    sec["title"] = title_map[sec["id"]]

        def walk(obj):
            if isinstance(obj, dict):
                if obj.get("id") in title_map:
                    obj["title"] = title_map[obj["id"]]
                for v in obj.values():
                    walk(v)
            elif isinstance(obj, list):
                for v in obj:
                    walk(v)
        walk(meta.get("quickReference") or [])

    # Prepare figure asset conversions (media files).
    figure_writes: list[tuple[Path, Path]] = []
    for stem, crop in needed_figures.items():
        target = pkg / "assets" / "figures" / f"{stem}.webp"
        figure_writes.append((crop, target))

    # Keep basic package stats consistent with the rebuilt figure/text load.
    try:
        stat_soup = BeautifulSoup(new_html, "html.parser")
        new_figures = len(stat_soup.select("figure.doc-figure"))
        new_words = len(stat_soup.get_text(" ", strip=True).split())
        stats = meta.setdefault("stats", {})
        if new_figures:
            stats["figures"] = new_figures
        if new_words:
            stats["words"] = new_words
    except Exception:
        pass

    status = "WOULD-CHANGE" if new_html != original else "OK"
    if args.apply and status == "WOULD-CHANGE":
        # Convert referenced figures into the package's webp convention.
        for crop, target in figure_writes:
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                with Image.open(crop) as im:
                    if im.mode not in ("RGB", "RGBA"):
                        im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
                    im.save(target, "WEBP", quality=80, method=4)
            except Exception:
                pass
        atomic_write(content_path, new_html)
        atomic_write(meta_path, json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
        norm_report = pkg / "normalization-report.json"
        if norm_report.exists():
            try:
                nr = json.loads(norm_report.read_text(encoding="utf-8"))
                nr["contentBytes"] = len(new_html.encode("utf-8"))
                nr["images"] = len(BeautifulSoup(new_html, "html.parser").find_all("img"))
                atomic_write(norm_report, json.dumps(nr, indent=2, ensure_ascii=False) + "\n")
            except Exception:
                pass
        if title_changes:
            registry_path = ROOT / "data" / "service-manuals.json"
            try:
                registry = json.loads(registry_path.read_text(encoding="utf-8"))
                for entry in registry.get("manuals", []):
                    if entry.get("id") == manual_id:
                        entry["chapters"] = meta.get("chapters", [])
                        entry["quickReference"] = meta.get("quickReference", [])
                        break
                atomic_write(registry_path, json.dumps(registry, indent=2, ensure_ascii=False) + "\n")
            except Exception:
                pass
        status = "CHANGED"
    elif args.apply and status == "OK" and title_changes:
        atomic_write(meta_path, json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
        status = "CHANGED"

    old_nums = Counter(re.findall(r"\d+(?:[.,]\d+)?", BeautifulSoup(original, "html.parser").get_text(" ", strip=True)))
    new_nums = Counter(re.findall(r"\d+(?:[.,]\d+)?", BeautifulSoup(new_html, "html.parser").get_text(" ", strip=True)))
    return {
        "id": manual_id,
        "status": status,
        "pdf": str(pdf),
        "pdfPages": len(pages),
        "extractionSeconds": ext_seconds,
        "titleChanges": title_changes,
        "figuresReferenced": len(needed_figures),
        "warningPages": warning_pages,
        "numericLost": dict((old_nums - new_nums).most_common(8)),
        "numericAdded": dict((new_nums - old_nums).most_common(8)),
        "errors": [],
        "cleanupWarnings": cleanup_warnings,
        "bytesBefore": len(original),
        "bytesAfter": len(new_html),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manual", action="append", dest="manuals", required=True, help="manual id (repeatable)")
    ap.add_argument("--apply", action="store_true", help="write refined content.html/manual.json/assets")
    ap.add_argument("--pdf", default="", help="explicit source PDF override (single manual only)")
    ap.add_argument("--pdf-dir", type=Path, default=DEFAULT_PDF_DIR)
    ap.add_argument("--work-root", type=Path, default=Path("/tmp/opencode/pdf_refine"))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--ocr-dpi", type=int, default=140)
    ap.add_argument("--ocr-language", default="eng", help="Tesseract language(s), e.g. ita+eng")
    ap.add_argument("--figure-dpi", type=int, default=150)
    ap.add_argument("--resume", action="store_true", help="reuse cached extracted pages/figures")
    ap.add_argument("--no-copy", action="store_true", help="read PDF directly instead of copying it to work cache")
    ap.add_argument("--force-ocr", action="store_true", help="force Tesseract OCR even when a PDF text layer exists")
    ap.add_argument("--no-cleanup", action="store_true")
    ap.add_argument("--report", type=Path, default=None)
    args = ap.parse_args(argv)
    if args.manuals and len(args.manuals) > 1 and args.pdf:
        ap.error("--pdf can only be used with one --manual")

    cleaner_mod = load_cleaner()
    index = build_pdf_index(args.pdf_dir, {})
    started = time.time()
    results = []
    for index_no, manual_id in enumerate(args.manuals, 1):
        try:
            result = refine_manual(manual_id, args, index, args.work_root, cleaner_mod)
        except Exception as exc:
            import traceback
            result = {"id": manual_id, "status": "ERROR", "errors": [f"{type(exc).__name__}: {exc}"], "trace": traceback.format_exc()[-2000:]}
        results.append(result)
        print(f"[{index_no}/{len(args.manuals)}] {result['status']:12s} {manual_id} "
              f"pdfPages={result.get('pdfPages', 0)} figures={result.get('figuresReferenced', 0)} "
              f"titles={len(result.get('titleChanges', []))} "
              + (f"ERR={'; '.join(result.get('errors', []))[:240]}" if result.get("errors") else ""))
        sys.stdout.flush()
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({"apply": args.apply, "seconds": round(time.time() - started, 1), "results": results}, indent=2, ensure_ascii=False) + "\n")
    failures = sum(1 for r in results if r["status"] in ("ERROR",))
    print(f"Done: {len(results)} manual(s), {failures} error(s), {round(time.time() - started, 1)}s")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

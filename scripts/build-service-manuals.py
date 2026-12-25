#!/usr/bin/env python3
"""Build static service-manual readers and connect them to the public wiki.

The registries in data/ contain metadata only. Manual bodies stay in each
manuals/<id>/content.html package and are never copied into a JSON index.
"""
from __future__ import annotations

import html
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from string import Template
from typing import Any
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
ASSOCIATION_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
LANGUAGE_PATTERN = re.compile(r"^[A-Za-z]{2,20}(?:[- ][A-Za-z0-9]{1,20})*$")
LANGUAGE_TAGS = {
    "English": "en", "German": "de", "French": "fr", "Italian": "it",
    "Spanish": "es", "Dutch": "nl", "Portuguese": "pt", "Japanese": "ja",
    "Chinese": "zh", "Korean": "ko", "Russian": "ru", "Polish": "pl",
    "Czech": "cs", "Swedish": "sv", "Danish": "da", "Norwegian": "no",
    "Finnish": "fi", "Turkish": "tr", "Multilingual": "mul", "Unknown": "und",
}
RELATIONS = {"primary", "shared", "variant"}
RELATION_RANK = {"primary": 0, "shared": 1, "variant": 2}
SITE_CSS_VERSION = 15
SERVICE_MANUAL_CSS_VERSION = 14
DEFAULT_OG_IMAGE = "https://motoxref.com/images/og-default.png"
TITLE_MAX = 60
DESC_MAX = 155


def fit_title(page_title: str, suffix: str = " | MotoX Wiki", max_len: int = TITLE_MAX) -> str:
    """Return a full title no longer than ``max_len`` characters."""
    text = re.sub(r"\s+", " ", str(page_title or "")).strip()
    full = f"{text}{suffix}"
    if len(full) <= max_len:
        return full
    # Keep a full title and drop the site suffix before cutting it in half.
    if len(text) <= max_len:
        return text
    budget = max_len - len(suffix)
    if budget <= 0:
        return full[:max_len]
    trimmed = text[:budget].rstrip()
    if " " in trimmed:
        trimmed = trimmed[: trimmed.rfind(" ")].rstrip()
    trimmed = trimmed.rstrip(" ,;:-–—&/")
    return f"{trimmed}{suffix}" if trimmed else full[:max_len]


def fit_description(description: str, max_len: int = DESC_MAX) -> str:
    """Return a meta description no longer than ``max_len`` characters."""
    text = re.sub(r"\s+", " ", str(description or "")).strip()
    if len(text) <= max_len:
        return text
    window = text[:max_len]
    for sep, keep in ((". ", 1), (" · ", 0), ("; ", 0)):
        idx = window.rfind(sep)
        if idx >= 90:
            trimmed = window[: idx + keep].rstrip(" ,;:-–—&/")
            if trimmed and trimmed[-1] not in ".!?":
                trimmed += "."
            return trimmed
    trimmed = text[:max_len].rstrip()
    if " " in trimmed:
        trimmed = trimmed[: trimmed.rfind(" ")].rstrip()
    trimmed = trimmed.rstrip(" ,;:-–—&/")
    if trimmed and trimmed[-1] not in ".!?":
        trimmed = trimmed + "." if len(trimmed) < max_len else trimmed[:-1].rstrip(" ,;:-–—&/") + "…"
    return trimmed or text[:max_len]


def demote_headings(fragment: str) -> str:
    """Shift h1–h5 down one level so a manual page keeps a single H1."""
    return re.sub(
        r"<(/?)h([1-5])(\b[^>]*)>",
        lambda match: f"<{match.group(1)}h{int(match.group(2)) + 1}{match.group(3)}>",
        fragment,
    )
SITE_CSS_HREF_PATTERN = re.compile(
    r"(?P<prefix>\bhref\s*=\s*(?P<quote>[\"']))"
    r"(?P<url>[^\"'?]*css/site\.min\.css)(?:\?[^\"']*)?(?P=quote)",
    re.IGNORECASE,
)
MANUAL_SECTION_PATTERN = re.compile(
    r"^[ \t]*<section\b(?=[^>]*\bdata-service-manual-links(?=[\s=>]))[^>]*>.*?</section\s*>[ \t]*(?:\r?\n)?",
    re.IGNORECASE | re.DOTALL | re.MULTILINE,
)
SPECIFICATIONS_HEADING_PATTERN = re.compile(
    r"^[ \t]*<h2\b[^>]*>\s*Specifications\s*</h2\s*>",
    re.IGNORECASE | re.MULTILINE,
)


class BuildError(ValueError):
    """A manifest or package is not safe to publish."""


@dataclass(frozen=True)
class Manual:
    id: str
    metadata: dict[str, Any]
    package: Path


@dataclass(frozen=True)
class Association:
    id: str
    manual_id: str
    motorcycle_id: str
    relation: str
    order: int
    created_at: str
    updated_at: str


class IdCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if name.lower() == "id" and value:
                self.ids.append(value)


STATIC_TEMPLATE = Template(f"""<!DOCTYPE html>
<html lang="$language" data-theme="light">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <title>$title</title>
  <meta name="description" content="$description">
  <meta name="robots" content="index,follow,max-image-preview:large">
  <link rel="canonical" href="$canonical">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="MotoX Wiki">
  <meta property="og:title" content="$title">
  <meta property="og:description" content="$description">
  <meta property="og:url" content="$canonical">
  <meta property="og:image" content="$og_image">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="$title">
  <meta name="twitter:description" content="$description">
  <meta name="twitter:image" content="$og_image">
  <meta name="theme-color" content="#c2410c">
  <link rel="icon" href="$favicon_href" type="image/svg+xml">
  <link rel="stylesheet" href="$site_css_href" id="mx-main-css" data-mx-shield-css="$main_css_href" fetchpriority="high">
  <link rel="stylesheet" href="$service_css_href" fetchpriority="high">
  <script type="application/ld+json">$jsonld</script>
</head>
<body>
$header
$main
$footer
$scripts
</body>
</html>
""")

MANUAL_SEARCH_SCRIPT = r"""<script>
  (() => {
    const reader = document.querySelector('[data-service-manual-reader]');
    const shell = reader?.closest('.service-manual-page') || reader;
    if (!shell) return;

    const form = shell.querySelector('[data-service-manual-search-form]');
    const input = shell.querySelector('[data-service-manual-search]');
    const status = shell.querySelector('[data-service-manual-search-status]');
    const results = shell.querySelector('[data-service-manual-search-results]');
    const contents = shell.querySelector('[data-service-manual-contents]');
    if (!form || !input || !status || !results) return;

    const entries = [...(contents?.querySelectorAll('a[href^="#"]') || [])].map(link => {
      const id = decodeURIComponent(link.getAttribute('href').slice(1));
      const target = document.getElementById(id);
      return {
        id,
        title: link.dataset.serviceManualTitle || link.textContent.trim(),
        text: target?.textContent.replace(/\s+/g, ' ').trim() || ''
      };
    }).filter(entry => entry.id && document.getElementById(entry.id));

    const escapeRegExp = value => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

    function snippet(text, tokens) {
      if (!text) return '';
      const lower = text.toLowerCase();
      const positions = tokens.map(token => lower.indexOf(token)).filter(index => index >= 0);
      const first = positions.length ? Math.min(...positions) : 0;
      const start = Math.max(0, first - 55);
      const end = Math.min(text.length, start + 180);
      return `${start > 0 ? '…' : ''}${text.slice(start, end)}${end < text.length ? '…' : ''}`;
    }

    function appendHighlighted(element, text, pattern) {
      if (!pattern) {
        element.textContent = text;
        return;
      }
      const parts = text.split(pattern);
      const matcher = new RegExp(`^${pattern.source}$`, 'i');
      parts.forEach(part => {
        if (matcher.test(part)) {
          const mark = document.createElement('mark');
          mark.textContent = part;
          element.appendChild(mark);
        } else {
          element.appendChild(document.createTextNode(part));
        }
      });
    }

    function runSearch() {
      const query = input.value.trim();
      const tokens = query.toLowerCase().split(/\s+/).filter(Boolean);
      results.replaceChildren();
      results.hidden = true;

      if (!tokens.length) {
        status.textContent = 'Search headings and text in this manual.';
        return;
      }

      const matches = entries.map(entry => {
        const title = entry.title.toLowerCase();
        const text = entry.text.toLowerCase();
        if (!tokens.every(token => title.includes(token) || text.includes(token))) return null;
        const score = tokens.reduce((total, token) => total + (title.includes(token) ? 5 : 1), 0);
        return { entry, score };
      }).filter(Boolean).sort((a, b) => b.score - a.score).slice(0, 20);

      const pattern = new RegExp(`(${tokens.sort((a, b) => b.length - a.length).map(escapeRegExp).join('|')})`, 'gi');
      const list = document.createElement('ol');
      matches.forEach(({ entry }) => {
        const item = document.createElement('li');
        const link = document.createElement('a');
        link.className = 'service-manual-search-result';
        link.href = `#${encodeURIComponent(entry.id)}`;

        const title = document.createElement('strong');
        appendHighlighted(title, entry.title, pattern);
        const preview = document.createElement('span');
        appendHighlighted(preview, snippet(entry.text, tokens), pattern);
        link.append(title, preview);
        item.appendChild(link);
        list.appendChild(item);
      });

      results.appendChild(list);
      results.hidden = false;
      status.textContent = matches.length
        ? `${matches.length}${entries.length > matches.length ? '+' : ''} matching section${matches.length === 1 ? '' : 's'}.`
        : 'No matching sections found.';
    }

    form.addEventListener('submit', event => {
      event.preventDefault();
      runSearch();
    });
    input.addEventListener('input', runSearch);
    input.addEventListener('keydown', event => {
      if (event.key !== 'Escape') return;
      input.value = '';
      runSearch();
    });
    runSearch();
  })();
</script>"""


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def language_tag(value: str) -> str:
    name = str(value or "").strip()
    if name in LANGUAGE_TAGS:
        return LANGUAGE_TAGS[name]
    # HTML lang expects an ISO 639-1 two-letter code; fall back to the site
    # language rather than emitting "und"/"mul" or a three-letter code.
    return name.lower() if re.fullmatch(r"[A-Za-z]{2}", name) else "en"


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        if default is not None:
            return default
        raise BuildError(f"Missing required file: {path}")
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as exc:
        raise BuildError(f"Invalid JSON in {path}: {exc}") from exc
    except OSError as exc:
        raise BuildError(f"Could not read {path}: {exc}") from exc


def write_text_if_changed(path: Path, content: str) -> bool:
    if path.exists():
        try:
            if path.read_text(encoding="utf-8") == content:
                return False
        except OSError as exc:
            raise BuildError(f"Could not read {path}: {exc}") from exc
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    except OSError as exc:
        raise BuildError(f"Could not write {path}: {exc}") from exc
    return True


def validate_id(value: Any, label: str) -> str:
    if not isinstance(value, str) or not ID_PATTERN.fullmatch(value):
        raise BuildError(f"{label} must be a single safe path segment: {value!r}")
    if value in {".", ".."}:
        raise BuildError(f"{label} cannot be {value!r}")
    return value


def validate_association_id(value: Any, label: str) -> str:
    if not isinstance(value, str) or not ASSOCIATION_ID_PATTERN.fullmatch(value):
        raise BuildError(f"{label} must be a safe association identifier: {value!r}")
    return value


def require_object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise BuildError(f"{label} must be an object")
    return value


def require_list(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise BuildError(f"{label} must be an array")
    return value


def require_text(value: Any, label: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        suffix = "a string" if allow_empty else "a non-empty string"
        raise BuildError(f"{label} must be {suffix}")
    return value


def safe_child(parent: Path, child: str) -> Path:
    """Resolve a child without permitting symlinks or traversal outside parent."""
    resolved_parent = parent.resolve()
    candidate = (parent / child).resolve()
    try:
        candidate.relative_to(resolved_parent)
    except ValueError as exc:
        raise BuildError(f"Path escapes {parent}: {child}") from exc
    return candidate


def display_value(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return ", ".join(display_value(item) for item in value)
    if isinstance(value, dict):
        return "; ".join(
            f"{key}: {display_value(item)}"
            for key, item in value.items()
            if display_value(item)
        )
    return str(value if value is not None else "")


MANUAL_STOPWORDS = frozenset({
    "workshop", "manual", "manuals", "service", "repair", "shop",
    "pdf", "the", "and", "for",
})


def display_manual_title(metadata: dict[str, Any]) -> str:
    """Return a human-readable manual title.

    Source PDFs often carry file-style names (``BMW_K1200LT_Repair_Manual``)
    or a boilerplate title that only repeats the manufacturer. The former is
    normalised; the latter is rebuilt from the model so the title is unique.
    """
    raw = re.sub(r"[_\s]+", " ", str(metadata.get("title") or "")).strip(" -–—")
    if not raw:
        return raw
    manufacturer = str(metadata.get("manufacturer") or "").strip()
    model = str(metadata.get("model") or "").strip()
    words = re.findall(r"[a-z0-9]+", raw.lower())
    brand_tokens = set(re.findall(r"[a-z0-9]+", manufacturer.lower()))
    informative = [w for w in words if w not in MANUAL_STOPWORDS and w not in brand_tokens]
    if not informative and manufacturer and model:
        years = str(metadata.get("years") or "").strip()
        year_suffix = "" if years.lower() in {"", "unknown", "-", "—", "–"} else f" ({years})"
        return f"{manufacturer} {model} Workshop Manual{year_suffix}"
    return raw


def manual_word_set(manual: "Manual") -> set[str]:
    """Unique-word fingerprint of a manual's visible text."""
    try:
        raw = (manual.package / "content.html").read_text(encoding="utf-8")
    except OSError:
        return set()
    return set(re.findall(r"[a-z0-9]+", re.sub(r"<[^>]+>", " ", raw).lower()))


def duplicate_manual_targets(manuals: list["Manual"]) -> dict[str, str]:
    """Map duplicate manual ids to the canonical manual id for their source.

    Copies are matched by their visible text, not just metadata, because the
    same PDF has been ingested more than once under different file names.
    """
    parent = {manual.id: manual.id for manual in manuals}

    def find(item: str) -> str:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(left: str, right: str) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    buckets: dict[tuple[Any, ...], list[Manual]] = {}
    for manual in manuals:
        stats = manual.metadata.get("stats") or {}
        if not stats.get("pages"):
            continue
        key = (
            str(manual.metadata.get("manufacturer") or "").strip().lower(),
            stats.get("pages"), stats.get("chapters"), stats.get("sections"),
        )
        buckets.setdefault(key, []).append(manual)

    for items in buckets.values():
        if len(items) < 2:
            continue
        prints = {manual.id: manual_word_set(manual) for manual in items}
        for index, left in enumerate(items):
            for right in items[index + 1:]:
                if find(left.id) == find(right.id):
                    continue
                left_print, right_print = prints[left.id], prints[right.id]
                if not left_print or not right_print:
                    continue
                overlap = len(left_print & right_print) / len(left_print | right_print)
                if overlap >= 0.97:
                    union(left.id, right.id)

    groups: dict[str, list[Manual]] = {}
    for manual in manuals:
        groups.setdefault(find(manual.id), []).append(manual)

    targets: dict[str, str] = {}
    for items in groups.values():
        if len(items) < 2:
            continue
        primary = min(items, key=lambda item: (len(item.id), item.id))
        for manual in items:
            if manual.id != primary.id:
                targets[manual.id] = primary.id
    return targets



def validate_registry(path: Path, collection: str) -> list[dict[str, Any]]:
    payload = require_object(read_json(path), str(path))
    version = payload.get("version")
    if type(version) is not int or version != 1:
        raise BuildError(f"{path} must have version 1")
    entries = require_list(payload.get(collection), f"{path}:{collection}")
    result = []
    for index, value in enumerate(entries):
        entry = require_object(value, f"{path}:{collection}[{index}]")
        result.append(entry)
    return result


def validate_manual_metadata(value: Any, expected_id: str) -> dict[str, Any]:
    metadata = require_object(value, f"manual.json for {expected_id}")
    required = {
        "id", "title", "manufacturer", "model", "years", "language",
        "edition", "source", "coverage", "chapters",
    }
    missing = sorted(required - metadata.keys())
    if missing:
        raise BuildError(f"manual.json for {expected_id} is missing: {', '.join(missing)}")

    manual_id = validate_id(metadata["id"], f"manual.json id for {expected_id}")
    if manual_id != expected_id:
        raise BuildError(
            f"manual.json id {manual_id!r} does not match registry id {expected_id!r}"
        )
    for key in ("title", "manufacturer", "model"):
        require_text(metadata[key], f"{expected_id}.{key}")

    years = metadata["years"]
    if not isinstance(years, (str, list)) or not display_value(years).strip():
        raise BuildError(f"{expected_id}.years must be a non-empty string or array")
    if isinstance(years, list):
        for index, year in enumerate(years):
            if not isinstance(year, (str, int)) or isinstance(year, bool):
                raise BuildError(f"{expected_id}.years[{index}] must be a string or integer")

    language = require_text(metadata["language"], f"{expected_id}.language")
    if not LANGUAGE_PATTERN.fullmatch(language):
        raise BuildError(f"{expected_id}.language is not a valid language tag")
    require_text(metadata["edition"], f"{expected_id}.edition", allow_empty=True)
    if not isinstance(metadata["source"], (str, dict)):
        raise BuildError(f"{expected_id}.source must be a string or object")
    if isinstance(metadata["source"], dict):
        source_url = metadata["source"].get("url")
        if source_url:
            parsed = urlsplit(source_url) if isinstance(source_url, str) else None
            if parsed is None or parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise BuildError(f"{expected_id}.source.url must be an HTTP(S) URL")
    if not isinstance(metadata["coverage"], (str, list, dict)):
        raise BuildError(f"{expected_id}.coverage must be a string, array, or object")

    chapters = require_list(metadata["chapters"], f"{expected_id}.chapters")
    anchors: list[str] = []
    section_ids: set[str] = set()
    for chapter_index, chapter_value in enumerate(chapters):
        chapter_label = f"{expected_id}.chapters[{chapter_index}]"
        chapter = require_object(chapter_value, chapter_label)
        chapter_id = validate_id(chapter.get("id"), f"{chapter_label}.id")
        require_text(chapter.get("title"), f"{chapter_label}.title")
        anchors.append(chapter_id)
        sections = require_list(chapter.get("sections"), f"{chapter_label}.sections")
        for section_index, section_value in enumerate(sections):
            section_label = f"{chapter_label}.sections[{section_index}]"
            section = require_object(section_value, section_label)
            section_id = validate_id(section.get("id"), f"{section_label}.id")
            anchors.append(section_id)
            section_ids.add(section_id)
            require_text(section.get("title"), f"{section_label}.title")

    if "quickReference" in metadata:
        quick_reference = require_list(metadata["quickReference"], f"{expected_id}.quickReference")
        for group_index, group_value in enumerate(quick_reference):
            group_label = f"{expected_id}.quickReference[{group_index}]"
            group = require_object(group_value, group_label)
            require_text(group.get("label"), f"{group_label}.label")
            topics = require_list(group.get("topics"), f"{group_label}.topics")
            for topic_index, topic_value in enumerate(topics):
                topic_label = f"{group_label}.topics[{topic_index}]"
                topic = require_object(topic_value, topic_label)
                topic_id = validate_id(topic.get("id"), f"{topic_label}.id")
                if topic_id not in section_ids:
                    raise BuildError(f"{topic_label}.id does not match a manual section: {topic_id}")
                require_text(topic.get("title"), f"{topic_label}.title")
                require_text(topic.get("chapter"), f"{topic_label}.chapter")

    duplicates = sorted(anchor for anchor, count in Counter(anchors).items() if count > 1)
    if duplicates:
        raise BuildError(f"Duplicate chapter/section IDs in {expected_id}: {', '.join(duplicates)}")
    metadata["_anchors"] = anchors
    return metadata


def validate_content(content: str, metadata: dict[str, Any]) -> None:
    if not content.strip():
        raise BuildError(f"content.html for {metadata['id']} is empty")
    parser = IdCollector()
    parser.feed(content)
    parser.close()
    duplicates = sorted(value for value, count in Counter(parser.ids).items() if count > 1)
    if duplicates:
        raise BuildError(f"Duplicate HTML IDs in {metadata['id']}: {', '.join(duplicates)}")
    content_ids = set(parser.ids)
    missing = [anchor for anchor in metadata["_anchors"] if anchor not in content_ids]
    if missing:
        raise BuildError(
            f"content.html for {metadata['id']} is missing declared anchors: {', '.join(missing)}"
        )


def load_manuals(root: Path) -> list[Manual]:
    entries = validate_registry(root / "data" / "service-manuals.json", "manuals")
    manuals: list[Manual] = []
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        manual_id = validate_id(entry.get("id"), f"service-manuals.json:manuals[{index}].id")
        if manual_id in seen:
            raise BuildError(f"Duplicate manual ID in service-manuals.json: {manual_id}")
        seen.add(manual_id)
        if "published" in entry and not isinstance(entry["published"], bool):
            raise BuildError(f"service-manuals.json:{manual_id}.published must be boolean")
        if entry.get("published") is False:
            continue

        package = safe_child(root / "manuals", manual_id)
        if not package.is_dir():
            print(f"WARNING: skipping missing manual package: {package}", file=sys.stderr)
            continue
        metadata_path = safe_child(package, "manual.json")
        content_path = safe_child(package, "content.html")
        if not metadata_path.is_file():
            print(f"WARNING: skipping manual without metadata: {metadata_path}", file=sys.stderr)
            continue
        if not content_path.is_file():
            print(f"WARNING: skipping manual without content: {content_path}", file=sys.stderr)
            continue

        metadata = validate_manual_metadata(read_json(metadata_path), manual_id)
        try:
            content = content_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise BuildError(f"Could not read {content_path}: {exc}") from exc
        validate_content(content, metadata)
        manuals.append(Manual(manual_id, metadata, package))
    return manuals


def load_associations(root: Path, manuals: list[Manual]) -> list[Association]:
    entries = validate_registry(root / "data" / "wiki-associations.json", "associations")
    manual_ids = {manual.id for manual in manuals}
    associations: list[Association] = []
    seen: set[str] = set()
    required = {
        "id", "manualId", "motorcycleId", "relation", "order", "createdAt", "updatedAt",
    }
    for index, entry in enumerate(entries):
        label = f"wiki-associations.json:associations[{index}]"
        missing = sorted(required - entry.keys())
        if missing:
            raise BuildError(f"{label} is missing: {', '.join(missing)}")
        association_id = validate_association_id(entry["id"], f"{label}.id")
        if association_id in seen:
            raise BuildError(f"Duplicate association ID: {association_id}")
        seen.add(association_id)
        manual_id = validate_id(entry["manualId"], f"{label}.manualId")
        motorcycle_id = validate_id(entry["motorcycleId"], f"{label}.motorcycleId")
        if manual_id not in manual_ids:
            print(f"WARNING: skipping association for missing manual: {manual_id}", file=sys.stderr)
            continue
        relation = entry["relation"]
        if relation not in RELATIONS:
            raise BuildError(f"{label}.relation must be primary, shared, or variant")
        order = entry["order"]
        if not isinstance(order, int) or isinstance(order, bool) or order < 0:
            raise BuildError(f"{label}.order must be a non-negative integer")
        created_at = require_text(entry["createdAt"], f"{label}.createdAt")
        updated_at = require_text(entry["updatedAt"], f"{label}.updatedAt")
        page = safe_child(root / "motorcycle", f"{motorcycle_id}.html")
        if not page.is_file():
            raise BuildError(f"{label} references a missing motorcycle page: {page}")
        associations.append(Association(
            association_id, manual_id, motorcycle_id, relation, order, created_at, updated_at,
        ))
    return associations


def site_url(root: Path) -> str:
    cname = root / "CNAME"
    if cname.is_file():
        host = cname.read_text(encoding="utf-8").strip()
        if re.fullmatch(r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}", host):
            return f"https://{host}/"
    return "https://motoxref.com/"


def json_for_script(value: Any) -> str:
    return (
        json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )


def source_html(source: Any) -> str:
    if isinstance(source, str):
        return esc(source)
    label = next(
        (source[key] for key in ("title", "name", "label", "publisher") if source.get(key)),
        source.get("url", ""),
    )
    url = source.get("url", "")
    if isinstance(url, str) and url:
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise BuildError(f"manual source URL must be HTTP(S): {url!r}")
        return f'<a href="{esc(url)}" rel="noopener noreferrer">{esc(display_value(label))}</a>'
    return esc(display_value(label))


def render_header(site_title: str, prefix: str = "../") -> str:
    return f"""  <header class="site-header static-header">
    <div class="container">
      <div class="header-row"><a class="brand" href="{prefix}index.html"><span class="brand-icon">⚙</span><span>{esc(site_title)}</span></a></div>
      <nav class="site-nav" aria-label="Main navigation">
        <a href="{prefix}index.html">Home</a>
        <a href="{prefix}manuals/" class="active">Service manuals</a>
        <a href="{prefix}guides/">Guides</a>
        <a href="{prefix}pages.html">Reference</a>
      </nav>
    </div>
  </header>"""


def render_footer(footer_text: str) -> str:
    return f"""  <footer class="site-footer">
    <div class="container site-footer-inner"><span class="footer-text">{esc(footer_text)}</span></div>
  </footer>"""


def render_quick_reference(manual: Manual) -> str:
    groups = []
    for group in manual.metadata.get("quickReference") or []:
        topics = group.get("topics") or []
        if not topics:
            continue
        links = "".join(
            f'<li><a href="#{esc(topic["id"])}" title="Chapter: {esc(topic["chapter"])}">'
            f'{esc(topic["title"])}</a></li>'
            for topic in topics
        )
        groups.append(
            '<div class="service-manual-quick-group">'
            f'<span class="service-manual-quick-label">{esc(group["label"])}</span>'
            f'<ul>{links}</ul></div>'
        )
    if not groups:
        return ""
    return (
        '<section class="service-manual-quick-reference" aria-label="Quick reference">'
        '<p class="service-manual-sidebar-title">Quick Reference</p>'
        + "".join(groups)
        + "</section>"
    )


def render_contents(manual: Manual) -> str:
    items = []
    for chapter in manual.metadata["chapters"]:
        sections = "".join(
            f'<li><a href="#{esc(section["id"])}" data-service-manual-title="{esc(section["title"])}">{esc(section["title"])}</a></li>'
            for section in chapter["sections"]
        )
        nested = f"<ul>{sections}</ul>" if sections else ""
        items.append(
            f'<li><a href="#{esc(chapter["id"])}" data-service-manual-title="{esc(chapter["title"])}">{esc(chapter["title"])}</a>{nested}</li>'
        )
    return f'<ol class="service-manual-contents" data-service-manual-contents>{"".join(items)}</ol>'


def manual_jsonld(manual: Manual, canonical: str, base_url: str) -> dict[str, Any]:
    metadata = manual.metadata
    display_title = display_manual_title(metadata)
    graph = [
        {
            "@type": "TechArticle",
            "headline": display_title,
            "name": display_title,
            "description": display_value(metadata["coverage"]),
            "url": canonical,
            "mainEntityOfPage": canonical,
            "inLanguage": language_tag(metadata["language"]),
            "articleSection": [chapter["title"] for chapter in metadata["chapters"]],
            "author": {"@type": "Organization", "name": "MotoX Wiki", "url": base_url},
            "publisher": {"@type": "Organization", "name": "MotoX Wiki", "url": base_url},
            "about": {
                "@type": "Thing",
                "name": f'{metadata["manufacturer"]} {metadata["model"]}',
            },
            "isAccessibleForFree": True,
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": base_url},
                {"@type": "ListItem", "position": 2, "name": "Service manuals", "item": f"{base_url}manuals/"},
                {"@type": "ListItem", "position": 3, "name": display_title, "item": canonical},
            ],
        },
    ]
    return {"@context": "https://schema.org", "@graph": graph}


def render_manual_page(
    manual: Manual,
    site_title: str,
    footer_text: str,
    base_url: str,
    canonical_id: str | None = None,
) -> str:
    metadata = manual.metadata
    display_title = display_manual_title(metadata)
    canonical = f"{base_url}manuals/{quote(canonical_id or manual.id)}/index.html"
    stats = metadata.get("stats") or {}
    year_text = display_value(metadata.get("years") or "").strip()
    year_phrase = "" if year_text.lower() in {"", "unknown", "-", "—", "–"} else f" ({year_text})"
    manufacturer = display_value(metadata.get("manufacturer") or "").strip()
    model = display_value(metadata.get("model") or "").strip()
    subject = f"{manufacturer} {model}".strip()
    title_text = display_title.lower()
    title_tokens = set(re.findall(r"[a-z0-9]+", title_text))
    subject_tokens = {
        word for word in re.findall(r"[a-z0-9]+", subject.lower())
        if word not in MANUAL_STOPWORDS
    }
    if subject_tokens and subject_tokens <= title_tokens:
        subject = ""
    detail_bits = []
    if stats.get("chapters"):
        detail_bits.append(f'{stats["chapters"]} chapters')
    if stats.get("pages"):
        detail_bits.append(f'{stats["pages"]} pages')
    if stats.get("figures"):
        detail_bits.append(f'{stats["figures"]} figures')
    detail = f' {", ".join(detail_bits)} of maintenance, repair and torque data.' if detail_bits else ''
    title_raw = display_title.strip()
    lead = title_raw if re.search(r"\bmanuals?\b", title_text) else f"{title_raw} service manual"
    if subject:
        description = fit_description(f'{lead} for {subject}{year_phrase}.{detail}')
    else:
        description = fit_description(f'{lead}{year_phrase}.{detail}')
    try:
        content = (manual.package / "content.html").read_text(encoding="utf-8")
    except OSError as exc:
        raise BuildError(f"Could not read content for {manual.id}: {exc}") from exc

    content = demote_headings(content)
    title = esc(fit_title(display_title, suffix=f" | {site_title}"))
    main = f"""  <main class="container service-manual-page">
    <div class="service-manual">
      <div class="service-manual-layout">
        <aside class="service-manual-sidebar">
          <div class="service-manual-sidebar-scroll">
            {render_quick_reference(manual)}
            <p class="service-manual-sidebar-title">Contents</p>
            <nav aria-label="Manual contents">{render_contents(manual)}</nav>
          </div>
          <form class="service-manual-search" role="search" data-service-manual-search-form>
            <label for="service-manual-search">Search this manual</label>
            <input id="service-manual-search" type="search" data-service-manual-search autocomplete="off" placeholder="Search headings and text…" enterkeyhint="search">
            <p class="service-manual-search-status" data-service-manual-search-status role="status" aria-live="polite">Search headings and text in this manual.</p>
            <div class="service-manual-search-results" data-service-manual-search-results hidden></div>
          </form>
        </aside>
        <article class="service-manual service-manual-body" data-service-manual-reader>
          <nav class="service-manual-breadcrumb" aria-label="Breadcrumb"><a href="../../index.html">Home</a> / <a href="../index.html">Service manuals</a> / {esc(metadata["manufacturer"])} {esc(metadata["model"])}</nav>
          <header>
            <p class="service-manual-kicker">Service manual</p>
            <h1 class="service-manual-title">{esc(display_title)}</h1>
            <p class="service-manual-subtitle">{esc(metadata["manufacturer"])} {esc(metadata["model"])} · {esc(display_value(metadata["years"]))}</p>
          </header>
          {content}
        </article>
      </div>
    </div>
  </main>"""

    return STATIC_TEMPLATE.substitute(
        language=esc(language_tag(metadata["language"])),
        title=title,
        description=esc(description),
        canonical=esc(canonical),
        og_image=esc(DEFAULT_OG_IMAGE),
        jsonld=json_for_script(manual_jsonld(manual, canonical, base_url)),
        favicon_href="../../favicon.svg",
        site_css_href=f"../../css/site.min.css?v={SITE_CSS_VERSION}",
        main_css_href="../../css/main.css?v=39",
        service_css_href=f"../../css/service-manual.css?v={SERVICE_MANUAL_CSS_VERSION}",
        header=render_header(site_title, "../../"),
        main=main,
        footer=render_footer(footer_text),
        scripts=MANUAL_SEARCH_SCRIPT,
    )


MANUAL_INDEX_SCRIPT = r"""<script>
  (() => {
    const root = document.querySelector('[data-manual-index]');
    if (!root) return;
    const cards = Array.from(root.querySelectorAll('[data-manual-card]'));
    const search = root.querySelector('[data-manual-index-search]');
    const buttons = Array.from(root.querySelectorAll('[data-manual-brand-button]'));
    const count = root.querySelector('[data-manual-index-count]');
    const empty = root.querySelector('[data-manual-index-empty]');
    if (!cards.length) return;
    let activeBrand = '';
    const normalize = (value) => String(value || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase();
    const apply = () => {
      const tokens = normalize(search ? search.value : '').split(/\s+/).filter(Boolean);
      let shown = 0;
      cards.forEach((card) => {
        const brandOk = !activeBrand || card.dataset.manufacturer === activeBrand;
        const haystack = normalize(card.dataset.search || '');
        const searchOk = tokens.every((token) => haystack.includes(token));
        const visible = brandOk && searchOk;
        card.hidden = !visible;
        if (visible) shown += 1;
      });
      buttons.forEach((button) => {
        const selected = (button.dataset.brandFilter || '') === activeBrand;
        button.classList.toggle('is-active', selected);
        button.setAttribute('aria-pressed', selected ? 'true' : 'false');
      });
      if (count) {
        count.textContent = shown === cards.length
          ? `Showing all ${cards.length.toLocaleString()} manuals`
          : `Showing ${shown.toLocaleString()} of ${cards.length.toLocaleString()} manuals`;
      }
      if (empty) empty.hidden = shown !== 0;
    };
    buttons.forEach((button) => {
      button.addEventListener('click', () => {
        activeBrand = button.dataset.brandFilter || '';
        apply();
      });
    });
    if (search) search.addEventListener('input', apply);
    apply();
  })();
</script>"""


def manual_search_blob(metadata: dict[str, Any]) -> str:
    parts = [
        metadata.get("manufacturer"),
        metadata.get("model"),
        display_manual_title(metadata),
        metadata.get("years"),
        metadata.get("edition"),
        metadata.get("language"),
    ]
    return re.sub(r"\s+", " ", " ".join(str(p) for p in parts if p)).strip()


def render_manuals_index(
    manuals: list[Manual],
    associations: list[Association],
    site_title: str,
    footer_text: str,
    base_url: str,
    root: Path,
) -> str:
    canonical = f"{base_url}manuals/"
    manufacturers: Counter[str] = Counter()
    cards = []
    for manual in manuals:
        metadata = manual.metadata
        manufacturer = str(metadata.get("manufacturer") or "Unknown").strip() or "Unknown"
        manufacturers[manufacturer] += 1
        coverage = display_value(metadata["coverage"])
        search_blob = manual_search_blob(metadata)
        cards.append(f"""          <a class="service-manual-card" href="{quote(manual.id)}/index.html" data-manual-card data-manufacturer="{esc(manufacturer)}" data-search="{esc(search_blob)}">
            <span class="service-manual-card-manufacturer">{esc(manufacturer)}</span>
            <span class="service-manual-card-title">{esc(display_manual_title(metadata))}</span>
            <span class="service-manual-card-meta">{esc(metadata["model"])} · {esc(display_value(metadata["years"]))}{f' · {esc(metadata["edition"])}' if metadata["edition"] else ''}</span>
            <span class="service-manual-card-coverage">{esc(coverage)}</span>
          </a>""")

    model_payload = read_json(root / "data" / "motorcycles-index.json", {"motorcycles": []})
    model_items = model_payload.get("motorcycles") if isinstance(model_payload, dict) else []
    model_ids = {
        str(item.get("id")) for item in (model_items or [])
        if isinstance(item, dict) and item.get("id")
    }
    manual_ids = {manual.id for manual in manuals}
    linked_model_ids = {
        association.motorcycle_id for association in associations
        if association.manual_id in manual_ids
    }
    missing_manuals = max(0, len(model_ids - linked_model_ids))
    manual_count = len(manuals)
    manufacturer_count = len(manufacturers)

    stats = (
        '<div class="service-manual-index-stats" role="list" aria-label="Service manual library statistics">'
        f'<div class="service-manual-stat" role="listitem"><strong>{manual_count:,}</strong><span>Total manuals</span></div>'
        f'<div class="service-manual-stat" role="listitem"><strong>{manufacturer_count:,}</strong><span>Manufacturers</span></div>'
        f'<div class="service-manual-stat" role="listitem"><strong>{missing_manuals:,}</strong><span>Missing manuals</span></div>'
        '</div>'
    )

    brand_buttons = [
        f'<button type="button" class="service-manual-brand-button is-active" data-manual-brand-button data-brand-filter="" aria-pressed="true">All <span>{manual_count:,}</span></button>'
    ]
    for manufacturer, count in sorted(manufacturers.items(), key=lambda item: (-item[1], item[0].casefold())):
        brand_buttons.append(
            f'<button type="button" class="service-manual-brand-button" data-manual-brand-button '
            f'data-brand-filter="{esc(manufacturer)}" aria-pressed="false">{esc(manufacturer)} <span>{count:,}</span></button>'
        )
    brand_filter = (
        '<div class="service-manual-brand-filter">'
        '<span class="service-manual-brand-filter-label">Manuals by company</span>'
        '<div class="service-manual-brand-buttons" role="group" aria-label="Filter manuals by company">'
        + "".join(brand_buttons)
        + '</div></div>'
    )

    if cards:
        library = (
            '<div class="service-manual-index-toolbar"><span data-manual-index-count>Showing all '
            f'{manual_count:,} manuals</span></div>'
            '<div class="service-manual-index-grid" data-manual-index-grid>'
            + "\n".join(cards)
            + '</div>'
            '<p class="service-manual-index-empty" data-manual-index-empty hidden>'
            'No manuals match your search. Try another model or brand, or clear the filters.</p>'
        )
    else:
        library = (
            '<div class="empty-state"><p>No service manuals have been published yet.</p>'
            '<p><a href="../index.html">Browse motorcycle specifications</a>.</p></div>'
        )

    description = "Browse published motorcycle service manuals on MotoX Wiki."
    main = f"""  <main class="container service-manual-page service-manual-index-page" data-manual-index>
    <article class="service-manual service-manual-body">
      <header class="service-manual-index-header">
        <div class="service-manual-index-topline">
          <nav class="service-manual-breadcrumb" aria-label="Breadcrumb"><a href="../index.html">Home</a> / Service manuals</nav>
          <form class="service-manual-index-search" role="search" onsubmit="return false">
            <label class="sr-only" for="service-manual-index-search">Search manuals by model or brand</label>
            <input id="service-manual-index-search" type="search" placeholder="Search model or brand…" autocomplete="off" enterkeyhint="search" data-manual-index-search>
          </form>
        </div>
        <div class="service-manual-index-heading">
          <h1 class="service-manual-title">Service Manuals</h1>
          <p class="service-manual-index-intro">Workshop manuals by brand and model.</p>
        </div>
        {stats}
        {brand_filter}
      </header>
      {library}
    </article>
  </main>"""
    jsonld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Service Manuals",
        "description": description,
        "url": canonical,
        "isAccessibleForFree": True,
    }
    return STATIC_TEMPLATE.substitute(
        language="en",
        title=f"Service Manuals | {esc(site_title)}",
        description=esc(description),
        canonical=esc(canonical),
        og_image=esc(DEFAULT_OG_IMAGE),
        jsonld=json_for_script(jsonld),
        favicon_href="../favicon.svg",
        site_css_href=f"../css/site.min.css?v={SITE_CSS_VERSION}",
        main_css_href="../css/main.css?v=39",
        service_css_href=f"../css/service-manual.css?v={SERVICE_MANUAL_CSS_VERSION}",
        header=render_header(site_title, "../"),
        main=main,
        footer=render_footer(footer_text),
        scripts=MANUAL_INDEX_SCRIPT,
    )

def association_sort_key(association: Association) -> tuple[int, int, str]:
    return association.order, RELATION_RANK[association.relation], association.id


def grouped_links(
    manuals: list[Manual], associations: list[Association],
) -> dict[str, list[tuple[Manual, Association]]]:
    manual_map = {manual.id: manual for manual in manuals}
    grouped: dict[str, dict[str, tuple[Manual, Association]]] = {}
    for association in associations:
        per_bike = grouped.setdefault(association.motorcycle_id, {})
        previous = per_bike.get(association.manual_id)
        if previous is None or association_sort_key(association) < association_sort_key(previous[1]):
            per_bike[association.manual_id] = (manual_map[association.manual_id], association)
    return {
        motorcycle_id: sorted(items.values(), key=lambda item: association_sort_key(item[1]))
        for motorcycle_id, items in grouped.items()
    }


def render_manual_links_section(items: list[tuple[Manual, Association]]) -> str:
    links = []
    for manual, association in items:
        metadata = manual.metadata
        links.append(
            f'<a href="../manuals/{quote(manual.id)}/index.html" '
            f'data-service-manual-id="{esc(manual.id)}" data-relation="{esc(association.relation)}">'
            f'{esc(display_manual_title(metadata))}<span class="service-manual-link-meta">{esc(display_value(metadata["years"]))}</span></a>'
        )
    body = (
        '<p class="home-guide-links service-manual-link-list">' + "".join(links) + "</p>"
        if links
        else '<p class="service-manual-progress">In progress</p>'
    )
    return (
        '      <section class="service-manual-links related-section" data-service-manual-links>\n'
        '        <h2 class="related-title">Service manuals</h2>\n'
        f"        {body}\n"
        "      </section>\n"
    )


def bust_site_css_cache(text: str) -> str:
    return SITE_CSS_HREF_PATTERN.sub(
        lambda match: (
            f'{match.group("prefix")}{match.group("url")}'
            f'?v={SITE_CSS_VERSION}{match.group("quote")}'
        ),
        text,
    )


def inject_manual_links(root: Path, groups: dict[str, list[tuple[Manual, Association]]]) -> int:
    linked_pages = 0
    motorcycle_root = root / "motorcycle"
    for page in sorted(motorcycle_root.glob("*.html")):
        motorcycle_id = page.stem
        try:
            original = page.read_text(encoding="utf-8")
        except OSError as exc:
            raise BuildError(f"Could not read {page}: {exc}") from exc
        items = groups.get(motorcycle_id, [])
        if items:
            linked_pages += 1
        updated = bust_site_css_cache(MANUAL_SECTION_PATTERN.sub("", original))
        insertion = SPECIFICATIONS_HEADING_PATTERN.search(updated)
        if insertion is None:
            insertion = re.search(r"^[ \t]*</article\s*>", updated, re.IGNORECASE | re.MULTILINE)
        if insertion is None:
            insertion = re.search(r"^[ \t]*</main\s*>", updated, re.IGNORECASE | re.MULTILINE)
        if insertion is None:
            insertion = re.search(r"</article\s*>", updated, re.IGNORECASE)
        if insertion is None:
            insertion = re.search(r"</main\s*>", updated, re.IGNORECASE)
        if insertion is None:
            raise BuildError(f"No article/main insertion point in {page}")
        prefix = updated[:insertion.start()]
        prefix = re.sub(r"\r?\n[ \t]+\r?\n\Z", "\n", prefix)
        separator = "" if not prefix or prefix.endswith(("\n", "\r")) else "\n"
        updated = (
            prefix + separator + render_manual_links_section(items) + updated[insertion.start():]
        )
        if updated != original:
            write_text_if_changed(page, updated)
    return linked_pages


def normalize_search_text(parts: list[Any]) -> str:
    text = " ".join(display_value(part) for part in parts if display_value(part)).lower()
    text = text.replace("&", " and ")
    text = re.sub(r"([a-z])([0-9])", r"\1 \2", text)
    text = re.sub(r"([0-9])([a-z])", r"\1 \2", text)
    words = re.sub(r"[^a-z0-9]+", " ", text).split()
    return " ".join(dict.fromkeys(words))


def manual_search_entries(manuals: list[Manual]) -> list[dict[str, Any]]:
    entries = []
    for manual in manuals:
        metadata = manual.metadata
        base = [
            "service manual", display_manual_title(metadata), metadata["manufacturer"], metadata["model"],
            metadata["years"], metadata["language"], metadata["edition"],
        ]
        for chapter in metadata["chapters"]:
            anchors = [(chapter["id"], chapter["title"], chapter["title"])]
            anchors.extend(
                (section["id"], section["title"], f'{chapter["title"]}: {section["title"]}')
                for section in chapter["sections"]
            )
            for anchor_id, label, title_suffix in anchors:
                search_text = normalize_search_text([*base, title_suffix])
                entries.append({
                    "type": "manual",
                    "id": f"manual:{manual.id}:{anchor_id}",
                    "manualId": manual.id,
                    "title": f'{display_manual_title(metadata)}: {title_suffix}',
                    "meta": (
                        f'{metadata["manufacturer"]} {metadata["model"]} · '
                        f'{display_value(metadata["years"])} · Service manual'
                    ),
                    "url": f"manuals/{manual.id}/index.html#{quote(anchor_id)}",
                    "searchText": search_text,
                })
    return entries


def is_manual_search_entry(item: Any) -> bool:
    if not isinstance(item, dict) or item.get("type") != "manual":
        return False
    url = str(item.get("url") or "")
    return (
        url.startswith("manuals/")
        or str(item.get("id") or "").startswith("manual:")
        or bool(item.get("manualId"))
    )


def update_search_index(root: Path, manuals: list[Manual]) -> int:
    path = root / "data" / "search-index.json"
    payload = require_object(read_json(path, {"items": []}), str(path))
    items = require_list(payload.get("items"), f"{path}:items")
    kept = [item for item in items if not is_manual_search_entry(item)]
    generated = manual_search_entries(manuals)
    updated = dict(payload)
    updated["items"] = kept + generated
    if updated != payload:
        write_text_if_changed(path, json.dumps(updated, indent=2, ensure_ascii=False) + "\n")
    return len(generated)


def render_manuals_sitemap(
    manuals: list[Manual],
    base_url: str,
    duplicates: dict[str, str] | None = None,
) -> str:
    lastmod = date.today().isoformat()
    duplicates = duplicates or {}
    urls = [(f"{base_url}manuals/", "0.8")]
    urls.extend(
        (f"{base_url}manuals/{quote(manual.id)}/index.html", "0.7")
        for manual in manuals
        if manual.id not in duplicates
    )
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for url, priority in urls:
        lines.append(
            f"  <url><loc>{esc(url)}</loc><lastmod>{lastmod}</lastmod>"
            f"<priority>{priority}</priority></url>"
        )
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def update_sitemap_index(root: Path, base_url: str) -> bool:
    path = root / "sitemap.xml"
    sitemap_url = f"{base_url}sitemap-manuals.xml"
    entry = (
        f"  <sitemap><loc>{esc(sitemap_url)}</loc>"
        f"<lastmod>{date.today().isoformat()}</lastmod></sitemap>\n"
    )
    if path.exists():
        try:
            original = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise BuildError(f"Could not read {path}: {exc}") from exc
    else:
        original = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            '</sitemapindex>\n'
        )

    existing_entry = re.compile(
        r"\s*<sitemap>\s*<loc>[^<]*sitemap-manuals\.xml</loc>.*?</sitemap>",
        re.IGNORECASE | re.DOTALL,
    )
    updated = existing_entry.sub("", original)
    if re.search(r"</sitemapindex\s*>", updated, re.IGNORECASE):
        updated = re.sub(r"</sitemapindex\s*>", lambda _: entry + "</sitemapindex>", updated, count=1, flags=re.IGNORECASE)
    else:
        updated = updated.rstrip() + "\n" + entry + "</sitemapindex>\n"
    return write_text_if_changed(path, updated)


def build(root: Path = ROOT) -> dict[str, int]:
    root = Path(root).resolve()
    manuals = load_manuals(root)
    associations = load_associations(root, manuals)
    groups = grouped_links(manuals, associations)

    settings_path = root / "data" / "settings.json"
    settings = require_object(read_json(settings_path, {}), str(settings_path))
    site = require_object(settings.get("site") or {}, "settings.site")
    site_title = str(site.get("title") or "MotoX Wiki")
    footer_text = str(
        site.get("footer")
        or "© 2026 MotoX Wiki. Community-maintained motorcycle technical reference."
    )
    base_url = site_url(root)
    duplicates = duplicate_manual_targets(manuals)

    for manual in manuals:
        page = manual.package / "index.html"
        write_text_if_changed(
            page,
            render_manual_page(
                manual, site_title, footer_text, base_url,
                canonical_id=duplicates.get(manual.id),
            ),
        )
    write_text_if_changed(
        root / "manuals" / "index.html",
        render_manuals_index(manuals, associations, site_title, footer_text, base_url, root),
    )

    linked_pages = inject_manual_links(root, groups)
    search_entries = update_search_index(root, manuals)
    write_text_if_changed(
        root / "sitemap-manuals.xml",
        render_manuals_sitemap(manuals, base_url, duplicates),
    )
    update_sitemap_index(root, base_url)

    result = {
        "manuals": len(manuals),
        "motorcycles": linked_pages,
        "searchEntries": search_entries,
    }
    print(
        f"Built {result['manuals']} service manual(s), linked {result['motorcycles']} "
        f"motorcycle page(s), and indexed {result['searchEntries']} manual topic(s)."
    )
    return result


def main() -> int:
    try:
        build()
    except (BuildError, OSError) as exc:
        print(f"Service manual build failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

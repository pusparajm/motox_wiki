#!/usr/bin/env python3
"""Normalise every motorcycle model page to one canonical section/field schema.

The union of all observed model fields is applied to every model. Existing
values are preserved, synonyms are merged, and missing fields are added with
an empty value so the page can show every field.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(ROOT, "data", "motorcycles.json")

SECTION_ORDER = ("general_specs", "service", "torque_specs")
SECTION_LABELS = {
    "general_specs": "General Specifications",
    "service": "Service Data",
    "torque_specs": "Torque Specifications",
}

SCHEMA = {
    "general_specs": [
        ("engine", "Engine"),
        ("displacement", "Displacement"),
        ("power", "Max Power"),
        ("torque", "Max Torque"),
        ("transmission", "Transmission"),
        ("front_suspension", "Front Suspension"),
        ("rear_suspension", "Rear Suspension"),
        ("front_brake", "Front Brake"),
        ("rear_brake", "Rear Brake"),
        ("abs", "ABS"),
        ("tyres", "Tyres"),
        ("seat_height", "Seat Height"),
        ("weight", "Kerb Weight"),
        ("fuel_capacity", "Fuel Capacity"),
        ("model_years", "Model Years"),
        ("top_speed", "Top Speed"),
        ("dry_weight", "Dry Weight"),
        ("data_status", "Data Status"),
    ],
    "service": [
        ("oil_capacity", "Engine Oil (with filter)"),
        ("oil_grade", "Oil Grade"),
        ("spark_plug", "Spark Plug"),
        ("front_brake_pads", "Front Brake Pads"),
        ("rear_brake_pads", "Rear Brake Pads"),
        ("chain", "Chain / Final Drive"),
        ("parts_note", "Parts & Fitment Note"),
        ("oil_filter", "Oil Filter"),
        ("battery", "Battery"),
        ("battery_rating", "Battery Rating"),
        ("battery_options", "Battery Options"),
        ("transmission_oil", "Transmission Oil"),
        ("primary_oil", "Primary Chain Case Oil"),
        ("fork_oil_grade", "Fork Oil Grade"),
        ("fork_oil_volume", "Fork Oil Quantity"),
        ("fork_air_gap", "Fork Air Gap"),
        ("fork_seal", "Fork Seal Size"),
        ("fork_dust_seal", "Fork Dust Seal Size"),
        ("fork_seal_circlip", "Fork Seal Circlip"),
        ("fork_slide_bushes", "Fork Slide Bushes"),
        ("rear_shock", "Rear Shock Absorber"),
        ("service_interval", "Service Interval"),
        ("brake_fluid", "Brake Fluid"),
        ("coolant", "Coolant"),
        ("front_wheel_bearings", "Front Wheel Bearings"),
        ("rear_wheel_bearings", "Rear Wheel Bearings"),
        ("steering_head_bearings", "Steering Head Bearings"),
        ("service_note", "Service Note"),
    ],
    "torque_specs": [
        ("note", "Verification note"),
    ],
}

VOLUME_RE = re.compile(
    r"(?i)(?:\bml\b|\bcc\b|\blitres?\b|\bliters?\b|\bL\b|quarts?|fl\.?\s*oz\.?)"
)
GRADE_RE = re.compile(r"(?i)(?:\bSAE\s*\d|\b\d{1,2}W\b|\b(?:Honda|Yamaha|Showa|KYB|WP)\b)")


def clean(value):
    if value is None:
        return ""
    return str(value).strip()


def merge_values(first, second):
    first = clean(first)
    second = clean(second)
    if not first:
        return second
    if not second or first == second:
        return first
    return f"{first}; {second}"


def split_fork_oil(value):
    """Split the legacy combined Fork Oil value into grade and quantity."""
    text = clean(value)
    if not text:
        return "", ""
    if "," in text:
        left, right = [part.strip() for part in text.split(",", 1)]
        if VOLUME_RE.search(right) and not VOLUME_RE.search(left):
            return left, right
        if VOLUME_RE.search(left) and not VOLUME_RE.search(right):
            return right, left
    if VOLUME_RE.search(text):
        if GRADE_RE.search(text):
            match = re.search(
                r"(?i)\s+(?=\d[\d.,–\-/]*\s*(?:ml|cc|litres?|liters?|L\b|quarts?|fl))",
                text,
            )
            if match:
                return text[: match.start()].strip(), text[match.start() :].strip()
        return "", text
    return text, ""


def field_values(section):
    values = {}
    duplicates = 0
    for item in section.get("fields") or []:
        key = clean(item.get("key"))
        if not key:
            continue
        value = item.get("value")
        if value is None:
            value = ""
        if key in values:
            duplicates += 1
            values[key] = merge_values(values[key], value)
        else:
            values[key] = value
    return values, duplicates


def normalize_model(bike, stats):
    sections = bike.setdefault("sections", {})
    original = {}
    for section_key in SECTION_ORDER:
        original[section_key] = sections.get(section_key) or {}

    general, dup_g = field_values(original["general_specs"])
    service, dup_s = field_values(original["service"])
    torque, dup_t = field_values(original["torque_specs"])
    stats["duplicate_keys"] += dup_g + dup_s + dup_t

    # Merge exact synonyms on the service section.
    if "engine_oil" in service:
        value = service.pop("engine_oil")
        service["oil_capacity"] = merge_values(service.get("oil_capacity"), value)
        stats["merged"]["engine_oil -> oil_capacity"] += 1
    if "final_drive" in service:
        value = service.pop("final_drive")
        service["chain"] = merge_values(service.get("chain"), value)
        stats["merged"]["final_drive -> chain"] += 1
    if "fork_oil" in service:
        grade, volume = split_fork_oil(service.pop("fork_oil"))
        if grade:
            service["fork_oil_grade"] = merge_values(service.get("fork_oil_grade"), grade)
        if volume:
            service["fork_oil_volume"] = merge_values(service.get("fork_oil_volume"), volume)
        stats["merged"]["fork_oil -> fork_oil_grade/fork_oil_volume"] += 1
    if "note" in service:
        value = service.pop("note")
        service["service_note"] = merge_values(service.get("service_note"), value)
        stats["merged"]["service note -> service_note"] += 1

    # Clean placeholder-only displacement values such as an em dash.
    if clean(general.get("displacement")) in {"—", "–", "-"}:
        general["displacement"] = ""
        stats["placeholder_blanked"] += 1

    known = {
        "general_specs": {key for key, _ in SCHEMA["general_specs"]},
        "service": {key for key, _ in SCHEMA["service"]},
        "torque_specs": {key for key, _ in SCHEMA["torque_specs"]},
    }
    unexpected = []
    for section_key, values in (
        ("general_specs", general),
        ("service", service),
        ("torque_specs", torque),
    ):
        for key in values:
            if key not in known[section_key]:
                unexpected.append((bike.get("id"), section_key, key))
    if unexpected:
        raise SystemExit(f"Unexpected field keys after synonym mapping: {unexpected[:10]}")

    output = {}
    for section_key in SECTION_ORDER:
        values = {
            "general_specs": general,
            "service": service,
            "torque_specs": torque,
        }[section_key]
        fields = []
        for key, label in SCHEMA[section_key]:
            if key in values:
                value = clean(values[key])
            else:
                value = ""
                stats["fields_added"] += 1
            fields.append({"key": key, "label": label, "value": value})
        section = {"label": SECTION_LABELS[section_key], "fields": fields}
        if section_key == "torque_specs":
            rows = []
            for row in original["torque_specs"].get("table") or []:
                rows.append({
                    "component": clean(row.get("component")),
                    "torque": clean(row.get("torque")),
                    "notes": clean(row.get("notes")),
                })
            section["table"] = rows
        output[section_key] = section
    bike["sections"] = output
    stats["models"] += 1
    stats["field_slots"] += sum(len(fields) for fields in SCHEMA.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default=DATA_PATH)
    parser.add_argument("--check", action="store_true", help="validate without writing")
    args = parser.parse_args()

    with open(args.data, encoding="utf-8") as handle:
        document = json.load(handle)
    bikes = document.get("motorcycles") or []
    stats = {
        "models": 0,
        "field_slots": 0,
        "fields_added": 0,
        "duplicate_keys": 0,
        "placeholder_blanked": 0,
        "merged": Counter(),
    }
    for bike in bikes:
        normalize_model(bike, stats)

    print(
        f"models={stats['models']} canonical_fields={sum(len(v) for v in SCHEMA.values())} "
        f"field_slots={stats['field_slots']} fields_added={stats['fields_added']} "
        f"duplicate_keys={stats['duplicate_keys']} placeholder_blanked={stats['placeholder_blanked']}"
    )
    for name, count in sorted(stats["merged"].items()):
        print(f"merged {name}: {count}")

    if args.check:
        return
    directory = os.path.dirname(os.path.abspath(args.data))
    fd, temp_path = tempfile.mkstemp(prefix=".motorcycles-", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(document, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(temp_path, args.data)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


if __name__ == "__main__":
    main()

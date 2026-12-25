#!/usr/bin/env python3
"""Clean presentation/OCR defects in published service-manual content.html files.

The transform is deterministic and content-preserving.  It operates only on
the HTML packages in ``manuals/*/content.html`` and never re-OCRs or touches
the source PDFs.  It fixes:

* line-fragment paragraphs and broken hyphenated words (including pages whose
  extracted OCR lines interleave two columns, using a corpus bigram model to
  match continuations to the right open paragraph/list item);
* fragmented headings and missing heading structure;
* noisy list markers and under-grouped ``ul.steps`` blocks;
* standalone NOTE/WARNING/CAUTION labels and empty label-only callouts;
* conservative, curated OCR spelling/unit mistakes.

Every write is validated against the original package (section anchors,
figure/image assets, table cells, source-page badges, numeric/technical
tokens) and written atomically.  Re-running on a cleaned manual is a no-op.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import re
import stat
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

ROOT = Path(__file__).resolve().parent.parent
MANUALS_DIR = ROOT / "manuals"

# ---------------------------------------------------------------------------
# Vocabulary / dictionaries
# ---------------------------------------------------------------------------

WORD_DICT: set[str] = set()
for _dict_path in (
    "/usr/share/dict/words",
    "/usr/share/dict/american-english",
    "/usr/share/dict/british-english",
):
    _path = Path(_dict_path)
    if _path.exists():
        for _word in _path.read_text(errors="ignore").splitlines():
            _word = _word.strip().lower()
            if _word.isalpha():
                WORD_DICT.add(_word)

EXTRA_WORDS = {
    "caliper", "calipers", "crankshaft", "crankshafts", "servicing", "harmful",
    "throttle", "specification", "specifications", "crankcase", "crankcases",
    "flywheel", "pushrod", "pushrods", "countershaft", "countershafts",
    "preload", "drivetrain", "circlip", "circlips", "snapring", "swingarm",
    "grommet", "grommets", "bushing", "bushings", "sprocket", "sprockets",
    "gasket", "gaskets", "shim", "shims", "screwdriver", "screwdrivers",
    "socket", "sockets", "wrench", "wrenches", "pliers", "oilpan", "oilpump",
    "kickstarter", "kickstarters", "gearshift", "gearshifts", "handlebar",
    "handlebars", "tailpipe", "tailpipes", "backrest", "backfire", "backlash",
    "driveshaft", "driveshafts", "footpeg", "footpegs", "forktube", "forktubes",
    "fuelpump", "gearcase", "gearbox", "headlight", "headlights", "headpipe",
    "kickstart", "locknut", "locknuts", "lockwasher", "lockwashers", "muffler",
    "mufflers", "odometer", "pinion", "piston", "pistons", "radiator",
    "radiators", "reinstalling", "reassembly", "reassemble", "reassembling",
    "recharging", "recheck", "reconnect", "reinstall", "reinstalled",
    "retorque", "retighten", "rotor", "rotors", "sealant", "sealants",
    "seatpost", "setscrew", "sidecover", "stator", "steering", "subframe",
    "tachometer", "tires", "torque", "torques", "transmission", "triple",
    "valve", "valves", "washers", "wheelbase", "wiring", "workbench",
    "carburetor", "carburettor", "carburetors", "carburettors", "thermostat",
    "impeller", "diaphragm", "conrod", "runout", "tappet", "tappets",
    "vernier", "tensioner", "tensioners", "bearing", "bearings", "bearing",
    "motorcycle", "motorcycles", "motor", "motors", "master", "cylinder",
    "cylinders", "ignition", "electrical", "battery", "batteries", "alternator",
    "regulator", "rectifier", "solenoid", "relay", "relays", "connector",
    "connectors", "terminal", "terminals", "fuse", "fuses", "sparkplug",
    "sparkplugs", "coil", "coils", "magneto", "hydrometer", "charger",
    "charging", "recharge", "diode", "diodes", "zener", "capacitor",
    "condenser", "breaker", "retard", "timing", "bucket", "buckets",
    "slipper", "friction", "basket", "hub", "primary", "secondary", "shifter",
    "pawl", "ratchet", "stopper", "speedometer", "throttle", "housing", "slide",
    "needle", "jets", "float", "choke", "starter", "enrichener", "plunger",
    "decel", "coasting", "accelerator", "squirt", "passage", "passages", "vent",
    "hose", "hoses", "tube", "tubes", "breather", "halves", "bond", "silicone",
    "oring", "orings", "cotter", "clips", "collar", "collars", "spacer",
    "spacers", "sleeve", "sleeves", "needle", "roller", "crush", "studs",
    "drain", "dipstick", "strainer", "screen", "mesh", "element", "airbox",
    "intake", "manifold", "boot", "exhaust", "header", "headers", "pipe",
    "pipes", "silencer", "baffle", "baffles", "arrestor", "catalytic",
    "converter", "packing", "reed", "reeds", "petcock", "tank", "overflow",
    "reservoir", "impeller", "shaft", "shafts", "mechanical", "thermo", "loom",
    "link", "linkage", "links", "dogbone", "dogbones", "pivot", "dust", "wiper",
    "thrust", "spring", "springs", "forks", "fork", "tubes", "stanchion",
    "sliders", "emulators", "cartridge", "damper", "valving", "stem", "headset",
    "nut", "risers", "grips", "levers", "master", "caliper", "calipers",
    "pistons", "banjo", "disc", "rotors", "pads", "pad", "shoes", "drum",
    "lining", "anchor", "cam", "lever", "equalizer", "splitter", "lines",
    "fitting", "axle", "axles", "castle", "spoke", "spokes", "nipples", "rim",
    "tire", "tires", "tube", "tubes", "balance", "weights", "weight", "belt",
    "pulley", "pulleys", "slider", "sliders", "buffer", "cushion", "cush",
    "rubber", "dampers", "carrier", "adjusters", "snail", "alignment",
    "witness", "pressure", "lash", "rocker", "rockers", "cams", "camshaft",
    "camshafts", "lobes", "lobe", "base", "circle", "heel", "cover", "covers",
    "cylinder", "barrel", "jug", "liner", "bore", "hone", "honing", "wrist",
    "ring", "rings", "compression", "expander", "thread", "threads", "acorn",
    "jacket", "port", "ports", "guide", "guides", "seat", "seats", "retainers",
    "keepers", "collets", "compressor", "dead", "center", "degree", "degrees",
    "strobe", "pickup", "source", "exciter", "trigger", "charge", "kill",
    "stop", "start", "solenoid", "idler", "reduction", "magneto", "sump",
    "pickup", "strainer", "cooler", "silicon", "clamp", "clamps", "body",
    "bodies", "injector", "injectors", "rail", "position", "oxygen", "lambda",
    "wideband", "narrowband", "closed", "open", "module", "igniter", "pulser",
    "signal", "generator", "magnets", "winding", "windings", "lighting",
    "cable", "cables", "fuseblock", "wiring", "wire", "wires", "ground",
    "earth", "bonding", "strap", "negative", "positive", "boot", "caps",
    "switches", "switch", "light", "lights", "flasher", "unit", "gauge",
    "instrument", "cluster", "speedo", "driven", "speed", "tone", "encoder",
    "slotted", "hall", "brake", "horn", "button", "indicator", "temperature",
    "oil", "pressure", "fan", "clutch", "neutral", "reverse", "backup",
    "sidestand", "stand", "threaded", "threadlocker", "threadlocking", "ratchet",
    "extension", "hex", "allen", "torx", "star", "drive", "adapter", "adaptor",
    "reducer", "breaker", "pry", "cutters", "snips", "punch", "chisel", "file",
    "stone", "gauge", "feeler", "micrometer", "dial", "indicator", "straightedge",
    "square", "protractor", "timers", "dwell", "multimeter", "ohmmeter",
    "voltmeter", "ammeter", "continuity", "tester", "test", "jumper", "fused",
    "leads", "probe", "probes", "alligator", "coupler", "component",
    "components", "assembly", "assemblies", "subassembly", "subassemblies",
    "overhaul", "overhauling", "recondition", "rebuild", "rebuilding", "reseal",
    "resealing", "rewire", "rewiring", "resolder", "soldering", "solder",
    "heatshrink", "shrinkwrap", "crimp", "crimping", "splice", "splices", "butt",
    "insulated", "adhesive", "lined", "tubing", "conduit", "routing", "routed",
    "harnesses", "jacket", "sheathing", "exposed", "chafed", "chafing", "frayed",
    "broken", "pinched", "corroded", "corrosion", "oxidation", "oxidized",
    "clean", "cleaner", "solvent", "degrease", "degreasing", "wash", "washing",
    "rinse", "rinsing", "dry", "drying", "blowgun", "compressed", "lint-free",
    "rag", "cloth", "towel", "brush", "bristle", "toothbrush", "emery",
    "sandpaper", "scotchbrite", "crocus", "polish", "polishing", "compound",
    "wax", "grease", "oil", "lubricant", "lubricants", "lubricate", "lubricating",
    "lubrication", "moly", "molybdenum", "paste", "graphite", "silicone",
    "dielectric", "vaseline", "petroleum", "jelly", "wd40", "kerosene", "diesel",
    "gasoline", "petrol", "fuel", "alcohol", "isopropyl", "acetone", "carb",
    "cleaner", "throttle", "body", "electrical", "contact", "water", "distilled",
    "coolant", "antifreeze", "mixture", "ratio", "premix", "injection", "stroke",
    "displacement", "cc", "cubic", "compression", "ratio", "psi", "bar", "kpa",
    "mpa", "kg", "cm", "mm", "inch", "inches", "foot", "feet", "pound", "pounds",
    "ounce", "ounces", "gallon", "quart", "liter", "litre", "milliliters",
    "fluid", "oz", "lbs", "ft", "in", "nm", "n-m", "n.m", "kgf-m", "kgf", "kg-m",
    "kgf/cm2", "kg/cm2", "lb-ft", "lb-in", "lbf-ft", "lbf-ft", "n-m", "torque",
    "values", "value", "specs", "spec", "clearance", "clearances", "limit",
    "limits", "standard", "minimum", "maximum", "approx", "approximately",
    "nominal", "tolerance", "tolerances", "wear", "worn", "damaged", "damage",
    "cracked", "crack", "bent", "bend", "twisted", "warp", "warped", "scored",
    "scoring", "scratched", "scratch", "pitted", "pitting", "rust", "rusted",
    "corroded", "seizure", "seized", "sticking", "stuck", "binding", "bind",
    "tight", "loose", "loosen", "loosened", "tighten", "tightened", "tightening",
    "snug", "seat", "seated", "seating", "press", "pressed", "pressing", "fit",
    "fitted", "interference", "clearance", "end", "play", "axial", "radial",
    "lateral", "vertical", "horizontal", "perpendicular", "parallel", "offset",
    "centered", "center", "align", "aligned", "alignment", "orient", "oriented",
    "orientation", "mark", "marks", "notch", "notches", "groove", "grooves",
    "tab", "tabs", "slot", "slots", "key", "keyway", "spline", "splines",
    "serration", "serrations", "teeth", "tooth", "thread", "pitch", "diameter",
    "length", "width", "height", "depth", "thickness", "radius", "corner",
    "chamfer", "fillet", "edge", "edges", "lip", "lips", "flange", "flanges",
    "web", "webs", "rib", "ribs", "boss", "bosses", "pad", "pads", "ear", "ears",
    "lug", "lugs", "mounting", "mount", "mounted", "bracket", "brackets", "plate",
    "plates", "arm", "arms", "shaft", "shafts", "rod", "rods", "pin", "pins",
    "bolt", "bolts", "nut", "nuts", "screw", "screws", "stud", "studs", "washer",
    "washers", "spacer", "spacers", "sleeve", "sleeves", "bearing", "race",
    "races", "cone", "cup", "inner", "outer", "left", "right", "front", "rear",
    "upper", "lower", "top", "bottom", "inside", "outside", "inboard",
    "outboard", "forward", "backward", "clockwise", "counterclockwise", "ccw",
    "cw", "direction", "rotation", "rotate", "rotating", "turn", "turned",
    "turning", "spin", "spinning", "free", "freely", "bind", "binding", "play",
    "slack", "backlash", "tension", "pretension", "preload", "sag", "ride",
    "height", "damping", "rebound", "compression", "adjuster", "adjusters",
    "clicker", "clickers", "clicks", "turns", "revolutions", "threads", "coating",
    "coated", "plating", "plated", "chrome", "chrome-plated", "anodized",
    "painted", "powdercoat", "powder", "coat", "rustproofing", "undercoating",
    "sealant", "sealer", "primer", "paint", "touchup", "clearcoat", "decal",
    "stripe", "emblem", "badge", "label", "labels", "sticker", "stickers",
    "stamp", "stamped", "etched", "engrave", "engraving", "cast", "forged",
    "machined", "billet", "aluminum", "aluminium", "alloy", "steel", "stainless",
    "titanium", "magnesium", "plastic", "rubber", "vinyl", "nylon", "abs",
    "polyurethane", "foam", "sponge", "mesh", "screen", "filter", "filtration",
    "strainer", "element", "cartridge", "paper", "pleated", "gauze", "wire",
    "cloth", "oiled", "snorkel", "resonator", "baffle", "chamber", "expansion",
    "pipe", "header", "midpipe", "muffler", "silencer", "can", "canister", "tip",
    "end", "cap", "rivet", "rivets", "band", "clamp", "spring", "hook", "loop",
    "hanger", "bracket", "isolator", "rubber", "mount", "damper", "heat",
    "shield", "guard", "cover", "plate", "skid", "sump", "bash", "radiator",
    "grille", "louver", "fin", "fins", "core", "tank", "petcock", "valve",
    "lever", "knob", "dial", "switch", "button", "push", "pull", "screw",
    "twist", "turn", "off", "reserve", "prime", "vacuum", "diaphragm", "rebuild",
    "kit", "parts", "part", "number", "numbers", "oem", "aftermarket", "genuine",
    "replacement", "gasket", "seal", "seals", "ring", "rings", "bearing",
    "bearing", "retaining", "lock", "wave", "flat", "split", "star", "sealing",
    "copper", "torque", "sequence", "pattern", "crisscross", "diagonal",
    "evenly", "progressively", "stages", "increment", "increments", "final",
    "pre-torque", "snug", "sequence", "order", "steps", "step", "procedure",
    "procedures", "caution", "warning", "note", "notice", "important", "danger",
    "hazard", "safe", "safety", "protective", "protection", "eye", "hand",
    "hands", "gloves", "goggles", "glasses", "respirator", "mask", "ventilation",
    "ventilated", "flame", "spark", "fire", "explosion", "flammable",
    "combustible", "toxic", "poisonous", "poison", "inhalation", "ingest",
    "swallow", "skin", "contact", "flush", "water", "soap", "physician",
    "medical", "emergency", "control", "battery", "acid", "electrolyte",
    "sulfuric", "lead", "plates", "hydrometer", "specific", "gravity", "charge",
    "charger", "charging", "recharge", "rate", "amps", "amperes", "current",
    "voltage", "volts", "dc", "ac", "polarity", "polarities", "positive",
    "negative", "terminal", "terminals", "cable", "cables", "jumper", "jump",
    "box", "booster", "dead", "discharged", "sulfation", "sulfated", "distilled",
    "inhibitor", "protector", "spray", "grease", "baking", "soda", "neutralize",
    "acid", "neutralizer", "spill", "spills", "spillage", "wipe", "rag",
    "dispose", "disposal", "recycle", "recycled", "hazardous", "waste", "osha",
    "epa", "msds", "material", "data", "sheet", "hazard", "hazards", "personal",
    "equipment", "ppe", "eyewear", "face", "shield", "apron", "boots", "long",
    "sleeves", "clothing", "hair", "jewelry", "loose", "clothing", "engine",
    "running", "exhaust", "carbon", "monoxide", "odorless", "colorless",
    "deadly", "fatal", "asphyxiation", "vented", "outdoors", "outside", "open",
    "air", "closed", "garage", "enclosed", "space", "never", "run", "idle",
    "idling", "operate", "operation", "operator", "operating", "instructions",
    "instruction", "manual", "handbook", "guide", "owner", "owners", "service",
    "workshop", "repair", "overhaul", "maintenance", "schedule", "periodic",
    "inspection", "check", "checks", "checking", "inspect", "inspected", "visual",
    "verify", "verified", "check", "ensure", "make", "sure", "confirm", "certain",
    "caution", "cautions", "avoid", "avoiding", "prevent", "preventing",
    "prevention", "precaution", "precautions", "warning", "warnings", "danger",
    "dangers", "note", "notes", "notice", "notices", "important", "tip", "tips",
    "hint", "hints", "reminder", "reminders", "remember", "failure", "failures",
    "fail", "failed", "failing", "causes", "cause", "causing", "caused", "result",
    "results", "resulting", "lead", "leads", "leading", "may", "might", "can",
    "could", "will", "would", "should", "must", "shall", "never", "always",
    "only", "just", "also", "then", "than", "this", "these", "those", "there",
    "their", "they", "them", "its", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "having", "with", "without", "within", "into",
    "onto", "from", "for", "of", "in", "on", "at", "by", "as", "or", "and", "not",
    "no", "yes", "if", "when", "while", "during", "before", "after", "until",
    "unless", "although", "though", "because", "since", "so", "such", "each",
    "every", "all", "any", "some", "many", "much", "more", "most", "less",
    "least", "other", "another", "same", "different", "similar", "various",
    "several", "few", "both", "either", "neither", "one", "two", "three", "four",
    "five", "six", "seven", "eight", "nine", "ten", "first", "second", "third",
    "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "next",
    "last", "previous", "final", "initial", "start", "begin", "finish", "complete",
    "end", "continue", "repeat", "again", "back", "return", "remove", "removing",
    "removed", "install", "installing", "installed", "replace", "replacing",
    "replaced", "repair", "repairing", "repaired", "clean", "cleaning", "cleaned",
    "inspect", "inspecting", "inspected", "adjust", "adjusting", "adjusted",
    "tighten", "tightening", "tightened", "loosen", "loosening", "loosened",
    "torque", "torquing", "torqued", "measure", "measuring", "measured", "check",
    "checking", "checked", "test", "testing", "tested", "troubleshoot",
    "troubleshooting", "diagnose", "diagnosis", "diagnostic", "fault", "faults",
    "problem", "problems", "issue", "issues", "symptom", "symptoms", "remedy",
    "solution", "solutions", "fix", "fixes", "fixed", "correct", "incorrect",
    "properly", "improperly", "correctly", "incorrectly", "carefully", "gently",
    "slowly", "quickly", "firmly", "securely", "snugly", "tightly", "loosely",
    "evenly", "completely", "fully", "partially", "slightly", "approximately",
    "roughly", "about", "around", "near", "close", "far", "high", "low", "hot",
    "cold", "warm", "cool", "dry", "wet", "clean", "dirty", "fresh", "new",
    "old", "used", "good", "bad", "damaged", "broken", "cracked", "leaking",
    "leak", "leaks", "leaked", "seeping", "seepage", "drip", "dripping", "drops",
    "drop", "stain", "staining", "residue", "buildup", "deposit", "deposits",
    "sludge", "varnish", "gum", "gummed", "sticky", "grime", "dirt", "dust",
    "debris", "contamination", "contaminated", "contaminant", "contaminants",
    "foreign", "material", "particles", "particle", "metal", "shavings", "chips",
    "filings", "grit", "sand", "mud", "water", "moisture", "condensation", "rust",
    "rusted", "corroded", "pitted", "scored", "scratched", "worn", "rounded",
    "chipped", "cracked", "fractured", "fatigued", "stretched", "sagging",
    "collapsed", "deformed", "distorted", "bent", "twisted", "warped",
    "overheated", "burnt", "burned", "scorched", "melted", "charred",
    "discolored", "blued", "blackened", "heat", "tinting", "discoloration",
    "speckled", "spotted", "stained", "oily", "greasy", "crusty", "caked",
    "hardened", "brittle", "soft", "spongy", "mushy", "sticky", "tacky", "film",
    "coating", "layer", "thin", "thick", "uniform", "uneven", "patchy", "streaky",
    "blotchy", "smeared", "smudged", "unclear", "faded", "illegible", "readable",
    "legible", "stamped", "cast", "raised", "recessed", "embossed", "etched",
    "engraved", "painted", "printed", "marked", "arrow", "arrows", "index",
    "line", "lines", "dot", "dots", "align", "aligns", "aligned", "alignment",
    "marks", "timing", "tdc", "mark", "top", "dead", "center", "bottom",
    "valve", "timing", "ignition", "cam", "timing", "mark", "punch", "dot",
    "centerline", "notch", "groove", "slot", "keyway", "tooth", "count",
    "links", "pins", "rollers", "plates", "chain", "length", "slack", "free",
    "play", "deflection", "movement", "travel", "stroke", "full", "partial",
    "resistance", "drag", "binding", "roughness", "smooth", "smoothly", "freely",
    "stiff", "stiffly", "spring", "rate", "preload", "sag", "static", "rider",
    "race", "compression", "damping", "rebound", "high", "speed", "low",
    "adjuster", "clicker", "clicks", "turns", "out", "in", "seat", "height",
    "ground", "clearance", "wheelbase", "rake", "trail", "offset", "fork",
    "length", "travel", "rear", "wheel", "front", "dry", "weight", "wet",
    "curb", "gvw", "gawr", "payload", "load", "capacity", "fuel", "capacity",
    "consumption", "mileage", "range", "reserve", "engine", "oil", "change",
    "filter", "coolant", "transmission", "fork", "level", "height", "weight",
    "spring", "tire", "size", "pressure", "cold", "hot", "loaded", "solo",
    "two-up", "psi", "kpa", "bar", "recommended", "specified", "standard",
    "service", "limit", "wear", "minimum", "thickness", "diameter", "maximum",
    "runout", "clearance", "ring", "gap", "end", "side", "thrust", "journal",
    "bearing", "valve", "intake", "exhaust", "clearance", "cold", "hot",
    "lash", "tappet", "shim", "size", "thickness", "bucket", "diameter", "cam",
    "lobe", "height", "lift", "duration", "opening", "closing", "advance",
    "retard", "degrees", "btdc", "atdc", "bdc", "dwell", "angle", "point",
    "gap", "spark", "plug", "type", "heat", "range", "electrode", "torque",
    "wrench", "setting", "ft-lbs", "ft", "lbs", "in-lbs", "in", "nm", "n-m",
    "n.m", "kilogram-meter", "kilogram", "centimeter", "pound-foot", "pound-inch",
    "foot-pound", "inch-pound", "gram-centimeter", "meter-kilogram", "newton-meter",
    "newton", "millimeter", "millimeter", "centimeter", "meter", "inch", "foot",
    "pound", "ounce", "gram", "kilogram", "liter", "cc", "cubic", "inch", "displacement",
    "compression", "ratio", "psi", "kpa", "mpa", "bar", "kg/cm2", "kgf/cm2",
    "kgf/cm2", "gal", "qt", "pt", "fl", "oz", "lbs", "oz", "in", "ft", "yd",
    "mi", "km", "mph", "kph", "km/h", "rpm", "r/min", "min", "max", "approx",
    "temp", "temperature", "degrees", "fahrenheit", "celsius", "centigrade",
    "kelvin", "symbol", "symbols", "circuit", "wiring", "diagram", "schematic",
    "wire", "color", "colors", "code", "codes", "legend", "key", "connector",
    "pinout", "pin-out", "terminal", "stripe", "stripes", "solid", "tracer",
    "trace", "base", "main", "primary", "secondary", "ground", "positive",
    "negative", "battery", "ignition", "lighting", "charging", "starting",
    "starter", "running", "kill", "engine", "stop", "switch", "handlebar",
    "switches", "left", "right", "control", "controls", "throttle", "grip",
    "twist", "cable", "housing", "oil", "pump", "choke", "hot", "start", "knob",
    "fast", "idle", "adjuster", "speed", "screw", "pilot", "mixture", "air",
    "fuel", "drain", "float", "bowl", "body", "cap", "slide", "diaphragm",
    "needle", "jet", "clip", "position", "main", "pilot", "holder", "emulsion",
    "tube", "starter", "choke", "valve", "seat", "height", "level", "accelerator",
    "check", "ball", "spring", "linkage", "rod", "nozzle", "squirt", "passage",
    "idle", "port", "transfer", "port", "main", "air", "air", "jet", "pilot",
    "cut-off", "valve", "coasting", "enrichener", "coasting", "enrichener",
    "valve", "coasting", "enrichener", "diaphragm", "coasting", "enricher",
    "deceleration", "valve", "decel", "valve", "air", "cutoff", "valve", "slide",
    "cutaway", "jet", "sizes", "size", "numbering", "keihin", "mikuni",
    "dellorto", "weber", "bing", "amal", "cv", "kf", "cr", "fcr", "pwk",
    "pwk38", "pwk40", "flat", "slide", "round", "slide", "constant", "velocity",
    "constant", "vacuum", "butterfly", "slide", "throttle", "body", "fuel",
    "injection", "injector", "throttle", "plate", "shaft", "tps", "position",
    "sensor", "map", "manifold", "absolute", "pressure", "intake", "air",
    "temperature", "coolant", "pressure", "atmospheric", "barometric", "aux",
    "air", "valve", "fast", "idle", "valve", "wax", "valve", "idle", "air",
    "control", "stepper", "motor", "injector", "fuel", "rail", "pressure",
    "regulator", "fuel", "pump", "strainer", "sock", "filter", "screen", "fuel",
    "filter", "fuel", "hose", "fuel", "line", "fuel", "tank", "fuel", "cock",
    "petcock", "fuel", "tap", "reserve", "on", "off", "prime", "vent", "tube",
    "breather", "tube", "overflow", "tube", "drain", "tube", "tank", "cap",
    "fuel", "filler", "neck", "fuel", "gauge", "level", "sender", "float",
    "sender", "unit", "tank", "decal", "knee", "pad", "rubber", "tank", "mount",
    "rubber", "grommet", "tank", "bolt", "tank", "bracket", "tank", "cushion",
    "tank", "strap", "tank", "trim", "seat", "seat", "base", "foam", "seat",
    "cover", "staples", "seat", "hinge", "seat", "latch", "seat", "lock", "seat",
    "release", "seat", "cowl", "tail", "section", "tail", "fairing", "side",
    "cover", "side", "panel", "side", "fairing", "lower", "fairing", "upper",
    "fairing", "nose", "cowl", "front", "mask", "headlight", "cowl", "windscreen",
    "windshield", "screen", "wind", "deflector", "mirrors", "mirror", "stalks",
    "turn", "signals", "indicators", "front", "turn", "signal", "rear", "turn",
    "signal", "tail", "light", "brake", "light", "license", "plate", "bracket",
    "fender", "mudguard", "hugger", "chain", "guard", "chain", "cover", "sprocket",
    "cover", "front", "sprocket", "cover", "rear", "fender", "inner", "fender",
    "battery", "box", "battery", "tray", "battery", "hold", "down", "battery",
    "strap", "battery", "cable", "boot", "terminal", "cover", "rubber", "boot",
    "starter", "motor", "starter", "clutch", "starter", "gear", "starter",
    "shaft", "starter", "button", "start", "switch", "kill", "switch", "engine",
    "stop", "switch", "right", "handlebar", "switch", "left", "handlebar", "switch",
    "dimmer", "switch", "high", "low", "beam", "turn", "signal", "switch", "horn",
    "button", "clutch", "lever", "front", "brake", "lever", "rear", "brake",
    "pedal", "shift", "lever", "gear", "shift", "lever", "shift", "pedal",
    "shift", "shaft", "shift", "linkage", "tie", "rod", "ball", "joint", "rod",
    "ends", "left", "footpeg", "right", "footpeg", "rider", "footpeg", "passenger",
    "footpeg", "footpeg", "bracket", "footpeg", "mount", "footpeg", "rubber",
    "side", "stand", "center", "stand", "main", "stand", "prop", "stand",
    "kickstand", "kick", "stand", "spring", "side", "stand", "switch", "sidestand",
    "switch", "clutch", "switch", "neutral", "switch", "oil", "pressure", "switch",
    "temperature", "sender", "fan", "switch", "thermo", "switch", "coolant",
    "temperature", "switch", "brake", "light", "switch", "front", "stop", "switch",
    "rear", "stop", "switch", "oil", "level", "switch", "fuel", "level", "sender",
    "speed", "sensor", "wheel", "speed", "sensor", "vehicle", "speed", "sensor",
    "abs", "sensor", "tone", "ring", "encoder", "ring", "rotor", "slotted",
    "ring", "hall", "effect", "sensor", "reed", "switch", "pickup", "coil",
    "pulser", "coil", "source", "coil", "exciter", "coil", "trigger", "coil",
    "signal", "coil", "charge", "coil", "lighting", "coil", "stator", "coil",
    "stator", "assembly", "flywheel", "rotor", "magnet", "flywheel", "magneto",
    "magneto", "assembly", "regulator", "rectifier", "voltage", "regulator",
    "rectifier", "assembly", "diode", "rectifier", "regulator", "unit", "charge",
    "coil", "lighting", "coil", "battery", "charging", "system", "alternator",
    "ac", "generator", "acg", "generator", "magneto", "ignition", "system",
    "ignition", "coil", "primary", "secondary", "winding", "spark", "plug", "cap",
    "resistor", "cap", "resister", "cap", "boot", "spark", "plug", "wire", "high",
    "tension", "lead", "ht", "lead", "coil", "lead", "suppressor", "cap", "ngk",
    "denso", "champion", "bosch", "autolite", "motorcraft", "splitfire", "e3",
    "iridium", "platinum", "standard", "resistor", "non-resistor", "projected",
    "tip", "non-projected", "tip", "extended", "reach", "reach", "thread",
    "diameter", "hex", "size", "gap", "torque", "angle", "seat", "crush", "washer",
    "gasket", "seal", "ring", "insulator", "terminal", "nut", "stud", "electrode",
    "ground", "electrode", "side", "electrode", "center", "electrode", "insulator",
    "rib", "shell", "hex", "nut", "cooling", "fins", "threads", "reaches", "into",
    "combustion", "chamber", "heat", "range", "number", "ngk", "bpr6es", "bpr7es",
    "bpr8es", "br8es", "cr8e", "cr9e", "cr10e", "dr8ea", "dr9ea", "x24esr-u",
    "d8ea", "w24es-u", "w27es-u", "w20ep-u", "w22ep-u", "bp6es", "bp7es", "bp8es",
} | WORD_DICT

FUNCTION_WORDS = {
    "a", "an", "the", "and", "or", "but", "nor", "for", "to", "of", "in", "on",
    "at", "by", "from", "with", "without", "as", "into", "onto", "over", "under",
    "between", "through", "per", "than", "that", "which", "who", "whom", "whose",
    "when", "while", "if", "then", "else", "is", "are", "was", "were", "be",
    "been", "being", "am", "do", "does", "did", "has", "have", "had", "may",
    "might", "can", "could", "will", "would", "shall", "should", "must", "not",
    "no", "any", "some", "each", "every", "all", "both", "either", "neither",
    "this", "these", "those", "there", "their", "they", "them", "its", "it",
    "his", "her", "our", "your", "my", "we", "you", "he", "she", "i", "up",
    "down", "out", "off", "so", "such", "about", "after", "before", "during",
    "until", "unless", "although", "though", "because", "since", "within",
    "along", "across", "against", "around", "behind", "below", "beneath",
    "beside", "beyond", "inside", "outside", "upon", "toward", "towards",
    "underneath", "via", "vs", "etc", "approx", "including", "like", "near",
}

ENGLISH_STOPWORDS = {
    "the", "and", "of", "to", "in", "is", "for", "with", "on", "that", "this",
    "be", "are", "as", "by", "or", "from", "at", "an", "it", "not", "if", "you",
    "can", "will", "has", "have", "was", "were", "which", "when", "remove",
    "install", "check", "tighten", "engine", "bolt", "screw", "valve", "oil",
    "must", "should", "may", "do", "does", "use", "using", "used", "into",
    "then", "than", "there", "their", "these", "those", "also", "only", "all",
    "any", "each", "other", "more", "most", "some", "such", "but", "so",
    "no", "nor", "before", "after", "during", "while", "where", "why", "how",
    "what", "who", "which", "its", "it's", "is", "are", "was", "were", "been",
}

# Curated, case-sensitive-lowercase OCR spelling fixes.  These are only applied
# to prose blocks (never tables, figures or codes) and only in an English or
# English-context paragraph.
WORD_FIXES = {
    "boit": "bolt", "piug": "plug", "fiuid": "fluid", "vaive": "valve",
    "darnage": "damage", "symboi": "symbol", "pistan": "piston",
    "ignitian": "ignition", "cluteh": "clutch", "battary": "battery",
    "carburator": "carburetor", "cylindar": "cylinder", "cylinde": "cylinder",
    "batween": "between", "nacessary": "necessary", "ramove": "remove",
    "ramoval": "removal", "ramoving": "removing", "tightan": "tighten",
    "follawing": "following", "foliowing": "following", "adjustmant": "adjustment",
    "positian": "position", "specifiad": "specified", "whila": "while",
    "chack": "check", "valye": "valve", "axhaust": "exhaust",
    "deteriaration": "deterioration", "fastenars": "fasteners",
    "torqua": "torque", "torqu": "torque", "dovble": "double",
    "dasign": "design", "mantioned": "mentioned", "instailing": "installing",
    "needad": "needed", "installad": "installed", "bafore": "before",
    "cantact": "contact", "thraugh": "through", "damag": "damage",
    "ara": "are", "tha": "the", "tbe": "the", "tbat": "that", "tban": "than",
    "wilh": "with", "witb": "with", "fram": "from", "mot": "not",
    "lnspection": "inspection", "lnstallation": "installation",
    "lnstall": "install", "lnspect": "inspect", "lnsert": "insert",
    "lgnition": "ignition", "mran": "mean", "mear": "mean", "gude": "guide",
    "chek": "check", "remowe": "remove", "instali": "install",
    "instiall": "install", "removai": "removal", "cyiinder": "cylinder",
    "piiston": "piston", "sparkpiug": "sparkplug", "o-rings": "O-rings",
    "io": "to", "atention": "attention", "attantion": "attention",
    "boits": "bolts", "vaives": "valves", "piugs": "plugs",
    "needie": "needle", "needies": "needles", "hoider": "holder",
    "baffie": "baffle", "smail": "small", "piay": "play",
    "sieeve": "sleeve", "cabie": "cable", "handiing": "handling",
    "ciosed": "closed", "valtage": "voltage", "whan": "when",
    "systam": "system", "engina": "engine", "angine": "engine",
    "moter": "motor", "quide": "guide", "availabie": "available",
    "raplace": "replace", "ofthe": "of the", "atthe": "at the",
    "tuel": "fuel", "sembly": "assembly", "moval": "removal",
    "nector": "connector", "nectors": "connectors",
    "ciutch": "clutch", "elutch": "clutch", "walve": "valve",
    "crankease": "crankcase", "camshatt": "camshaft",
    "crankshatt": "crankshaft", "shatt": "shaft", "shait": "shaft",
    "systern": "system", "frorn": "from", "trom": "from",
    "primarv": "primary", "hattery": "battery", "purnp": "pump",
    "darnper": "damper", "surtace": "surface", "betore": "before",
    "switeh": "switch", "internai": "internal", "terminais": "terminals",
    "eylinder": "cylinder", "cvlinder": "cylinder", "elther": "either",
    "lirnit": "limit", "idie": "idle", "piates": "plates",
    "hrake": "brake", "puil": "pull",
    "replacernent": "replacement", "assernbly": "assembly",
    "disassernbly": "disassembly", "diagrarn": "diagram",
    "nolse": "noise", "fiemove": "remove", "threadiocker": "threadlocker",
    "rernoval": "removal", "guageon": "gudgeon", "throtile": "throttle",
    "aajusting": "adjusting", "fita": "fit a", "spindie": "spindle",
    "nippie": "nipple",
}

UNIT_FIX_PATTERNS = [
    (re.compile(r"\bIbf(?=[-·.\s]?(?:ft|in)\b)"), "lbf", "unit_lbf_prefix"),
    (re.compile(r"(?<![A-Za-z])Ib(?=[-·](?:ft|in|lbs)\b)"), "lb", "unit_lb_prefix"),
    (re.compile(r"(?<![A-Za-z])bf-ft\b"), "lbf-ft", "unit_bf_ft"),
    (re.compile(r"\bIbf(?=\b)"), "lbf", "unit_lbf"),
    (re.compile(r"(?<![A-Za-z])Ib(?=[-·])"), "lb", "unit_lb"),
    (re.compile(r"\bIbs\b"), "lbs", "unit_lbs"),
    (re.compile(r"\bN['’]m\b"), "N·m", "unit_Nm"),
    (re.compile(r"\bPGM-Fl\b"), "PGM-FI", "unit_pgmfi"),
    (re.compile(r"\bPGM-Fi\b"), "PGM-FI", "unit_pgmfi2"),
    (re.compile(r"\bmrn\b"), "mm", "unit_mm"),
]

BILINGUAL_WORD_FIXES = {
    "miantenere": "mantenere",
    "delia": "della",
    "liguido": "liquido",
    "scintilie": "scintille",
    "contenrtore": "contenitore",
    "conaition": "condition",
    "controtlare": "controllare",
    "spigoli": "spigoli",
    "puleggie": "pulegge",
    "motocicio": "motociclo",
    "controlio": "controllo",
    "guamizione": "guarnizione",
    "fimuovere": "rimuovere",
    "aimontaggio": "rimontaggio",
    "aimontare": "rimontare",
    "prescritia": "prescritta",
    "fievisione": "revisione",
    "rosettà": "rosetta",
    "bielia": "biella",
    "molia": "molla",
    "folie": "folle",
    "cartelie": "cartelle",
    "shilare": "sfilare",
    "cavalietto": "cavalletto",
    "forcelia": "forcella",
    "forcelione": "forcellone",
    "selia": "sella",
    "telaro": "telaio",
    "racordo": "raccordo",
    "posizinato": "posizionato",
    "raffreddanento": "raffreddamento",
    "eleitroventola": "elettroventola",
    "bilanceri": "bilancieri",
    "bilancere": "bilanciere",
    "delie": "delle",
    "laterai": "laterali",
    "rimuoverl": "rimuoverlo",
    "rimuoverlì": "rimuoverlo",
    "eccesive": "eccessive",
    "eccesivo": "eccessivo",
    "esiccamento": "essiccamento",
    "segulto": "seguito",
    "elberino": "alberino",
    "sovrapressione": "sovrappressione",
}

ITALIAN_WORD_HINTS = {
    "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "di", "del",
    "dello", "della", "dei", "degli", "delle", "che", "non", "per", "con",
    "sono", "essere", "questo", "questa", "questi", "queste", "come",
    "alla", "alle", "nel", "nella", "sul", "sulla", "tra", "fra", "quando",
    "deve", "devono", "verificare", "controllare", "rimuovere", "installare",
    "serrare", "olio", "motore", "vite", "dado", "guarnizione", "olio",
    "frizione", "impianto", "livello", "liquido", "spurgo", "serbatoio",
    "coperchio", "lato", "testa", "posteriore", "anteriore", "semicarter",
    "rasamento", "rosetta", "ingranaggio", "collettore", "scarico",
    "aspirazione", "distribuzione", "cinghia", "puleggia", "pulegge",
    "collare", "molle", "molla", "girante", "tenuta", "meccanica",
    "coperchio", "specchietti", "retrovisori", "carene", "interruttore",
    "frizione", "impianto", "pompa", "valvola", "raccordo", "tubazione",
    "supporto", "particolare", "particolari", "operazione", "operazioni",
    "smontaggio", "rimontaggio", "sostituzione", "controllo", "verifica",
}


def looks_italian_block(text: str) -> bool:
    lower = text.lower()
    if any(ch in lower for ch in "àèéìòù"):
        return True
    words = re.findall(r"[a-z']+", lower)
    if not words:
        return False
    hints = sum(1 for word in words if word in ITALIAN_WORD_HINTS)
    return hints >= 1 and (len(words) <= 6 or hints / len(words) >= 0.12)

PROSE_FIX_PATTERNS = [
    (re.compile(r"\bnotto\b"), "not to"),
    (re.compile(r"\bcarefulnotto\b", re.I), lambda m: "Careful not to" if m.group(0)[:1].isupper() else "careful not to"),
    (re.compile(r"\badjustmentis\b", re.I), lambda m: "adjustment is" if not m.group(0)[:1].isupper() else "Adjustment is"),
    (re.compile(r"\bforeach\b", re.I), lambda m: "for each" if not m.group(0)[:1].isupper() else "For each"),
    (re.compile(r"\bItis\b"), "It is"),
    (re.compile(r"\bnotnecessary\b", re.I), lambda m: "not necessary" if not m.group(0)[:1].isupper() else "Not necessary"),
    (re.compile(r"\binyour\b", re.I), lambda m: "in your" if not m.group(0)[:1].isupper() else "In your"),
    (re.compile(r"\bwitha\b", re.I), lambda m: "with a" if not m.group(0)[:1].isupper() else "With a"),
    (re.compile(r"\bAcontaminated\b"), "A contaminated"),
    (re.compile(r"\bcylclearance\b", re.I), "cylinder clearance"),
    (re.compile(r"\bCylclearance\b"), "Cylinder clearance"),
    (re.compile(r"\bM 40x7,5\b"), "M 40x1,5"),
    (re.compile(r"\bM 15x71\b"), "M 15x1"),
    (re.compile(r"\bM 14x15\b"), "M 14x1,5"),
    (re.compile(r"\bM 16x[ÎI],5\b"), "M 16x1,5"),
    (re.compile(r"\b13758\b"), "1375B"),
    (re.compile(r"\bLOCKS oppure\b"), "LOCK 5 oppure"),
    (re.compile(r"Tolleranza \+5%"), "Tolleranza ±5%"),
]

BULLET_CHARS = "•·●○◦▪▫■□►▶▸‣⁃∙*°"
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[" + re.escape(BULLET_CHARS) + r"]+\s*)+")
BUL_RE = BULLET_PREFIX_RE
NUM_BULLET_RE = re.compile(r"^\s*(\d{1,2})\s*[.)]\s+(?=[A-Za-z(])")
NOISY_BULLET_LI_RE = re.compile(
    r"^\s*(?:(?:[" + re.escape(BULLET_CHARS) + r"¢«®©°]+\s*)|(?:[e¢]\s+(?=[A-Z0-9(])))+"
)
LABEL_WORD = r"(NOTE|NOTICE|WARNING|CAUTION|DANGER)"
LABEL_ONLY_RE = re.compile(r"^\s*(?:[aA@&¢®©•·*|!]\s*)*" + LABEL_WORD + r"\s*:?\s*$", re.I)
LABEL_BODY_RE = re.compile(r"^\s*(?:[aA@&¢®©•·*|!]\s*)*" + LABEL_WORD + r"\s*:\s*(\S.*)$", re.I | re.S)
LABEL_ANY_RE = re.compile(r"\b" + LABEL_WORD + r"\b", re.I)
TOC_LEADER_RE = re.compile(r"(?:\.{4,}|…{2,}|·{3,}).*\d+\s*$")
PUNCT_END_RE = re.compile(r"[.!?][\"'”’)\]]*\s*$")
DATA_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:mm|cm|m|in|ft|lb|lbs|kg|g|N|Nm|N·m|N-m|rpm|V|A|W|°|C|F|psi|kPa|MPa|cc|ml|L|oz|Hz|Ω|ohm)\b",
    re.I,
)
SEPARATOR_RE = re.compile(r"^[\s\-_=~—–.·•*]{4,}$")
PAGE_FURNITURE_RE = re.compile(
    r"^(?:(?:\d{1,3}-\d{1,3})\s+[A-Z][A-Z /&'()\-]{3,}"
    r"|[A-Z][A-Z /&'()\-]{3,}\s+\d{1,3}[-.]\d{1,3})$"
)


def is_page_furniture_text(text: str) -> bool:
    text = norm_space(text)
    if not text or len(text) > 90:
        return False
    return bool(PAGE_FURNITURE_RE.match(text))


FURNITURE_STOPWORDS = {"AND", "OR", "THE", "OF", "FOR", "TO", "IN", "A", "AN", "SECTION", "CHAPTER"}


def furniture_title_words(text: str) -> set[str]:
    m = re.match(r"^(\d{1,3}-\d{1,3})\s+(.+)$", text)
    if m:
        title = m.group(2)
    else:
        m = re.match(r"^(.+?)\s+(\d{1,2}[-.]\d{1,3})$", text)
        if not m:
            return set()
        title = m.group(1)
    return {w for w in re.findall(r"[A-Z]{2,}", title.upper()) if w not in FURNITURE_STOPWORDS}


def is_page_furniture_for_chapter(text: str, chapter_title: str) -> bool:
    """Only drop a header-like line when its title matches its chapter.

    A line such as "MODEL IDENTIFICATION 1-3" is a TOC/index entry, not a
    running header; dropping all uppercase page-number lines erased genuine
    TOC contents from rebuilt manuals.
    """
    if not is_page_furniture_text(text):
        return False
    title_words = furniture_title_words(norm_space(text))
    chapter_words = {
        w for w in re.findall(r"[A-Z]{2,}", (chapter_title or "").upper())
        if w not in FURNITURE_STOPWORDS
    }
    if not title_words:
        return False
    if not chapter_words:
        return True
    return title_words <= chapter_words
NUMBER_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]+(?:[-./][A-Za-z0-9]+)*(?![A-Za-z0-9])")
WORD_TOKEN_RE = re.compile(r"[A-Za-z]+(?:[-’'][A-Za-z]+)*")

HEADING_KEYWORDS = {
    "GENERAL", "INFORMATION", "SPECIFICATIONS", "SPECIFICATION", "MAINTENANCE",
    "INSPECTION", "ADJUSTMENT", "ADJUSTMENTS", "REMOVAL", "INSTALLATION",
    "DISASSEMBLY", "ASSEMBLY", "REASSEMBLY", "OVERHAUL", "TROUBLESHOOTING",
    "TROUBLE", "DIAGNOSIS", "DIAGNOSTICS", "OPERATION", "OPERATING",
    "INSTRUCTIONS", "INTRODUCTION", "FOREWORD", "PREFACE", "CONTENTS",
    "OVERVIEW", "GENERAL INFORMATION", "SPECIAL TOOLS", "SPECIAL TOOL",
    "TIGHTENING", "TORQUE", "TORQUE VALUES", "LUBRICATION", "COOLING",
    "ELECTRICAL", "ELECTRICAL SYSTEM", "IGNITION", "CHARGING", "STARTING",
    "LIGHTING", "FUEL", "EXHAUST", "ENGINE", "TRANSMISSION", "CLUTCH",
    "SUSPENSION", "BRAKES", "BRAKE", "WHEELS", "TIRES", "TIRES", "FRAME",
    "BODYWORK", "BODY", "WIRING", "DIAGRAM", "DIAGRAMS", "WIRING DIAGRAM",
    "PROCEDURE", "PROCEDURES", "CHECKS", "CHECK", "SERVICE", "SERVICING",
    "EXPLODED VIEW", "EXPLODED", "VIEW", "PARTS", "PART", "TOOLS", "TOOL",
    "CLEANING", "PREPARATION", "STORAGE", "TESTING", "TEST", "MEASUREMENT",
    "MEASUREMENTS", "SYMPTOM", "SYMPTOMS", "CAUSE", "CAUSES", "REMEDY",
    "REMEDIES", "WARNING", "CAUTION", "NOTE", "NOTICE", "DANGER", "PRECAUTION",
    "PRECAUTIONS", "SYMBOLS", "SYMBOL", "ABBREVIATIONS", "ABBREVIATION",
    "CONVERSION", "CONVERSION TABLE", "GENERAL", "DATA", "VALUES", "VALUE",
}

REPORT_KEYS = (
    "paragraphs_merged", "heading_lines_merged", "headings_promoted",
    "list_markers_cleaned", "lists_grouped", "list_items_added",
    "callouts_converted", "callout_bodies_attached", "callouts_deduplicated",
    "callout_labels_normalized", "label_only_callouts_kept",
    "separators_removed", "spelling_fixes", "unit_fixes", "bigrams_used",
    "strong_runs_merged", "empty_lists_removed", "page_furniture_removed",
    "hyphen_joins", "headings_demoted",
)


# ---------------------------------------------------------------------------
# Small text helpers
# ---------------------------------------------------------------------------

def norm_space(value: str) -> str:
    value = value.replace("\u00a0", " ").replace("\u00ad", "")
    return re.sub(r"\s+", " ", value).strip()


def plain(tag: Tag) -> str:
    return norm_space(tag.get_text(" ", strip=True))


def text_nodes(tag: Tag):
    for child in tag.children:
        if isinstance(child, NavigableString) and not isinstance(child, Comment):
            yield child
        elif isinstance(child, Tag):
            yield from text_nodes(child)


def first_text_node(tag: Tag):
    for node in text_nodes(tag):
        if str(node).strip():
            return node
    return None


def last_text_node(tag: Tag):
    last = None
    for node in text_nodes(tag):
        if str(node).strip():
            last = node
    return last


def strip_edges(tag: Tag, left: bool = False, right: bool = False) -> None:
    nodes = list(text_nodes(tag))
    if not nodes:
        return
    if left:
        for node in nodes:
            value = str(node)
            if not value:
                continue
            if not value.strip():
                node.extract()
                continue
            stripped = re.sub(r"^\s+", "", value)
            if stripped != value:
                node.replace_with(stripped)
            break
    nodes = list(text_nodes(tag))
    if right:
        for node in reversed(nodes):
            value = str(node)
            if not value:
                continue
            if not value.strip():
                node.extract()
                continue
            stripped = re.sub(r"\s+$", "", value)
            if stripped != value:
                node.replace_with(stripped)
            break


def word_join_text(a: str, b: str) -> tuple[str, str, str]:
    """Return (separator, trimmed_a, trimmed_b) joining two line fragments."""
    a = a.rstrip()
    b = b.lstrip()
    if not a or not b:
        return "", a, b
    if b[0] in ",.;:!?)]%":
        if b[0] == "." and len(b) > 1 and b[1].isdigit():
            return " ", a, b
        return "", a, b
    if a.endswith("-") and not a[:-1].endswith((" ", "\t")):
        stem = a[:-1]
        if stem and stem[-1].isalpha() and b[0].isalpha():
            m1 = re.search(r"([A-Za-z]+)$", stem)
            m2 = re.match(r"([A-Za-z]+)", b)
            w1 = m1.group(1) if m1 else ""
            w2 = m2.group(1) if m2 else ""
            joined = (w1 + w2).lower()
            if len(joined) >= 3 and joined in WORD_DICT:
                return "", stem, b
            if w1.lower() in WORD_DICT and w2.lower() in WORD_DICT and len(w1) >= 3 and len(w2) >= 3:
                return "-", stem, b
            return "", stem, b
        return "-", a[:-1], b
    return " ", a, b


def merge_tag(target: Tag, source: Tag, sep: str | None = None) -> Tag:
    a = plain(target)
    b = plain(source)
    if not b:
        return target
    if not a:
        target.clear()
        for child in list(source.contents):
            target.append(child.extract())
        return target
    if sep is None:
        joiner, a2, _b2 = word_join_text(a, b)
    else:
        joiner = sep
        a2 = a
    if a.endswith("-") and a2 != a:
        last = last_text_node(target)
        if last is not None:
            value = str(last).rstrip()
            if value.endswith("-"):
                last.replace_with(value[:-1])
    strip_edges(target, right=True)
    strip_edges(source, left=True)
    if joiner:
        target.append(NavigableString(joiner))
    for child in list(source.contents):
        target.append(child.extract())
    return target


def adjacent_strongs(root: Tag) -> int:
    count = 0
    for tag in list(root.find_all("strong")):
        if tag.parent is None:
            continue
        current = tag
        while True:
            nxt = current.next_sibling
            between_nodes = []
            while (
                nxt is not None
                and isinstance(nxt, NavigableString)
                and not isinstance(nxt, Comment)
                and not str(nxt).strip()
            ):
                between_nodes.append(nxt)
                nxt = nxt.next_sibling
            if not isinstance(nxt, Tag) or nxt.name != "strong":
                break
            for node in between_nodes:
                node.extract()
            a = plain(current)
            b = plain(nxt)
            attached_hyphen = a.endswith("-") and not a[:-1].endswith((" ", "\t"))
            joiner, a2, _b2 = word_join_text(a, b) if attached_hyphen else (" ", a, b)
            if attached_hyphen and a2 != a:
                last = last_text_node(current)
                if last is not None:
                    value = str(last).rstrip()
                    if value.endswith("-"):
                        last.replace_with(value[:-1])
            strip_edges(current, right=True)
            strip_edges(nxt, left=True)
            if joiner:
                current.append(NavigableString(joiner))
            for child in list(nxt.contents):
                current.append(child.extract())
            nxt.decompose()
            count += 1
    return count


def normalize_inline_whitespace(root: Tag) -> None:
    for node in list(root.find_all(string=True)):
        if isinstance(node, Comment):
            continue
        value = str(node)
        if not value:
            continue
        # Never rewrite table/figure/source-page payloads.
        ancestor = node.parent
        protected = False
        while isinstance(ancestor, Tag):
            if ancestor.name in ("h1", "h2", "table", "figure", "script", "style", "code", "pre"):
                protected = True
                break
            if any(c in ("source-page", "callout-label") for c in (ancestor.get("class") or [])):
                protected = True
                break
            ancestor = ancestor.parent
        if protected:
            continue
        new = value.replace("\u00a0", " ").replace("\u00ad", "")
        new = re.sub(r"[ \t\r\n]+", " ", new)

        def _clean_punct_space(match: re.Match[str]) -> str:
            punct = match.group(1)
            start = match.start()
            before = new[start - 1] if start > 0 else ""
            after = new[match.end(): match.end() + 1]
            if punct in ".," and before.isdigit() and after.isdigit():
                return match.group(0)
            return punct

        new = re.sub(r"\s+([,.;:!?])", _clean_punct_space, new)
        new = re.sub(r"\(\s+", "(", new)
        new = re.sub(r"\s+\)", ")", new)
        new = re.sub(r"([,;:])(?=[A-Za-z])", r"\1 ", new)
        if not re.search(r"https?://|www\.|\.[A-Za-z]{2,4}\b", new):
            new = re.sub(r"([.!?])(?=[A-Z][a-z])", r"\1 ", new)
        if new != value:
            node.replace_with(new)


# ---------------------------------------------------------------------------
# Corpus bigram model (for de-interleaving OCR line fragments)
# ---------------------------------------------------------------------------

BIGRAMS: dict[str, int] = {}
BIGRAM_CACHE: dict[str, int] = {}


def load_bigrams(path: Path | None) -> None:
    if path is None or not path.is_file():
        return
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:
        return
    if isinstance(data, dict):
        BIGRAMS.update({str(k): int(v) for k, v in data.items() if isinstance(v, (int, float))})
        score_fn = globals().get("score_continuation_text")
        if score_fn is not None and hasattr(score_fn, "cache_clear"):
            score_fn.cache_clear()


def bigram_score(left_text: str, right_text: str) -> int:
    left_words = WORD_TOKEN_RE.findall(left_text)
    right_words = WORD_TOKEN_RE.findall(right_text)
    if not left_words or not right_words:
        return 0
    key = (left_words[-1] + " " + right_words[0]).lower()
    if key in BIGRAM_CACHE:
        return BIGRAM_CACHE[key]
    score = BIGRAMS.get(key, 0)
    BIGRAM_CACHE[key] = score
    return score


# ---------------------------------------------------------------------------
# Heading / list / callout classification
# ---------------------------------------------------------------------------

STRONG_HEADING_WORDS = {
    "PRECAUTIONS", "PRECAUTION", "WARNING", "CAUTION", "NOTICE", "DANGER",
    "SPECIFICATIONS", "SPECIFICATION", "MAINTENANCE", "TROUBLESHOOTING",
    "DIAGNOSIS", "DIAGNOSTICS", "REMOVAL", "INSTALLATION", "DISASSEMBLY",
    "REASSEMBLY", "OVERHAUL", "INSPECTION", "ADJUSTMENT", "ADJUSTMENTS",
    "LUBRICATION", "TIGHTENING", "TORQUE", "OPERATION", "OPERATING",
    "INSTRUCTIONS", "INTRODUCTION", "FOREWORD", "PREFACE", "CONTENTS",
    "SERVICING", "CLEANING", "STORAGE", "PREPARATION", "TESTING",
    "MEASUREMENT", "MEASUREMENTS", "SYMPTOMS", "REMEDIES", "ABBREVIATIONS",
    "ABBREVIATION", "CONVERSION", "WIRING", "DIAGRAM", "DIAGRAMS",
    "SYMBOLS", "SYMBOL", "DATA", "TABLE", "TABLES", "VALUES", "VALUE",
    "PARTS", "PART", "GENERAL", "SERVICE", "INFORMATION",
}
IMPERATIVE_HEADING_STARTS = {
    "USE", "APPLY", "REMOVE", "INSTALL", "TIGHTEN", "LOOSEN", "CHECK",
    "MEASURE", "INSPECT", "REPLACE", "CLEAN", "DRAIN", "FILL", "CONNECT",
    "DISCONNECT", "ADJUST", "SET", "TURN", "PUSH", "PULL", "LIFT",
    "SUPPORT", "ROUTE", "POSITION", "ALIGN", "ADD", "OPEN", "CLOSE",
}
GENERIC_COMPONENT_WORDS = {
    "ENGINE", "CLUTCH", "BRAKES", "BRAKE", "SUSPENSION", "ELECTRICAL",
    "FUEL", "EXHAUST", "COOLING", "TRANSMISSION", "FRAME", "WHEELS", "TIRES",
    "IGNITION", "CHARGING", "STARTING", "LIGHTING", "BATTERY", "CYLINDER",
    "CRANKSHAFT", "PISTON", "CARBURETOR", "CARBURETTOR", "RADIATOR",
    "THERMOSTAT", "SWINGARM", "FORK", "SHOCK", "STEERING", "HANDLEBAR",
    "SEAT", "BODYWORK", "BODY", "GENERAL", "TOOLS", "TABLE", "VALUES",
}
CONNECTOR_END_WORDS = {
    "AND", "OR", "OF", "THE", "FOR", "IN", "TO", "WITH", "ON",
    "AT", "BY", "FROM", "AS", "&",
}
UPPER_CONNECTOR_END_WORDS = CONNECTOR_END_WORDS - {"IN", "ON", "TO", "AS"}


@lru_cache(maxsize=131072)
def looks_like_heading_text(text: str) -> bool:
    if not text or len(text) > 100:
        return False
    if text[0] not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ(":
        return False
    if LABEL_ONLY_RE.match(text) or LABEL_BODY_RE.match(text):
        return False
    if "|" in text or "\u2026" in text or "://" in text or "www." in text.lower():
        return False
    if "=" in text or "—" in text or "–" in text or "--" in text:
        return False
    if TOC_LEADER_RE.search(text) or SEPARATOR_RE.match(text):
        return False
    if DATA_RE.search(text):
        return False
    if re.search(r"\b(?:FIG|FIGURES?|PAGE|P\.)\b\.?\s*\d", text, re.I):
        return False
    if re.search(r"\s\d+(?:\s*[-–—]{1,2}\s*[\w§]{1,4})?\s*$", text):
        return False
    if re.search(r"\b\d{4,}[-/][A-Za-z0-9-]+\b", text):
        return False
    letters = sum(c.isalpha() for c in text)
    if letters < 4:
        return False
    if sum(c.isalnum() for c in text) / max(1, len(text)) < 0.72:
        return False
    words = WORD_TOKEN_RE.findall(text)
    if not words or len(words) > 11:
        return False
    if max(len(w) for w in words) < 3:
        return False
    if len(words) >= 4 and len({w.lower() for w in words}) <= max(1, len(words) // 2):
        return False
    if text.endswith((".", "?", "!")) and not text.endswith(("...",)):
        # headings rarely end sentence punctuation; abbreviations excluded
        return False
    alpha_chars = [c for c in text if c.isalpha()]
    if not alpha_chars:
        return False
    caps_ratio = sum(c.isupper() for c in alpha_chars) / len(alpha_chars)
    if caps_ratio < 0.9:
        return False
    if any(c.isdigit() for c in text):
        # allow a single technical digit only in strong heading phrases
        low_words = {w.upper() for w in words}
        if not (low_words & STRONG_HEADING_WORDS):
            return False
        if re.search(r"\b\d+[.\-/]\d+|\b\d{4,}\b|\b[A-Z]{1,4}-\d", text):
            return False
    return True


@lru_cache(maxsize=65536)
def heading_strength(text: str) -> int:
    words = [w.upper() for w in WORD_TOKEN_RE.findall(text)]
    if not words:
        return 0
    strong = sum(1 for w in words if w in STRONG_HEADING_WORDS)
    generic = sum(1 for w in words if w in GENERIC_COMPONENT_WORDS)
    if strong:
        return 3
    if generic:
        return 2
    if len(words) >= 2 and len(words) <= 7:
        return 1
    return 0


@lru_cache(maxsize=65536)
def is_sentence_like(text: str) -> bool:
    if not text:
        return False
    words = WORD_TOKEN_RE.findall(text)
    if len(words) < 5:
        return False
    lower = sum(1 for w in words if w[:1].islower())
    return lower >= 3 or (len(text) > 55 and len(words) >= 8)


def heading_continuation(prev_text: str, next_text: str) -> bool:
    prev_text = prev_text.strip()
    next_text = next_text.strip()
    if not prev_text or not next_text:
        return False
    if prev_text.endswith("-"):
        stem_match = re.search(r"([A-Za-z]+)-$", prev_text)
        next_match = re.match(r"([A-Za-z]+)", next_text)
        if stem_match and next_match:
            joined = (stem_match.group(1) + next_match.group(1)).lower()
            return joined in WORD_DICT
        return False
    words = re.findall(r"[A-Za-z&]+", prev_text)
    if words and words[-1].upper() in CONNECTOR_END_WORDS:
        return True
    if prev_text.endswith((",", "—", "/", "&")):
        return True
    if next_text[:1].islower():
        return True
    return False


def strip_bullet_markup(tag: Tag, kind: str) -> bool:
    text = plain(tag)
    if kind == "ol":
        match = NUM_BULLET_RE.match(text)
    else:
        match = BUL_RE.match(text)
        if match and not text[match.end():].strip():
            match = None
    if not match:
        return False
    # Count only non-whitespace marker characters: plain() normalises
    # whitespace, whereas the live text node may contain newlines/indentation.
    to_remove = sum(1 for char in match.group(0) if not char.isspace())
    removed = 0
    for node in list(text_nodes(tag)):
        if removed >= to_remove:
            break
        value = str(node)
        if not value:
            continue
        index = 0
        while index < len(value) and removed < to_remove:
            if not value[index].isspace():
                removed += 1
            index += 1
        node.replace_with(value[index:] if removed >= to_remove else "")
    for node in text_nodes(tag):
        value = str(node)
        if not value:
            continue
        stripped = value.lstrip()
        if stripped != value:
            node.replace_with(stripped)
            break
        if stripped:
            break
    for child in list(tag.find_all(["strong", "b", "em", "i", "span"])):
        if not plain(child) and not child.find(["img", "br"]):
            child.decompose()
    return True


def bullet_info(text: str) -> tuple[str, str] | None:
    match = NUM_BULLET_RE.match(text)
    if match:
        body = text[match.end():].strip()
        if len(body) >= 2:
            return "ol", body
    match = BUL_RE.match(text)
    if match:
        body = text[match.end():].strip()
        if len(body) >= 2:
            return "ul", body
    return None


def choose_callout_class(label: str) -> str:
    label = label.upper()
    return {
        "NOTE": "note",
        "NOTICE": "notice",
        "WARNING": "warning",
        "CAUTION": "caution",
        "DANGER": "danger",
    }.get(label, "note")


@lru_cache(maxsize=65536)
def label_from_text(text: str) -> str | None:
    match = LABEL_ONLY_RE.match(text) or LABEL_BODY_RE.match(text)
    if not match:
        return None
    return match.group(1).upper()


def strip_label_prefix(tag: Tag, label: str, has_colon: bool) -> None:
    """Remove leading label text (and optional decoration/colon) from a tag."""
    text = plain(tag)
    match = re.match(
        r"^\s*[^A-Za-z0-9]{0,4}(?:[aA]\s+)?(" + label + r")\s*:?\s*",
        text,
        re.I,
    )
    if not match:
        return
    # remove characters from the first meaningful text node(s)
    remove = match.end()
    removed = 0
    for node in list(text_nodes(tag)):
        value = str(node)
        if not value.strip() and removed == 0:
            continue
        if removed >= remove:
            break
        take = min(len(value), remove - removed)
        node.replace_with(value[take:])
        removed += take
    strip_edges(tag, left=True)


def make_callout(soup: BeautifulSoup, label: str, body: Tag | None) -> Tag:
    div = soup.new_tag("div")
    div["class"] = ["callout", choose_callout_class(label)]
    span = soup.new_tag("span")
    span["class"] = ["callout-label"]
    span.string = label
    div.append(span)
    if body is not None:
        div.append(NavigableString(" "))
        body_span = soup.new_tag("span")
        body_span["class"] = ["callout-body"]
        for child in list(body.contents):
            body_span.append(child.extract())
        div.append(body_span)
    return div


# ---------------------------------------------------------------------------
# Fragment continuation scoring
# ---------------------------------------------------------------------------

def target_is_closed(text: str) -> bool:
    return bool(re.search(r"[.!?:;][\"'”’)\]]*\s*$", text))


def line_is_tableish(text: str) -> bool:
    if not text:
        return True
    return "|" in text or "\t" in text


def score_continuation(target_text: str, next_text: str, target_node: Tag, next_node: Tag, immediate: bool) -> int:
    return score_continuation_text(target_text, next_text, immediate)


@lru_cache(maxsize=262144)
def score_continuation_text(target_text: str, next_text: str, immediate: bool) -> int:
    a = target_text.strip()
    b = next_text.strip()
    if not a or not b:
        return 0
    if line_is_tableish(a) or line_is_tableish(b):
        return 0
    if label_from_text(a) or label_from_text(b):
        return 0
    if looks_like_heading_text(a) or looks_like_heading_text(b):
        return 0
    if SEPARATOR_RE.fullmatch(a) or SEPARATOR_RE.fullmatch(b):
        return 0
    if re.search(r"\b(?:FIG|FIGURES?|PAGE|P\.)\b\.?\s*\d", a + " " + b, re.I):
        return 0
    # both very short uppercase / diagram-label-like blocks
    if (
        len(a) <= 35
        and len(b) <= 35
        and len(a.split()) <= 5
        and len(b.split()) <= 5
        and a[:1].isupper()
        and b[:1].isupper()
        and not a.endswith((",", "–", "—", "/", "&"))
    ):
        return 0
    # avoid gluing table/spec rows
    if DATA_RE.search(a) and DATA_RE.search(b):
        return 0

    if a.endswith("-") and not a[:-1].endswith((" ", "\t")):
        # A line-break hyphen normally continues a lowercase word, never a
        # two-digit list number or an uppercase code prefix such as "B-".
        # Multi-digit part-number continuations (e.g. "HD-" + "44608") are
        # allowed when the prefix is uppercase.
        if not b[:1].islower():
            return 0
        stem_match = re.search(r"([A-Za-z]+)-$", a)
        if not stem_match:
            return 0
        stem = stem_match.group(1)
        if len(stem) < 2 or not any(ch.islower() for ch in stem):
            return 0
        next_match = re.match(r"([A-Za-z]+)", b)
        if next_match:
            joined = (stem + next_match.group(1)).lower()
            if joined in WORD_DICT:
                return 130
        big = bigram_score(a, b)
        return 65 + min(big, 30)

    if a.endswith("(") or a.endswith("/") or a.endswith("–") or a.endswith("—"):
        return 45 + min(bigram_score(a, b), 25)
    if a.endswith(","):
        if b[:1].isupper() and bigram_score(a, b) <= 0:
            return 0
        return 38 + min(bigram_score(a, b), 25)

    if target_is_closed(a):
        if re.search(r"\b(?:No|Fig|Figs|p|pp|approx|St|Mt|Dr|Mr|Mrs|Ms|vs|etc|Inc|Ltd|Co|Corp)\.$", a, re.I):
            if b[:1].isalpha():
                return 22 + min(bigram_score(a, b), 10)
        return 0

    if b[:1] == "." and len(b) > 1 and b[1].isdigit():
        # A leading decimal point begins a numeric value, not a sentence
        # continuation of the previous line.
        return 0
    if b[:1] == "," and a[-1:].isdigit() and len(b) > 1 and b[1].isdigit():
        return 0
    if b[:1] == "," or b[:1] in ".;:)]":
        return 40

    if a.rstrip().endswith("&"):
        return 45 + min(bigram_score(a, b), 25)

    last_words = re.findall(r"[A-Za-z]+", a)
    connector_end = bool(last_words and last_words[-1].upper() in CONNECTOR_END_WORDS)

    if b[:1].islower():
        if (
            len(a) <= 35
            and len(b) <= 35
            and len(a.split()) <= 5
            and len(b.split()) <= 5
            and not connector_end
            and not a.endswith(",")
            and bigram_score(a, b) <= 0
        ):
            return 0
        score = 25
        if connector_end:
            score += 25
        big = bigram_score(a, b)
        if big > 0:
            score += min(big, 50)
        if not immediate:
            # a non-adjacent join needs some positive evidence
            if big <= 0 and not connector_end:
                score -= 15
        return score

    if b[:1] in "([\"'“":
        return 20 + min(bigram_score(a, b), 20)

    if b[:1].isupper() or b[:1].isdigit():
        if last_words and last_words[-1].upper() in UPPER_CONNECTOR_END_WORDS:
            return 30 + min(bigram_score(a, b), 30)
        return 0

    return 0


def open_target_text(element: Tag) -> tuple[Tag | None, str]:
    if element.name == "p":
        return element, plain(element)
    if element.name in ("ul", "ol"):
        items = element.find_all("li", recursive=False)
        if items:
            return items[-1], plain(items[-1])
    return None, ""


def clean_leading_bullet_text(tag: Tag) -> None:
    for node in list(text_nodes(tag)):
        value = str(node)
        if not value.strip():
            continue
        cleaned = re.sub(r"^[\u0000-\u001f\u200b\ufeff]+", "", value)
        cleaned = re.sub(r"^(?:[•·●○◦▪▫■□►▶▸‣⁃∙]+\s*)+", "", cleaned)
        if cleaned != value:
            node.replace_with(cleaned)
        break


def clean_leading_ocr_pipes(tag: Tag) -> None:
    """Remove OCR gutter artefacts such as "| " or "|_ " at block start."""
    for node in list(text_nodes(tag)):
        value = str(node)
        if not value:
            continue
        if not value.strip():
            continue
        cleaned = re.sub(r"^\s*[|_.]+\s*(?=[A-Za-z0-9(\[\"'“‘])", "", value)
        cleaned = re.sub(r"^\\[()]+\s*", "", cleaned)
        cleaned = re.sub(r"^[“‘]+(?=[A-Za-z0-9])", "", cleaned)
        cleaned = re.sub(r"^t(?=[A-Z][a-z])", "", cleaned)
        cleaned = re.sub(r"^(?:[e¢©®°@+]\s*)+(?=[A-Z0-9])", "", cleaned)
        if cleaned != value:
            node.replace_with(cleaned)
        break


def sanitize_separator(text: str) -> bool:
    return bool(SEPARATOR_RE.fullmatch(text.strip()))


def heading_candidate_tag(tag: Tag) -> bool:
    if tag.name != "p":
        return False
    if tag.find(["img", "a", "em", "i", "br", "sup", "sub"]):
        return False
    strongs = tag.find_all(["strong", "b"])
    if strongs:
        full_text = plain(tag)
        wrapped = norm_space(" ".join(item.get_text(" ", strip=True) for item in strongs))
        if wrapped != full_text:
            return False
    return True


def heading_prepass(children: list[Tag]) -> dict[int, list[Tag]]:
    approved: dict[int, list[Tag]] = {}
    approved_tags: set[int] = set()
    i = 0
    total = len(children)
    while i < total:
        child = children[i]
        if not heading_candidate_tag(child):
            i += 1
            continue
        text = plain(child)
        if not looks_like_heading_text(text):
            i += 1
            continue
        group = [child]
        j = i + 1
        while j < total and len(group) < 3:
            nxt = children[j]
            if not heading_candidate_tag(nxt):
                break
            nxt_text = plain(nxt)
            prev_heading_text = plain(group[-1])
            continuation_ok = False
            if looks_like_heading_text(nxt_text):
                continuation_ok = heading_continuation(prev_heading_text, nxt_text)
            elif prev_heading_text.endswith("-") and re.fullmatch(r"[A-Za-z]{1,8}", nxt_text):
                stem_match = re.search(r"([A-Za-z]+)-$", prev_heading_text)
                if stem_match and (stem_match.group(1) + nxt_text).lower() in WORD_DICT:
                    continuation_ok = True
            if not continuation_ok:
                break
            group.append(nxt)
            j += 1
        # next meaningful element
        k = j
        while k < total and children[k].name == "span" and "source-page" in (children[k].get("class") or []):
            k += 1
        next_el = children[k] if k < total else None
        p = i - 1
        while p >= 0 and children[p].name == "span" and "source-page" in (children[p].get("class") or []):
            p -= 1
        prev_el = children[p] if p >= 0 else None

        next_txt = plain(next_el) if next_el is not None and next_el.name != "figure" else ""
        next_is_headinglike = bool(
            next_el is not None
            and next_el.name == "p"
            and looks_like_heading_text(next_txt)
        )
        next_is_body = False
        if next_el is not None:
            if next_el.name in ("ul", "ol", "table"):
                next_is_body = True
            elif next_el.name == "figure":
                next_is_body = True
            elif next_el.name == "p":
                next_is_body = is_sentence_like(next_txt) and not next_is_headinglike
            elif next_el.name == "div" and "callout" in (next_el.get("class") or []):
                next_is_body = True
        prev_txt = plain(prev_el) if prev_el is not None else ""
        prev_is_headinglike = bool(
            prev_el is not None
            and prev_el.name == "p"
            and looks_like_heading_text(prev_txt)
            and id(prev_el) not in approved_tags
        )
        prev_is_body = bool(
            prev_el is not None
            and (
                prev_el.name in ("ul", "ol", "figure", "table")
                or (
                    prev_el.name == "p"
                    and not prev_is_headinglike
                    and (PUNCT_END_RE.search(prev_txt) or is_sentence_like(prev_txt))
                )
                or (prev_el.name == "div" and "callout" in (prev_el.get("class") or []))
            )
        )
        strength = max(heading_strength(plain(item)) for item in group)
        words = WORD_TOKEN_RE.findall(" ".join(plain(item) for item in group))
        approve = False
        first_word = words[0].upper() if words else ""
        if strength >= 3:
            approve = True
        elif first_word in IMPERATIVE_HEADING_STARTS:
            approve = False
        elif next_txt.startswith("("):
            approve = False
        elif strength == 2:
            approve = next_is_body and not next_is_headinglike and len(words) >= 1 and not prev_is_headinglike
        else:
            approve = (
                len(group) >= 2
                or len(words) >= 2
            ) and next_is_body and not next_is_headinglike and not prev_is_headinglike and (
                prev_is_body or prev_el is None or (prev_el is not None and prev_el.name == "h2")
            )
            if len(words) < 2:
                approve = False
        if approve:
            approved[id(child)] = group
            for item in group:
                approved_tags.add(id(item))
            i = j
        else:
            i += 1
    return approved


def clean_existing_callout_label(callout: Tag, report: dict[str, int]) -> None:
    span = callout.find("span", class_="callout-label")
    if span is None:
        return
    text = plain(span)
    match = re.match(r"^\s*[^A-Za-z0-9]{0,4}\s*(?:[aA]\s+)?(NOTE|NOTICE|WARNING|CAUTION|DANGER)\b[\s:;|.\-—]*$", text, re.I)
    if match:
        canonical = match.group(1).upper()
        if plain(span) != canonical:
            span.clear()
            span.append(canonical)
            report["callout_labels_normalized"] += 1


def callout_body_text(callout: Tag) -> str:
    clone = BeautifulSoup(str(callout), "html.parser")
    for span in clone.find_all("span", class_="callout-label"):
        span.decompose()
    return norm_space(clone.get_text(" ", strip=True))


def merge_callout_continuations(elements: list[Tag], report: dict[str, int]) -> list[Tag]:
    """Attach a following continuation paragraph to an open callout body."""
    out: list[Tag] = []
    i = 0
    while i < len(elements):
        el = elements[i]
        out.append(el)
        if el.name == "div" and "callout" in (el.get("class") or []):
            j = i + 1
            skipped: list[Tag] = []
            while j < len(elements) and elements[j].name == "span" and "source-page" in (elements[j].get("class") or []):
                skipped.append(elements[j])
                j += 1
            while j < len(elements) and elements[j].name == "p":
                body = callout_body_text(el)
                nxt_text = plain(elements[j])
                if not body or not nxt_text or PUNCT_END_RE.search(body):
                    break
                if not (nxt_text[:1].islower() or body.rstrip().endswith((",", "-", "—", "/", "&"))):
                    break
                target_span = el.find("span", class_="callout-body")
                if target_span is not None:
                    merge_tag(target_span, elements[j])
                else:
                    el.append(NavigableString(" "))
                    for c in list(elements[j].contents):
                        el.append(c.extract())
                report["callout_bodies_attached"] += 1
                j += 1
            out.extend(skipped)
            i = j
            continue
        i += 1
    return out


def merge_callout_continuations_placeholder() -> None:
    pass


def parse_label_text(text: str) -> tuple[str, str] | None:
    match = re.match(
        r"^\s*[^A-Za-z0-9]{0,4}\s*(?:[aA]\s+)?(NOTE|NOTICE|WARNING|CAUTION|DANGER)\b"
        r"([ \t]*(?:[:;|.\-—]+)[ \t]*|[ \t]+)?(.*)$",
        text,
        re.I | re.S,
    )
    if not match:
        return None
    raw_label = match.group(1)
    sep = match.group(2) or ""
    rest = match.group(3).strip()
    # Avoid mistaking ordinary prose such as "Warning lights ..." or
    # "NOTE that ..." for a callout label.
    if rest and ":" not in sep:
        if not (raw_label.isupper() and rest[:1].isupper()):
            return None
    if not raw_label.isupper() and not sep.strip():
        return None
    return raw_label.upper(), rest


def strip_prefix_chars(tag: Tag, count: int) -> None:
    removed = 0
    for node in list(text_nodes(tag)):
        value = str(node)
        if removed >= count:
            break
        if not value and removed == 0:
            continue
        take = min(len(value), count - removed)
        node.replace_with(value[take:])
        removed += take
    # remove now-empty inline wrappers
    for child in list(tag.find_all(["strong", "b", "em", "i", "span"])):
        if not plain(child) and not child.find(["img", "br"]):
            child.decompose()
    strip_edges(tag, left=True)


def body_element_ok_for_note(element: Tag) -> bool:
    if element.name == "p":
        text = plain(element)
        if not text or label_from_text(text):
            return False
        if looks_like_heading_text(text):
            return False
        return is_sentence_like(text) or len(text.split()) >= 4
    return element.name in ("ul", "ol")


def convert_notes_and_callouts(elements: list[Tag], soup: BeautifulSoup, report: dict[str, int]) -> list[Tag]:
    out: list[Tag] = []
    i = 0
    while i < len(elements):
        el = elements[i]
        if el.name == "div" and "callout" in (el.get("class") or []):
            clean_existing_callout_label(el, report)
            classes = el.get("class") or []
            standard = any(c in ("note", "notice", "warning", "caution", "danger") for c in classes)
            if standard and not callout_body_text(el):
                # look through immediately following source-page markers
                j = i + 1
                skipped: list[Tag] = []
                while j < len(elements) and elements[j].name == "span" and "source-page" in (elements[j].get("class") or []):
                    skipped.append(elements[j])
                    j += 1
                if j < len(elements) and body_element_ok_for_note(elements[j]):
                    body = elements[j]
                    label_span = el.find("span", class_="callout-label")
                    label = plain(label_span).upper() if label_span is not None else ""
                    if body.name == "p":
                        body_span = soup.new_tag("span")
                        body_span["class"] = ["callout-body"]
                        for child in list(body.contents):
                            body_span.append(child.extract())
                        el.append(NavigableString(" "))
                        el.append(body_span)
                        report["callout_bodies_attached"] += 1
                        out.append(el)
                        out.extend(skipped)
                        i = j + 1
                        continue
                    if body.name in ("ul", "ol"):
                        el.append(body)
                        report["callout_bodies_attached"] += 1
                        out.append(el)
                        out.extend(skipped)
                        i = j + 1
                        continue
                report["label_only_callouts_kept"] += 1
            out.append(el)
            i += 1
            continue

        if el.name == "p":
            text = plain(el)
            parsed = parse_label_text(text)
            if parsed:
                label, rest = parsed
                # Ensure label is at start and not a word like "notebook"
                m = re.match(
                    r"^\s*[^A-Za-z0-9]{0,4}\s*(?:[aA]\s+)?(" + label + r")\b\s*(?:[:;|.\-—]+\s*)?",
                    text,
                    re.I,
                )
                if m:
                    prefix_len = m.end()
                    rest_from_text = text[prefix_len:].strip()
                    if not rest_from_text:
                        # label-only line: prefer following body p / list
                        j = i + 1
                        skipped: list[Tag] = []
                        while j < len(elements) and elements[j].name == "span" and "source-page" in (elements[j].get("class") or []):
                            skipped.append(elements[j])
                            j += 1
                        if j < len(elements) and body_element_ok_for_note(elements[j]):
                            body = elements[j]
                            callout = make_callout(soup, label, body if body.name == "p" else None)
                            if body.name in ("ul", "ol"):
                                callout.append(body)
                            out.append(callout)
                            out.extend(skipped)
                            report["callouts_converted"] += 1
                            i = j + 1
                            continue
                        callout = make_callout(soup, label, None)
                        out.append(callout)
                        report["callouts_converted"] += 1
                        report["label_only_callouts_kept"] += 1
                        i += 1
                        continue
                    # label + body in the same paragraph
                    strip_prefix_chars(el, prefix_len)
                    callout = make_callout(soup, label, el)
                    out.append(callout)
                    report["callouts_converted"] += 1
                    i += 1
                    continue
        out.append(el)
        i += 1
    return out


# ---------------------------------------------------------------------------
# OCR spelling / unit corrections (conservative, prose-only)
# ---------------------------------------------------------------------------

ENGLISH_HINT_WORDS = {
    "the", "and", "of", "to", "in", "is", "for", "with", "on", "that", "this",
    "be", "are", "as", "by", "or", "from", "at", "an", "it", "not", "if",
    "you", "can", "will", "has", "have", "was", "were", "which", "when",
    "remove", "install", "check", "tighten", "loosen", "engine", "bolt",
    "screw", "valve", "oil", "must", "should", "may", "use", "using", "used",
    "into", "then", "than", "there", "their", "these", "those", "also",
    "only", "all", "any", "each", "other", "more", "most", "some", "such",
    "but", "so", "no", "before", "after", "during", "while", "where", "how",
    "what", "who", "its", "his", "her", "our", "your", "them", "they",
    "replace", "adjust", "inspect", "measure", "clean", "apply", "make",
    "sure", "ensure", "when", "disconnect", "connect", "mount", "tightened",
}


ITALIAN_HINTS = {
    "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "di", "del", "dello",
    "della", "dei", "degli", "delle", "che", "non", "per", "con", "sono", "essere",
    "questo", "questa", "questi", "queste", "come", "alla", "alle", "nel", "nella",
    "sul", "sulla", "tra", "fra", "quando", "deve", "devono", "verificare",
    "controllare", "rimuovere", "installare", "serrare", "olio", "motore", "vite",
    "dado", "guarnizione", "della", "dell", "l'", "un'", "più", "può", "già",
    "senza", "dopo", "prima", "durante", "tutta", "tutto", "sempre", "circa",
    "valvola", "frizione", "impianto", "livello", "liquido", "spurgo", "serbatoio",
}
ENGLISH_LANGUAGE_HINTS = {
    "the", "and", "of", "to", "in", "is", "for", "with", "on", "that", "this",
    "be", "are", "as", "by", "or", "from", "at", "an", "it", "not", "if", "you",
    "can", "will", "has", "have", "was", "were", "which", "when", "remove",
    "install", "check", "tighten", "loosen", "engine", "bolt", "screw", "valve",
    "oil", "must", "should", "may", "use", "using", "used", "into", "then", "than",
    "there", "their", "these", "those", "also", "only", "all", "any", "each",
    "other", "more", "most", "some", "such", "but", "so", "no", "before", "after",
    "during", "while", "where", "how", "what", "who", "its", "this", "they",
}


def language_hint(text: str) -> str:
    words = re.findall(r"[a-zàèéìòù']+", text.lower())
    if len(words) < 4:
        return ""
    it = sum(1 for word in words if word in ITALIAN_HINTS)
    en = sum(1 for word in words if word in ENGLISH_LANGUAGE_HINTS)
    if it >= 2 and it > en + 1:
        return "it"
    if en >= 2 and en > it + 1:
        return "en"
    return ""


def looks_english_block(text: str) -> bool:
    words = re.findall(r"[A-Za-z']+", text.lower())
    if len(words) < 3:
        return False
    hints = sum(1 for word in words if word in ENGLISH_HINT_WORDS)
    if hints >= 2 and hints / len(words) >= 0.12:
        return True
    return len(words) <= 8 and hints >= 1 and hints / len(words) >= 0.20


def is_protected_node(node: NavigableString, soup: BeautifulSoup) -> bool:
    parent = node.parent
    while parent is not None and isinstance(parent, Tag):
        if parent.name in ("figcaption", "script", "style", "code", "pre"):
            return True
        if parent.name == "figure":
            classes = parent.get("class") or []
            if "table-figure" not in classes:
                return True
        classes = parent.get("class") or []
        if "source-page" in classes or "callout-label" in classes:
            return True
        if parent.name == "h1" or parent.name == "h2":
            return True
        parent = parent.parent
    return False


WORD_FIX_RE = re.compile(
    r"(?<![A-Za-z0-9'_’\-])([A-Z]?[a-z][a-z'’\-]*[a-z])(?![A-Za-z0-9'_’\-])"
)


def apply_word_fixes(text: str, report: dict[str, int]) -> str:
    if not looks_english_block(text):
        tokens = re.findall(r"[A-Za-z]+", text)
        if len(tokens) > 8 or not any(tok.lower() in WORD_FIXES for tok in tokens):
            return text

    def repl(match: re.Match[str]) -> str:
        word = match.group(1)
        replacement = WORD_FIXES.get(word.lower())
        if replacement is None or replacement == word:
            return word
        # Preserve sentence-initial capitalization, but leave ALL-CAPS
        # acronyms/codes alone (the regex only matches mixed/lowercase words).
        if word[:1].isupper() and replacement[:1].islower():
            replacement = replacement[:1].upper() + replacement[1:]
        report["spelling_fixes"] += 1
        return replacement

    return WORD_FIX_RE.sub(repl, text)


DEHYPHEN_RE = re.compile(r"\b([A-Za-z]{2,})-[ \t]+([a-z]{2,})\b")


def dehyphenate_text(value: str, report: dict[str, int]) -> str:
    def repl(match: re.Match[str]) -> str:
        joined = (match.group(1) + match.group(2)).lower()
        if joined in WORD_DICT:
            report["hyphen_joins"] += 1
            return match.group(1) + match.group(2)
        return match.group(0)

    return DEHYPHEN_RE.sub(repl, value)


BILINGUAL_FIX_RE = re.compile(
    r"(?<![A-Za-z0-9À-ÿ])([A-Za-zÀ-ÿ]+)(?![A-Za-z0-9À-ÿ])"
)


def apply_bilingual_word_fixes(text: str, report: dict[str, int]) -> str:
    def repl(match: re.Match[str]) -> str:
        word = match.group(1)
        word_lower = word.lower()
        if word_lower == "folie" and not looks_italian_block(text):
            return word
        replacement = BILINGUAL_WORD_FIXES.get(word_lower)
        if not replacement or replacement == word_lower:
            return word
        if word[:1].isupper():
            replacement = replacement[:1].upper() + replacement[1:]
        report["spelling_fixes"] += 1
        return replacement

    return BILINGUAL_FIX_RE.sub(repl, text)


def apply_text_cleanups(root: Tag, soup: BeautifulSoup, report: dict[str, int]) -> None:
    # Unit confusions are safe across prose, but leave tables/figures untouched.
    for node in list(root.find_all(string=True)):
        if isinstance(node, Comment):
            continue
        if is_protected_node(node, soup):
            continue
        original = str(node)
        if not original:
            continue
        value = apply_bilingual_word_fixes(original, report)
        value = apply_word_fixes(value, report)
        value = dehyphenate_text(value, report)
        for pattern, replacement in PROSE_FIX_PATTERNS:
            new_value = pattern.sub(replacement, value)
            if new_value != value:
                report["spelling_fixes"] += 1
                value = new_value
        for pattern, replacement, _key in UNIT_FIX_PATTERNS:
            new_value = pattern.sub(replacement, value)
            if new_value != value:
                report["unit_fixes"] += 1
                value = new_value
        if value != original:
            node.replace_with(value)


# ---------------------------------------------------------------------------
# Per-manual transformation
# ---------------------------------------------------------------------------

HEADING_COMPLETIONS = {
    "PRECAUTIONS FOR SERVIC-": "PRECAUTIONS FOR SERVICING",
}


def complete_heading(tag: Tag) -> None:
    text = plain(tag)
    replacement = HEADING_COMPLETIONS.get(text.upper())
    if replacement and text.isupper():
        tag.clear()
        tag.append(replacement)


def promote_out_headings(elements: list[Tag], soup: BeautifulSoup, report: dict[str, int]) -> tuple[list[Tag], bool]:
    headings = heading_prepass(elements)
    if not headings:
        return elements, False
    out: list[Tag] = []
    i = 0
    while i < len(elements):
        el = elements[i]
        if id(el) in headings:
            group = headings[id(el)]
            h3 = soup.new_tag("h3")
            for child in list(group[0].contents):
                h3.append(child.extract())
            for extra in group[1:]:
                merge_tag(h3, extra)
                report["heading_lines_merged"] += 1
            for inline in list(h3.find_all(["strong", "b"])):
                inline.unwrap()
            complete_heading(h3)
            strip_edges(h3, left=True, right=True)
            out.append(h3)
            report["headings_promoted"] += 1
            i += len(group)
            continue
        out.append(el)
        i += 1
    return out, True


def try_merge_p_into_out(out: list[Tag], child: Tag, report: dict[str, int], limit: int | None = None) -> bool:
    text = plain(child)
    if not text or parse_label_text(text) or sanitize_separator(text):
        return False
    if limit is None:
        limit = len(out)
    candidates: list[tuple[int, Tag, Tag, str]] = []
    open_found = 0
    scanned = 0
    immediate_el = out[limit - 1] if limit > 0 else None
    for idx in range(limit - 1, -1, -1):
        if scanned >= 8:
            break
        prev = out[idx]
        if prev.name == "span" and "source-page" in (prev.get("class") or []):
            continue
        if prev.name in ("h1", "h2", "h3", "h4", "h5", "h6", "figure", "table", "hr"):
            break
        if prev.name == "div":
            break
        if prev.name == "span":
            continue
        scanned += 1
        target_node, target_text = open_target_text(prev)
        if target_node is None or not target_text:
            continue
        if not target_is_closed(target_text):
            open_found += 1
        if open_found > 3:
            break
        score = score_continuation(target_text, text, target_node, child, immediate=(prev is immediate_el))
        if score > 0:
            candidates.append((score, prev, target_node, target_text))
            if open_found > 3:
                break
    if not candidates:
        return False
    candidates.sort(key=lambda item: item[0], reverse=True)
    best = candidates[0]
    if (
        best[1] is not immediate_el
        and best[0] < 40
        and bigram_score(best[3], text) <= 0
        and not best[3].rstrip().endswith("-")
    ):
        if len(candidates) > 1 or open_found > 1:
            return False
    _score, _container, target_node, _target_text = best
    merge_tag(target_node, child)
    report["paragraphs_merged"] += 1
    return True


def consolidate_out(out: list[Tag], report: dict[str, int], max_rounds: int = 25) -> tuple[list[Tag], bool]:
    changed_any = False
    for _round in range(max_rounds):
        changed = False
        i = 0
        while i < len(out):
            el = out[i]
            if el.name == "p":
                if try_merge_p_into_out(out, el, report, limit=i):
                    out.pop(i)
                    changed = True
                    changed_any = True
                    continue
            i += 1
        if not changed:
            break
    return out, changed_any


def stabilize_section(out: list[Tag], soup: BeautifulSoup, report: dict[str, int]) -> list[Tag]:
    for _round in range(4):
        changed = False
        out, promoted = promote_out_headings(out, soup, report)
        changed = changed or promoted
        out, merged = consolidate_out(out, report, max_rounds=12)
        changed = changed or merged
        if not changed:
            break
    return out


def trim_section_edges(soup: BeautifulSoup) -> None:
    for section in soup.select("section.section"):
        for child in list(section.children):
            if not isinstance(child, Tag):
                continue
            if child.name in ("table", "figure", "h1", "h2"):
                continue
            if child.name in ("p", "li", "h3", "h4", "h5", "h6", "div", "ul", "ol", "blockquote"):
                strip_edges(child, left=True, right=True)
                if child.name in ("ul", "ol", "blockquote"):
                    for item in child.find_all("li", recursive=False):
                        strip_edges(item, left=True, right=True)
        for item in section.find_all("li"):
            strip_edges(item, left=True, right=True)


def merge_split_codes(children: list[Tag]) -> list[Tag]:
    """Rejoin adjacent code fragments split at a line-end hyphen."""
    out: list[Tag] = []
    i = 0
    while i < len(children):
        child = children[i]
        if (
            child.name == "p"
            and i + 1 < len(children)
            and children[i + 1].name == "p"
            and not child.find(["img", "a", "em", "i", "br", "sup", "sub"])
            and not children[i + 1].find(["img", "a", "em", "i", "br", "sup", "sub"])
        ):
            a = plain(child)
            b = plain(children[i + 1])
            if re.search(r"\b[A-Z]{1,5}-$", a) and re.match(r"\d{3,}(?!\d)", b):
                merge_tag(child, children[i + 1])
                children[i + 1].decompose()
                out.append(child)
                i += 2
                continue
        out.append(child)
        i += 1
    return out


JUNK_HEADING_RE = re.compile(
    r"\b\d{1,2}-\d{1,3}\s*$|\.{3,}|[=|©®@]|[“”]|^[^A-Za-z0-9(\"']"
)
SECTION_HEADER_RE = re.compile(r"^(?:sezione\s*/\s*-?\s*section|section\s*/\s*sezione)\b", re.I)


def is_ocr_junk_paragraph(text: str) -> bool:
    text = norm_space(text)
    if not text:
        return True
    if (
        len(text) <= 3
        and text.upper() not in {"NO", "ON", "UP", "OFF", "YES", "ABS", "ECU", "FI", "US", "EU"}
        and re.fullmatch(r"[A-Za-z0-9]{1,3}", text)
        and not text.isdigit()
    ):
        return True
    alpha = sum(1 for ch in text if ch.isalpha())
    if len(text) <= 40 and not any(ch.isdigit() for ch in text) and alpha / max(1, len(text)) < 0.5:
        return True
    if re.search(r"[|\\{}=~^_]", text) and len(text) <= 28 and len(text.split()) <= 4:
        return True
    tokens = re.findall(r"[A-Za-zÀ-ÿ]+", text)
    if (
        len(text) <= 8
        and len(tokens) <= 3
        and any(len(tok) == 1 for tok in tokens)
        and not any(len(tok) >= 4 for tok in tokens)
    ):
        return True
    if (
        text.islower()
        and not any(ch.isdigit() for ch in text)
        and 2 <= len(tokens) <= 5
        and sum(1 for tok in tokens if len(tok) == 1) >= 2
        and max(len(tok) for tok in tokens) <= 4
    ):
        return True
    return False


def demote_junk_headings(soup: BeautifulSoup, report: dict[str, int]) -> None:
    for heading in list(soup.select("section.section h3, section.section h4")):
        text = plain(heading)
        if not text:
            continue
        short_caps_noise = bool(re.fullmatch(r"(?:[A-Z]{1,4}\s+)+[A-Z]{1,4}", text))
        if short_caps_noise and text not in {"CAN BUS"}:
            # OCR debris such as "OD SD" or "A NOAA" at scan edges.
            heading.decompose()
            report["headings_demoted"] += 1
            continue
        if (
            JUNK_HEADING_RE.search(text)
            or len(text) > 120
            or (len(text) <= 2 and re.fullmatch(r"[A-Za-z0-9 &/.-]+", text))
        ):
            cleaned = re.sub(r"^[\s•·●○◦▪▫■□►▶▸‣⁃∙*°\-—–]+", "", text).strip()
            if cleaned and cleaned != text:
                heading.clear()
                heading.append(cleaned)
            heading.name = "p"
            report["headings_demoted"] += 1


def merge_hyphenated_fragments(children: list[Tag], report: dict[str, int]) -> list[Tag]:
    """Join a trailing line-end hyphen with the following lowercase fragment.

    OCR/manual layouts can place an illustration between the two halves of a
    word; keep the figure in place and pull the continuation text back into the
    paragraph before it when the joined word is a known word.
    """
    i = 0
    while i < len(children):
        el = children[i]
        if el.name not in ("p", "li"):
            i += 1
            continue
        text = plain(el)
        if not text.endswith("-") or len(text) < 3:
            i += 1
            continue
        m = re.search(r"([A-Za-z]{2,})-$", text)
        if not m:
            i += 1
            continue
        j = i + 1
        while j < len(children) and children[j].name in ("figure", "span"):
            j += 1
        if j >= len(children):
            i += 1
            continue
        nxt = children[j]
        if nxt.name not in ("p", "li"):
            i += 1
            continue
        nxt_text = plain(nxt)
        m2 = re.match(r"^([a-z]{1,12})(.*)$", nxt_text, re.S)
        if not m2:
            i += 1
            continue
        joined = (m.group(1) + m2.group(1)).lower()
        if joined not in WORD_DICT:
            i += 1
            continue
        last = last_text_node(el)
        first = first_text_node(nxt)
        if last is None or first is None:
            i += 1
            continue
        last_val = re.sub(r"-\s*$", "", str(last))
        first_val = str(first)
        mm = re.match(r"^(\s*)([a-z]{1,12})(.*)$", first_val, re.S)
        if not mm:
            i += 1
            continue
        last.replace_with(last_val + mm.group(2))
        remainder = mm.group(3)
        if remainder:
            first.replace_with(remainder)
        else:
            first.extract()
        # Append any remaining content of nxt to el, preserving inline tags.
        if nxt.contents:
            if last_text_node(el) is not None and not str(last_text_node(el)).endswith((" ", "\n", "\t")):
                # remainder usually starts with a space/punctuation; add one if needed
                if remainder and not remainder[:1].isspace() and remainder[:1] not in ".,;:!?)]}":
                    el.append(NavigableString(" "))
            for child in list(nxt.contents):
                el.append(child.extract())
        nxt.decompose()
        children.pop(j)
        report["hyphen_joins"] += 1
        # leave i on the merged paragraph to allow a second continuation check
    return children


def _transform_once(content: str) -> tuple[str, dict[str, int]]:
    report = {key: 0 for key in REPORT_KEYS}
    soup = BeautifulSoup(content, "html.parser")
    report["strong_runs_merged"] = adjacent_strongs(soup)
    normalize_inline_whitespace(soup)
    for heading in soup.find_all("h3"):
        clean_leading_ocr_pipes(heading)
        complete_heading(heading)

    for section in soup.select("section.section"):
        h2_title = section.find("h2")
        section_title_lower = plain(h2_title).lower() if h2_title is not None else ""
        preserve_toc_lines = any(word in section_title_lower for word in ("content", "contents", "index"))
        chapter_dom = section.find_parent("section", class_="chapter")
        chapter_title = plain(chapter_dom.find("h1")) if chapter_dom is not None and chapter_dom.find("h1") is not None else ""
        children = [child for child in section.children if isinstance(child, Tag)]
        children = merge_split_codes(children)
        children = merge_hyphenated_fragments(children, report)
        headings = heading_prepass(children)
        out: list[Tag] = []
        i = 0
        while i < len(children):
            child = children[i]
            if id(child) in headings:
                group = headings[id(child)]
                h3 = soup.new_tag("h3")
                for c in list(group[0].contents):
                    h3.append(c.extract())
                for extra in group[1:]:
                    merge_tag(h3, extra)
                    report["heading_lines_merged"] += 1
                for inline in list(h3.find_all(["strong", "b"])):
                    inline.unwrap()
                complete_heading(h3)
                strip_edges(h3, left=True, right=True)
                out.append(h3)
                report["headings_promoted"] += 1
                i += 1 + len(group) - 1
                continue

            name = child.name
            classes = child.get("class") or []
            if name == "span" and "source-page" in classes:
                out.append(child)
                i += 1
                continue
            if name in ("h1", "h2", "h3", "h4", "h5", "h6", "figure", "table", "hr"):
                out.append(child)
                i += 1
                continue
            if name == "div":
                out.append(child)
                i += 1
                continue
            if name in ("ul", "ol"):
                for li in list(child.find_all("li", recursive=False)):
                    clean_leading_ocr_pipes(li)
                    clean_leading_bullet_text(li)
                    if not plain(li) and not li.find(["img", "br"]):
                        li.decompose()
                if not child.find_all("li", recursive=False):
                    report["empty_lists_removed"] += 1
                    i += 1
                    continue
                if out and out[-1].name == name and (out[-1].get("class") or []) == classes:
                    previous_list = out[-1]
                    for li in list(child.find_all("li", recursive=False)):
                        previous_list.append(li.extract())
                    child.decompose()
                    report["lists_grouped"] += 1
                else:
                    out.append(child)
                i += 1
                continue
            if name == "p":
                clean_leading_ocr_pipes(child)
                text = plain(child)
                if not text:
                    if child.find(["img", "br"]):
                        out.append(child)
                    i += 1
                    continue
                if is_ocr_junk_paragraph(text):
                    report["separators_removed"] += 1
                    i += 1
                    continue
                if sanitize_separator(text) and len(text) >= 4:
                    hr = soup.new_tag("hr")
                    out.append(hr)
                    report["separators_removed"] += 1
                    i += 1
                    continue
                if SECTION_HEADER_RE.match(text):
                    report["page_furniture_removed"] += 1
                    i += 1
                    continue
                if is_page_furniture_for_chapter(text, chapter_title) and not preserve_toc_lines:
                    if child.find(["img", "br"]):
                        out.append(child)
                    else:
                        report["page_furniture_removed"] += 1
                    i += 1
                    continue
                # standalone label / label+body are converted later
                if parse_label_text(text):
                    out.append(child)
                    i += 1
                    continue
                bullet = bullet_info(text)
                if bullet:
                    kind, _body = bullet
                    strip_bullet_markup(child, kind)
                    clean_leading_bullet_text(child)
                    if not plain(child):
                        i += 1
                        continue
                    report["list_markers_cleaned"] += 1
                    list_tag = "ul" if kind == "ul" else "ol"
                    if out and out[-1].name == list_tag:
                        lst = out[-1]
                    else:
                        lst = soup.new_tag(list_tag)
                        lst["class"] = ["steps"]
                        out.append(lst)
                    li = soup.new_tag("li")
                    for c in list(child.contents):
                        li.append(c.extract())
                    lst.append(li)
                    report["list_items_added"] += 1
                    i += 1
                    continue

                # try to continue an open paragraph/list item (possibly one
                # from the other column on an interleaved OCR page)
                candidates: list[tuple[int, Tag, Tag, str]] = []
                open_found = 0
                scanned = 0
                for prev in reversed(out):
                    if scanned >= 8:
                        break
                    if prev.name == "span" and "source-page" in (prev.get("class") or []):
                        continue
                    if prev.name in ("h1", "h2", "h3", "h4", "h5", "h6", "figure", "table", "hr"):
                        break
                    if prev.name == "div":
                        break
                    if prev.name == "span":
                        continue
                    scanned += 1
                    target_node, target_text = open_target_text(prev)
                    if target_node is None or not target_text:
                        continue
                    if not target_is_closed(target_text):
                        open_found += 1
                    if open_found > 3:
                        break
                    prev_lang = language_hint(target_text)
                    next_lang = language_hint(text)
                    if prev_lang and next_lang and prev_lang != next_lang:
                        continue
                    score = score_continuation(target_text, text, target_node, child, immediate=(len(candidates) == 0 and prev is out[-1]))
                    if score > 0:
                        candidates.append((score, prev, target_node, target_text))
                        if open_found > 3:
                            break
                chosen = None
                if candidates:
                    candidates.sort(key=lambda item: item[0], reverse=True)
                    best = candidates[0]
                    # non-immediate joins with weak evidence are skipped when
                    # several columns are open at once
                    if (
                        best[1] is not out[-1]
                        and best[0] < 40
                        and bigram_score(best[3], text) <= 0
                        and not best[3].rstrip().endswith("-")
                    ):
                        if len(candidates) > 1 or open_found > 1:
                            best = None
                    if best is not None:
                        chosen = best
                if chosen is not None:
                    _score, container, target_node, _target_text = chosen
                    merge_tag(target_node, child)
                    if target_node is not container:
                        pass
                    report["paragraphs_merged"] += 1
                    i += 1
                    continue
                out.append(child)
                i += 1
                continue

            out.append(child)
            i += 1

        out = stabilize_section(out, soup, report)
        out = convert_notes_and_callouts(out, soup, report)
        out = merge_callout_continuations(out, report)
        out, _post_merged = consolidate_out(out, report, max_rounds=6)
        out = stabilize_section(out, soup, report)

        # merge lists that become adjacent after callout/note conversion
        merged: list[Tag] = []
        for el in out:
            if (
                merged
                and el.name in ("ul", "ol")
                and merged[-1].name == el.name
                and (merged[-1].get("class") or []) == (el.get("class") or [])
            ):
                for li in list(el.find_all("li", recursive=False)):
                    merged[-1].append(li.extract())
                report["lists_grouped"] += 1
            else:
                merged.append(el)

        section.clear()
        for el in merged:
            if el.name in ("p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "div"):
                strip_edges(el, left=True, right=True)
            section.append(el)

    adjacent_strongs(soup)
    soup.smooth()
    apply_text_cleanups(soup, soup, report)
    normalize_inline_whitespace(soup)
    trim_section_edges(soup)
    demote_junk_headings(soup, report)
    return str(soup), report


def transform_manual(content: str, max_passes: int = 3) -> tuple[str, dict[str, int]]:
    current = content
    total = {key: 0 for key in REPORT_KEYS}
    last_report: dict[str, int] = {}
    for _pass in range(max_passes):
        transformed, report = _transform_once(current)
        last_report = report
        for key, value in report.items():
            if key == "label_only_callouts_kept":
                continue
            total[key] = total.get(key, 0) + value
        if transformed == current:
            break
        current = transformed
    total["label_only_callouts_kept"] = last_report.get("label_only_callouts_kept", 0)
    return current, total


# ---------------------------------------------------------------------------
# Preservation validation
# ---------------------------------------------------------------------------

NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")
CODE_RE = re.compile(r"\b(?:[A-Z]{1,5}[-]\d+[A-Z0-9-]*|\d+[A-Z]{1,5}\b|[A-Z]{2,}\d+[A-Z0-9-]*)\b")


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _xpath_text(nodes) -> list[str]:
    return [_clean_text(" ".join(node.itertext())) for node in nodes]


def fingerprint(html_text: str) -> dict[str, Any]:
    from lxml import html as LH  # local import keeps bs4-only runs light

    root = LH.fromstring(html_text)
    sections = root.xpath(
        '//section[contains(concat(" ", normalize-space(@class), " "), " section ")]'
    )
    section_ids = [sec.get("id", "") for sec in sections]
    section_titles = [
        _clean_text(" ".join(sec.xpath("./h2[contains(@class,'section-title')][1]//text()")))
        for sec in sections
    ]
    source_pages = [
        span.get("data-source", "")
        for span in root.xpath('//span[contains(@class,"source-page")]')
    ]
    imgs = [img.get("src", "") for img in root.xpath("//img")]
    figure_captions = [
        _clean_text(" ".join(fig.itertext()))
        for fig in root.xpath('//figure[contains(@class,"doc-figure")]')
    ]
    tables = root.xpath("//table")
    table_texts = [_clean_text(" ".join(table.itertext())) for table in tables]
    table_cells = [len(table.xpath(".//th|.//td")) for table in tables]
    all_ids = [el.get("id") for el in root.xpath("//*[@id]")]
    links = [a.get("href", "") for a in root.xpath("//a[@href]")]

    joined_text = " ".join(root.itertext())
    # Treat hyphenated line-broken codes (e.g. "ZX- 10R") as the same code.
    # Do not synthesise a code by joining a trailing hyphen with the number of
    # an ordered-list marker from the next block (e.g. "SUS-" + "1) ...").
    joined_text_for_codes = re.sub(r"-\s+\d{1,2}[.)]\s+", "- ", joined_text)
    joined_text_for_codes = re.sub(r"-\s+", "-", joined_text_for_codes)
    numeric = Counter(NUM_RE.findall(joined_text))
    raw_numbers = Counter(re.findall(r"\d+", joined_text))
    # Ordered-list markers are converted to semantic <ol> numbering; they are
    # not technical values and legitimately disappear from the text payload.
    for node in root.xpath("//section//p | //section//li"):
        if node.xpath("ancestor::table | ancestor::figure"):
            continue
        node_text = _clean_text(" ".join(node.itertext()))
        chapter_nodes = node.xpath('ancestor::section[contains(concat(" ", normalize-space(@class), " "), " chapter ")][1]')
        chapter_title = _clean_text(" ".join(chapter_nodes[0].xpath('.//header//h1//text() | ./h1//text()'))) if chapter_nodes else ""
        if is_page_furniture_for_chapter(node_text, chapter_title):
            for num in NUM_RE.findall(node_text):
                numeric[num] -= 1
                if numeric[num] <= 0:
                    del numeric[num]
            continue
        # Match the whitespace normalisation applied by the transform before
        # checking whether this node starts with an ordered-list marker.
        node_text = re.sub(r"([.!?])(?=[A-Z][a-z])", r"\1 ", node_text)
        node_text = re.sub(r"^(\d{1,2})\s*([.)])\s*", r"\1\2 ", node_text)
        marker = re.match(r"^(\d{1,2})[.)]\s+(?=[A-Za-z(])", node_text)
        if marker:
            key = marker.group(1)
            numeric[key] -= 1
            if numeric[key] <= 0:
                del numeric[key]
    codes = Counter(CODE_RE.findall(joined_text_for_codes))
    return {
        "sections": section_ids,
        "section_titles": section_titles,
        "source_pages": source_pages,
        "imgs": imgs,
        "figure_captions": figure_captions,
        "table_texts": table_texts,
        "table_cells": table_cells,
        "ids": all_ids,
        "links": links,
        "numeric": numeric,
        "raw_numbers": raw_numbers,
        "codes": codes,
    }


APPROVED_TECH_CODE_FIXES = {
    "13758": "1375B",  # Three Bond 1375B sealant OCR misread
}


def validate_preservation(original: str, transformed: str) -> list[str]:
    errors: list[str] = []
    try:
        before = fingerprint(original)
        after = fingerprint(transformed)
    except Exception as exc:
        return [f"fingerprint failed: {exc}"]
    for key in (
        "sections", "section_titles", "source_pages", "imgs",
        "figure_captions", "table_cells", "ids", "links",
    ):
        if before[key] != after[key]:
            errors.append(f"{key} changed")
    if len(before["table_texts"]) != len(after["table_texts"]):
        errors.append("table_texts changed")
    else:
        # Safe spelling/unit corrections inside table cells can alter the text
        # (e.g. Ibf -> lbf, N'm -> N·m) while numeric/code preservation is
        # checked separately.  Guard against accidental cell/table loss by
        # requiring the character volume to stay essentially unchanged.
        for btext, atext in zip(before["table_texts"], after["table_texts"]):
            if btext != atext:
                if not btext and atext:
                    errors.append("table_texts changed")
                    break
                if abs(len(btext) - len(atext)) > max(4, int(len(btext) * 0.06)):
                    errors.append("table_texts changed")
                    break
    if before["numeric"] != after["numeric"]:
        lost = before["numeric"] - after["numeric"]
        added = after["numeric"] - before["numeric"]
        errors.append(f"numeric tokens changed; lost={dict(lost.most_common(5))} added={dict(added.most_common(5))}")
    if before["codes"] != after["codes"]:
        lost = before["codes"] - after["codes"]
        added = after["codes"] - before["codes"]
        # Reflowing interleaved columns can attach a line-end hyphen prefix
        # such as "HD-" to its numeric continuation that was previously a
        # separate block.  That changes code-regex adjacency without losing
        # the actual numerical payload; numeric values are checked above.
        real_lost = {
            code: count
            for code, count in lost.items()
            if not (
                (digits := re.findall(r"\d+", code))
                and all(after["raw_numbers"][d] >= count for d in digits)
            )
            and not (
                code in APPROVED_TECH_CODE_FIXES
                and after["codes"].get(APPROVED_TECH_CODE_FIXES[code], 0) >= count
            )
        }
        real_added = {
            code: count
            for code, count in added.items()
            if not (
                (digits := re.findall(r"\d+", code))
                and all(before["raw_numbers"][d] >= count for d in digits)
            )
            and code not in APPROVED_TECH_CODE_FIXES.values()
        }
        if real_lost or real_added:
            errors.append(
                "technical codes changed; "
                f"lost={dict(list(real_lost.items())[:5])} added={dict(list(real_added.items())[:5])}"
            )
    return errors


# ---------------------------------------------------------------------------
# Atomic writes / CLI
# ---------------------------------------------------------------------------

def atomic_write(path: Path, text: str) -> None:
    mode = stat.S_IMODE(path.stat().st_mode)
    fd, temp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".content.", suffix=".tmp")
    temp_path = Path(temp_name)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
    except BaseException:
        try:
            temp_path.unlink(missing_ok=True)
        except Exception:
            pass
        raise


def detect_language(content: str) -> str:
    sample = content[:60000]
    lower = sample.lower()
    english = sum(lower.count(word) for word in (" the ", " and ", " of ", " to ", " in ", " is ", " for ", " with ", " that ", " on "))
    italian = sum(lower.count(word) for word in (" della ", " della ", " delle ", " degli ", " per ", " con ", " che ", " nel ", " nella ", " della "))
    german = sum(lower.count(word) for word in (" der ", " die ", " das ", " und ", " mit ", " für ", " nicht ", " werden ", " ist "))
    french = sum(lower.count(word) for word in (" des ", " les ", " une ", " avec ", " pour ", " dans ", " est ", " sur ", " qui "))
    spanish = sum(lower.count(word) for word in (" del ", " los ", " las ", " una ", " para ", " con ", " que ", " por ", " como "))
    scores = {"English": english, "Italian": italian, "German": german, "French": french, "Spanish": spanish}
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return "Unknown"
    return best


def discover_manuals(root: Path, manual_ids: list[str] | None = None, glob_pattern: str | None = None) -> list[Path]:
    base = root / "manuals"
    if manual_ids:
        paths = [base / manual_id / "content.html" for manual_id in manual_ids]
        return [path for path in paths if path.is_file()]
    if glob_pattern:
        return sorted(base.glob(glob_pattern))
    return sorted(base.glob("*/content.html"))


def format_counts(report: dict[str, Any]) -> str:
    keys = (
        "paragraphs_merged", "heading_lines_merged", "headings_promoted",
        "list_markers_cleaned", "lists_grouped", "list_items_added",
        "callouts_converted", "callout_bodies_attached", "callouts_deduplicated",
        "callout_labels_normalized", "label_only_callouts_kept",
        "separators_removed", "spelling_fixes", "unit_fixes", "strong_runs_merged",
        "empty_lists_removed", "page_furniture_removed", "hyphen_joins",
    )
    return " ".join(f"{key}={report.get(key, 0)}" for key in keys if report.get(key, 0))


def process_path(path: Path, apply: bool, allow_numeric_diffs: bool = False) -> dict[str, Any]:
    manual_id = path.parent.name
    t0 = time.time()
    try:
        original = path.read_text(encoding="utf-8", errors="replace")
        transformed, report = transform_manual(original)
        errors = validate_preservation(original, transformed)
        warnings: list[str] = []
        if allow_numeric_diffs and errors and all(err.startswith("numeric tokens changed") for err in errors):
            warnings = errors
            errors = []
        changed = transformed != original
        if errors:
            status = "FAIL"
        elif changed:
            status = "CHANGED" if apply else "WOULD-CHANGE"
            if apply:
                atomic_write(path, transformed)
        else:
            status = "OK"
        return {
            "id": manual_id,
            "status": status,
            "changed": changed,
            "applied": bool(apply and changed and not errors),
            "bytes_before": len(original.encode("utf-8")),
            "bytes_after": len(transformed.encode("utf-8")),
            "language_detected": detect_language(original),
            "report": report,
            "errors": errors,
            "warnings": warnings,
            "seconds": round(time.time() - t0, 2),
        }
    except Exception as exc:
        return {
            "id": manual_id,
            "status": "ERROR",
            "changed": False,
            "applied": False,
            "errors": [f"{type(exc).__name__}: {exc}"],
            "seconds": round(time.time() - t0, 2),
        }


def _process_path_task(task: tuple[int, Path, bool, bool]) -> tuple[int, dict[str, Any]]:
    index, path, apply, allow_numeric = task
    return index, process_path(path, apply, allow_numeric)


def format_result_line(prefix: str, result: dict[str, Any]) -> str:
    summary = format_counts(result.get("report", {}))
    error_text = ("; ".join(result.get("errors", [])))[:220]
    return (
        f"{prefix} {result['status']:12s} {result['id']} "
        f"{result.get('bytes_before', 0)}->{result.get('bytes_after', 0)}B "
        f"{summary}" + (f" ERR={error_text}" if error_text else "")
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root (default: %(default)s)")
    parser.add_argument("--manual", action="append", dest="manuals", help="manual id (repeatable)")
    parser.add_argument("--glob", default=None, help="glob under manuals/, e.g. 'suzuki-*/content.html'")
    parser.add_argument("--limit", type=int, default=0, help="process at most N manuals")
    parser.add_argument("--jobs", type=int, default=1, help="worker processes (default: 1; 2-4 for large batches)")
    parser.add_argument("--apply", action="store_true", help="write cleaned content.html files (default: dry run)")
    parser.add_argument("--allow-numeric-diffs", action="store_true", help="allow ordered-marker/page-furniture numeric-count warnings during apply")
    parser.add_argument("--bigrams", type=Path, default=None, help="gzipped corpus bigram JSON")
    parser.add_argument("--report", type=Path, default=None, help="write JSON report to this path")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    default_bigrams = args.root / "scripts" / "data" / "service-manual-bigrams.json.gz"
    bigram_path = args.bigrams if args.bigrams is not None else default_bigrams
    load_bigrams(bigram_path)
    paths = discover_manuals(args.root, args.manuals, args.glob)
    if args.limit > 0:
        paths = paths[: args.limit]
    if not paths:
        print("No manuals matched.", file=sys.stderr)
        return 2

    started = time.time()
    results: list[dict[str, Any]] = []
    failures = 0
    changed_count = 0
    jobs = max(1, args.jobs)
    total = len(paths)

    def record(index: int, result: dict[str, Any]) -> None:
        nonlocal failures, changed_count
        if result["status"] in ("FAIL", "ERROR"):
            failures += 1
        elif result["status"] in ("CHANGED", "WOULD-CHANGE"):
            changed_count += 1
        result["index"] = index
        results.append(result)

    if jobs > 1:
        import multiprocessing

        tasks = [(index, path, args.apply, args.allow_numeric_diffs) for index, path in enumerate(paths, 1)]
        context = multiprocessing.get_context("fork") if "fork" in multiprocessing.get_all_start_methods() else multiprocessing.get_context()
        with context.Pool(processes=jobs, maxtasksperchild=8) as pool:
            completed = 0
            for index, result in pool.imap_unordered(_process_path_task, tasks, chunksize=1):
                completed += 1
                record(index, result)
                print(format_result_line(f"[{completed}/{total}]", result))
                sys.stdout.flush()
    else:
        for index, path in enumerate(paths, 1):
            result = process_path(path, args.apply, args.allow_numeric_diffs)
            record(index, result)
            print(format_result_line(f"[{index}/{total}]", result))
            sys.stdout.flush()
    results.sort(key=lambda item: item.get("index", 0))

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({
            "apply": args.apply,
            "total": len(results),
            "changed": changed_count,
            "failures": failures,
            "seconds": round(time.time() - started, 2),
            "results": results,
        }, indent=2) + "\n", encoding="utf-8")

    print(
        f"Done: {len(results)} manuals, {changed_count} changed, {failures} failed, "
        f"{round(time.time() - started, 1)}s ({'applied' if args.apply else 'dry-run'})"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

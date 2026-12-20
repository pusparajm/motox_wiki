#!/usr/bin/env python3
"""Standardize every published service manual to the MotoX manual template.

The transform is content-preserving: original section body HTML (figures,
tables, procedures, warnings and source-page badges) is kept in source order.
Only the menu structure, chapter wrappers, headings and quick-reference links
are normalized.  The canonical template and editorial rules live in
docs/SERVICE_MANUAL_STANDARD_TEMPLATE.md.
"""
from __future__ import annotations

import argparse
import copy
import difflib
import html
import json
import re
import sys
import unicodedata
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_VERSION = "1.0"

# Canonical chapter order.  A manual only includes chapters that have topics.
CHAPTERS = [
    ("front-matter", "Front Matter", "Reference"),
    ("general-information", "General Information", "Reference"),
    ("specifications", "Specifications & Torque Data", "Reference"),
    ("special-tools", "Special Tools & Consumables", "Reference"),
    ("maintenance", "Maintenance & Periodic Checks", "Service"),
    ("engine-mechanical", "Engine Mechanical", "Powertrain"),
    ("engine-lubrication", "Engine Lubrication", "Powertrain"),
    ("cooling-system", "Cooling System", "Powertrain"),
    ("fuel-air-exhaust", "Fuel, Air & Exhaust", "Powertrain"),
    ("transmission-final-drive", "Transmission, Clutch & Final Drive", "Powertrain"),
    ("frame-bodywork", "Frame & Bodywork", "Chassis"),
    ("suspension", "Suspension", "Chassis"),
    ("steering-controls", "Steering & Controls", "Chassis"),
    ("wheels-tyres", "Wheels & Tyres", "Chassis"),
    ("brakes", "Brakes", "Chassis"),
    ("electrical-system", "Electrical System", "Electrical"),
    ("diagnostics", "Diagnostics & Fault Codes", "Electrical"),
    ("wiring-diagrams", "Wiring Diagrams", "Reference"),
    ("electric-powertrain", "Electric Powertrain", "Electric"),
    ("troubleshooting", "Troubleshooting", "Reference"),
    ("appendix-index", "Appendix & Index", "Reference"),
]
CHAPTER_TITLE = {slug: title for slug, title, _ in CHAPTERS}
CHAPTER_KICKER = {slug: kicker for slug, _, kicker in CHAPTERS}
CHAPTER_ORDER = {slug: index for index, (slug, _, _) in enumerate(CHAPTERS)}

# Keyword taxonomy used to place old chapters/topics into the canonical chapters.
# Longer matches win; keep multi-word phrases specific.
KEYWORDS: dict[str, list[str]] = {
    "front-matter": [
        "front matter", "foreword", "preface", "introduction", "important manual information",
        "how to use this manual", "symbols", "abbreviations", "table of contents", "contents",
        "emission control information", "tampering with noise", "noise control", "area codes",
        "model identification", "serial number location", "information labels", "vehicle identification",
        "vin", "safety notice", "important safety", "service manual", "sym forward", "warranty",
        "cover", "title page", "pre-delivery", "pre delivery", "delivery check", "crated motorcycle",
        "shipping crate", "packing materials", "unpacking", "handing over", "hazardous products",
        "protection and safety", "safety devices", "important information", "manual information",
        "reference", "how to use this section", "preface", "forward", "welcome",
    ],
    "general-information": [
        "general information", "general info", "gen info", "service information", "before servicing",
        "service rules", "service precautions", "precautions", "general safety", "basic operation",
        "operating instructions", "features", "technical features", "component parts", "work to be done",
        "component location", "vehicle views", "technical description", "general description",
        "system description", "theory of operation", "identification", "service procedures",
        "system components", "system location", "general view", "final cleaning", "storage", "layout",
        "general overview", "overview", "information général", "informazioni generali",
        "información general", "allgemeine information", "model idemtificat10m", "service manual intro",
    ],
    "specifications": [
        "specifications", "specification", "technical data", "technica data", "general specifications",
        "engine specifications", "chassis specifications", "electrical specifications", "dimensions",
        "dry mass", "weight", "capacities", "capacity table", "tightening torque", "tightening torques",
        "torque values", "torque table", "torque & tightening", "fastener torque", "conversion table",
        "conversion chart", "metric conversions", "technical specification", "tightening torque specification",
        "torque settings", "operating fluids", "operating materials", "fluid conversions", "torque conversions",
        "critical fasteners", "nuts, bolts, fasteners", "fuel and oil", "fluid capacities", "service data",
        "technical data sheet", "service data sheet", "datos técnicos", "technische daten", "dati tecnici",
        "caractéristiques techniques", "specifications & torque data", "torque & tightening",
    ],
    "special-tools": [
        "special tool", "special tools", "tooling", "service tools", "special service tools", "tool list",
        "tool usage", "tool safety", "tools", "cap:tooling", "workshop tools", "special tools usage",
        "tool compatability chart", "outillage", "spezialwerkzeug", "strumenti speciali", "herramientas especiales",
    ],
    "maintenance": [
        "maintenance", "periodic maintenance", "periodical maintenance", "periodic checks",
        "periodic checks and adjustments", "scheduled maintenance", "maintenance schedule", "maintenance chart",
        "service schedule", "lubrication points", "lubrication chart", "tune-up", "daily checks", "pre-ride",
        "pre ride", "checks and adjustments", "inspection and adjustment", "routine checks", "final inspection",
        "functional check", "service intervals", "maintenance procedures", "maintenance information",
        "periodical checks", "maintenance and tune-up", "regular inspection", "running gear", "tuning",
        "adjustments", "settings & adjustments", "settings and adjustments", "checking", "inspection",
        "preliminary checks", "engine warmup", "starting - engine warmup", "pre-delivery inspection", "pdi",
        "stripping motorcycle", "repair and replacement", "service procedures", "wartung", "entretien",
        "manutenzione", "mantenimiento", "regelmässige wartung", "regelmäßige wartung", "messa a punto",
        "maintenance & periodic checks", "pre-delivery check", "pre delivery check", "storage procedures",
        "maintenance information", "periodic maintenance procedures", "daily check", "routine maintenance",
    ],
    "engine-mechanical": [
        "engine mechanical", "engine top end", "engine bottom end", "top end", "bottom end", "cylinder head",
        "cylinder head cover", "cylinder", "piston", "piston ring", "crankshaft", "crankcase", "connecting rod",
        "conrod", "camshaft", "cam chain", "timing chain", "timing belt", "valve", "valves", "valve spring",
        "engine removal", "engine installation", "engine removal/installation", "engine dismantling",
        "dismantling engine", "assembling engine", "engine disassembly", "engine reassembly", "engine overhaul",
        "engine components", "engine bottom side", "engine top side", "balancer", "engine assembly",
        "engine disassembly/assembly", "engine removal and installation", "engine servicing", "engine repair",
        "crankshaft / transmission", "engine internals", "cylinder / piston", "head / valves", "engine",
        "removing engine", "installing engine", "disassembling engine", "overhauling the engine",
        "cutaway drawing of engine", "sectioned drawing of engine", "engine installation", "cylinder head/valve",
        "crankcase / crankshaft / transmission / balancer", "engine dismantling from frame", "engine separation",
        "engine assembly to frame", "engine on cradle", "engine, on main frame", "engine, separation from main frame",
        "motor", "engine mechanical", "engine block", "engine removal & installation", "engine removal / installation",
        "engine disassembly & assembly", "crankshaft / transmission", "crankcase / crankshaft", "decompressor",
        "ypvs", "power valve", "reed valve", "engine cases", "engine case", "cylinder head / valves",
        "cylinder / piston", "crankcase / crankshaft / transmission", "engine top end", "engine bottom end",
        "engine overhaul", "engine rebuild", "engine teardown", "engine reassembly", "engine assembly",
        "rocker arm", "rocker shaft", "cam follower", "valve guide", "valve seat",
        "rocker arm", "rocker shaft", "cam follower", "valve guide", "valve seat",
    ],
    "engine-lubrication": [
        "lubrication system", "engine lubrication", "lubrication", "oil system", "engine oil", "oil filter",
        "oil pump", "oil pan", "oil level", "oil change", "oil circuit", "oil flow", "oil cooler",
        "engine oil and oil filter", "oil pressure", "lubrication circuit", "oiling system",
        "changing engine oil", "change engine oil", "oil in gearbox", "oil in transmission",
        "oil in rear wheel drive", "lubricating oil", "oil hose", "oil line", "oil reservoir", "oil strainer",
        "oil screen", "oil temperature", "lubrication points", "schmierung", "lubrification", "lubrificazione",
        "lubricación", "engine lubrication system", "oil pump and filter", "oil filter and pump",
    ],
    "cooling-system": [
        "cooling system", "cooling", "coolant", "radiator", "water pump", "thermostat", "cooling fan",
        "coolant flow", "radiator hose", "cooling circuit", "coolant temperature", "temperature control",
        "radiator and hoses", "fan", "kühlsystem", "kühlung", "raffreddamento", "refrigeración",
        "refroidissement", "engine cooling", "coolant hoses", "cooling system bleeding", "bleeding cooling system",
    ],
    "fuel-air-exhaust": [
        "electronic fuel injection-ignition system", "electronic fuel injection", "fuel system", "fuel supply",
        "fuel injection", "fuel injection system", "efi", "dfi", "mpi", "carburetor", "carburettor",
        "carburetors", "carburettors", "carburetion", "carb", "fuel tank", "fuel pump", "fuel filter",
        "fuel line", "fuel hose", "fuel pressure", "air cleaner", "air filter", "air intake", "intake system",
        "intake", "throttle body", "throttle valve", "air supply", "airbox", "air box", "exhaust system",
        "exhaust", "muffler", "silencer", "emission control", "evaporative emission", "evap", "pair",
        "catalytic", "oxygen sensor", "o2 sensor", "fuel system (dfi)", "fuel and exhaust", "fuel, air",
        "throttle body fuel injection", "fuel rail", "injector", "fuel injector", "fuel petcock", "fuel cock",
        "fuel distributor", "choke", "idle speed", "synchronising", "co value", "carburettor synchronization",
        "pilot screw", "fuel, lubricants and other fluids", "fuel & exhaust", "fuel and air", "air intake system",
        "exhaust & emissions", "intake & exhaust", "fuel / air / exhaust", "fuel, air & exhaust",
        "fuel preparation and control", "fuel and oil", "air cleaner filter", "air filter element",
        "intake air", "intake air system", "exhaust pipe", "exhaust pipes", "exhaust valve", "muffler assembly",
        "fuel injection system", "fuel pressure regulator", "fuel rail", "inlet", "inlet system",
        "kraftstoffsystem", "kraftstoff", "alimentazione", "alimentación", "alimentation",
        "fuel, air & exhaust", "fuel tank and lines", "fuel pump and filter", "air intake and exhaust",
        "float chamber", "float level", "air cutoff valve", "air cut-off valve", "carburettor body", "carburetor body",
        "choke mechanism", "fast idle", "idle mixture", "mixture screw", "vacuum piston", "jet needle", "needle jet",
        "main jet", "pilot jet", "throttle slide", "choke cable", "fuel cock", "petcock",
        "float chamber", "float level", "air cutoff valve", "air cut-off valve", "carburettor body", "carburetor body",
        "choke mechanism", "fast idle", "idle mixture", "mixture screw", "vacuum piston", "jet needle", "needle jet",
        "main jet", "pilot jet", "throttle slide", "choke cable", "fuel cock", "petcock",
    ],
    "transmission-final-drive": [
        "clutch", "transmission", "gearbox", "gear box", "gear change", "gear shift", "gearshift",
        "shift linkage", "gear shift linkage", "primary drive", "primary chain", "final drive", "drive chain",
        "drive belt", "belt drive", "shaft drive", "sprocket", "coupling", "starter clutch", "kickstarter",
        "kick starter", "cvt", "variator", "final reduction", "transfer case", "differential",
        "transmission and drive", "clutch and transmission", "clutch / transmission", "clutch / starter clutch",
        "transmission, clutch", "transmission & final drive", "gearbox and rear wheel drive", "transmission oil",
        "primary chain/lubricant", "primary chain case", "gear shift mechanism", "drive train", "drivetrain",
        "gear change control", "final drive system", "belt / chain drive", "transmission/clutch",
        "clutch & transmission", "rear wheel drive", "primary belt", "primary drive gear", "drive gear",
        "drive pulley", "driven face", "driven pulley", "planetary gear", "output shaft", "shift shaft",
        "transmission gear", "gear shifting", "gear selector", "shift drum", "shift fork", "gear position",
        "kick start", "kickstarter", "electric starter", "reverse gear", "reverse", "differential lock",
        "getriebe", "kupplung", "trasmissione", "frizione", "transmisión", "embrague", "transmission",
        "embrayage", "primary chaincase", "primary chaincase housing", "main drive gear", "gear and bearing",
        "drive components", "clutch release mechanism", "clutch control rod",
    ],
    "frame-bodywork": [
        "engine guard", "frame", "chassis", "bodywork", "body work", "body panel", "body panels", "panels",
        "fairing", "fairings", "cowling", "cowl", "seat", "seats", "fender", "fenders", "mudguard", "mudguards",
        "footrest", "footpeg", "foot board", "floorboard", "floor board", "luggage", "pannier", "panniers",
        "top box", "windscreen", "windshield", "wind shield", "mirror", "mirrors", "guard", "crash bar",
        "skid plate", "tank cover", "trim", "decal", "graphics", "body cover", "rear carrier", "grab rail",
        "subframe", "license plate", "number plate", "tail section", "front fairing", "cockpit", "body",
        "frame / body panels", "frame & bodywork", "body and frame", "frame and body", "passenger seat",
        "rider seat", "saddlebag", "saddlebags", "rear fender", "front fender", "bodywork and accessories",
        "frame / bodywork", "body panels / exhaust system", "frame / body panels / exhaust system", "stand",
        "stands", "centre stand", "center stand", "side stand", "jiffy stand", "kick stand", "main centre stand",
        "helmet lock", "screen", "wind deflectors", "top case", "lock barrel", "dualseat", "dual seat",
        "rear section", "side sections", "full fairing", "carrozzeria", "telaio", "carrocería", "chasis",
        "karosserie", "rahmen", "cadre", "carrosserie", "tail light", "tail lamp", "seat lock", "luggage rack",
        "rear rack", "carrier", "frame cover", "upper fairing", "lower fairing", "inner fairing",
        "front fender", "rear mudguard", "front mudguard", "body panel", "saddlebag guard", "fairing section",
        "fairing sections", "storage compartment", "glove box", "helmet box", "tool box", "tank console",
        "cockpit cover", "screen adjustment", "windshield adjustment", "mirror", "grab handle", "pillion",
    ],
    "suspension": [
        "suspension", "front fork", "front forks", "fork", "rear shock", "shock absorber", "swingarm",
        "swinging arm", "linkage", "suspension adjustment", "fork oil", "fork seal", "fork dust seal",
        "fork air gap", "fork spring", "rear suspension", "front suspension", "rear shock absorber",
        "suspension system", "rear cushion", "front and rear suspension", "shock", "fork leg", "fork tube",
        "fork cap", "fork piston", "suspension linkage", "spring strut", "leading link", "rear swinging arm",
        "suspensions", "sospensioni", "suspensión", "federung", "fahrwerk", "mono shock", "fork internals",
        "rear damper", "oil damper", "damper springs", "swing arm", "fork assembly", "fork assy",
        "front fork assy", "rear shock", "air suspension", "electronic suspension", "suspension damping",
        "fork clamps", "fork brace", "fork oil seal", "fork bushes", "fork bushing", "fork air",
        "rear linkage", "tie-rod", "tie rod", "cushion lever", "shock linkage", "rocker arm suspension",
        "front suspension strut", "rear suspension strut", "telescopic fork", "upside down fork", "usd fork",
    ],
    "steering-controls": [
        "steering", "steering stem", "steering head", "steering bearing", "handlebar", "handlebars",
        "handle bar", "controls", "control cables", "throttle", "throttle cable", "throttle grip", "lever",
        "levers", "grip", "grips", "steering damper", "cables", "clutch lever", "clutch cable", "brake lever",
        "handlebar switch", "handlebar switches", "steering column", "steering stem bearing",
        "handlebar and controls", "handle bar and controls", "throttle operation", "throttle cable play",
        "brake lever", "clutch cable", "control cable", "control cables", "handlebar removal",
        "handlebar installation", "handlebar adjustment", "handlebar fitting", "handlebar mount",
        "handlebar clamp", "handlebar riser", "left handlebar", "right handlebar", "grip heater", "heated grips",
        "steering lock", "ignition switch", "ignition lock", "steering head bearing", "steering stem",
        "steering damper", "electronic steering damper", "throttle body", "throttle bodies", "throttle position", "throttle cable", "throttle cables",
        "throttle control", "throttle operation", "throttle grip", "throttle cable adjustment", "throttle play",
        "throttle housing", "cable adjustment", "cable routing", "cables and controls", "switchgear",
        "handlebar controls", "handlebar switch", "handlebar switches", "clutch control", "clutch lever",
        "clutch cable", "control cable", "control cables", "cold-start cable", "cold start cable",
        "enrichener cable", "cable distributor", "cable divider",
    ],
    "wheels-tyres": [
        "wheel", "wheels", "tyre", "tire", "tyres", "tires", "rim", "rims", "spoke", "spokes", "hub",
        "hub bearing", "wheel bearing", "wheel bearings", "balancing", "wheel removal", "wheel installation",
        "front wheel", "rear wheel", "wheel and tyre", "wheels / tires", "wheels & tyres", "wheels and tyres",
        "front and rear wheels", "runout", "wheel lacing", "tire data", "tyre data", "tyre pressure",
        "tire pressure", "tyre change", "tire change", "front/rear wheel", "wheels/tires", "wheels / tyres",
        "rims and tyres", "wheels and tires", "wheel alignment", "wheel balance", "wheel rim", "wheel hub",
        "axle", "front axle", "rear axle", "spokes", "spoke tightness", "wheel spokes", "rim runout",
        "wheel truing", "tyre replacement", "tire replacement", "tube", "inner tube", "valve stem",
        "wheel speed sensor", "front wheel speed", "rear wheel speed", "wheels & tyres", "wheel lacing",
    ],
    "brakes": [
        "master brake cylinder", "brake cylinder", "brake", "brakes", "braking", "caliper", "calipers",
        "disc", "discs", "rotor", "rotors", "pad", "pads", "brake pad", "brake pads", "master cylinder",
        "brake fluid", "brake hose", "brake line", "abs", "anti-lock", "anti lock", "hydraulic brake",
        "drum brake", "brake pedal", "brake lever", "brake system", "brake system bleeding", "bleeding brakes",
        "front and rear brakes", "front brake", "rear brake", "brake disc", "brake caliper",
        "brake master cylinder", "brake bleeding", "combined brake", "brake system (abs)",
        "brake hose inspection", "abs sensor", "abs unit", "abs module", "brake caliper front",
        "brake caliper rear", "brake pedal adjustment", "brake lever adjustment", "drum brake system",
        "front disc brake system", "rear disc brake system", "pressure modulator", "freni", "frenos",
        "bremsen", "freins", "brake light", "brake lamp", "stop lamp", "stop light", "abs relay",
        "abs fuse", "brake switch", "brake pad replacement", "brake pad inspection", "brake disc",
        "brake rotor", "brake caliper", "brake line", "brake hose", "master cylinder", "caliper",
        "proportioning valve", "brake proportioning", "brake drum", "brake shoe", "brake shoes",
        "parking brake", "handbrake", "hand brake", "cbs", "combined braking", "cornering abs",
    ],
    "electrical-system": [
        "electrical", "electrical system", "electrical parts", "battery", "charging", "charging system",
        "alternator", "generator", "magneto", "stator", "regulator", "rectifier", "starter", "starter motor",
        "electric starter", "starting system", "ignition", "ignition system", "spark plug", "spark plugs",
        "lighting", "lights", "headlight", "headlights", "tail light", "taillight", "stop light", "turn signal",
        "indicator", "indicators", "instruments", "instrumentation", "instrument cluster", "instrument panel",
        "meter", "meters", "speedometer", "tachometer", "gauge", "gauges", "switches", "switch", "fuses",
        "fuse", "relay", "relays", "wiring harness", "harness", "horn", "lighting system", "accessory socket",
        "power outlet", "headlamp", "tail lamp", "position lamp", "brake light", "turn signals", "hazard",
        "ignition coil", "cdi", "tci", "stator coil", "pickup coil", "battery / charging system",
        "lights / meter / switches", "electrical equipment", "electrical components", "electric start",
        "charging and starting", "lighting and instruments", "instruments and switches", "battery charging",
        "charging circuit", "bulbs", "bulb requirements", "radio", "cassette player", "immobilizer",
        "transponder", "security system", "smart security system", "alarm", "engine electrics",
        "elektrische anlage", "elektrik", "impianto elettrico", "sistema eléctrico", "système électrique",
        "electrical & instrumentation", "signaling system", "turn indicators", "winker", "flasher", "coil",
        "ignition lead", "spark plug cap", "spark plug wire", "battery removal", "battery installation",
        "battery maintenance", "battery electrolyte", "battery charging", "charging coil", "lighting coil",
        "generator coil", "magneto coil", "start switch", "starter relay", "starter solenoid", "main switch",
        "ignition switch", "handlebar switch", "handlebar switches", "switch housing", "fuse box",
        "junction box", "electrical box", "ecu relay", "main relay", "fan relay", "fuel pump relay",
        "headlight relay", "turn signal relay", "hazard relay", "wiper", "horn switch", "neutral switch",
        "side stand switch", "clutch switch", "oil pressure switch", "temperature gauge", "fuel gauge",
        "clutch diode", "neutral switch", "gear position switch",
        "clutch diode", "neutral switch", "gear position switch",
        "clock", "instrument Housing", "speed sensor", "rpm sensor", "tachometer", "odometer", "trip meter",
        "indicator light", "warning light", "fault lamp", "mil lamp", "check engine lamp", "fuel level",
        "float", "fuel sender", "fuel level sensor", "sender unit", "regulator/rectifier", "rectifier/regulator",
        "electric starter", "starting circuit", "ignition circuit", "lighting circuit", "accessory circuit",
        "auxiliary power", "usb charger", "12v socket", "kühl", "batterie", "batterie", "batería",
        "électrique", "eimpianto", "electrical troubleshooting", "basic electronic knowledge",
    ],
    "diagnostics": [
        "diagnostics", "diagnostic", "self-diagnosis", "self diagnosis", "diagnosis", "fault diagnosis",
        "trouble diagnosis", "dtc", "dtcs", "fault code", "fault codes", "trouble code", "trouble codes",
        "service code", "diagnostic code", "diagnostic tool", "scan tool", "fault memory", "fault code memory",
        "diagnostic system", "self diagnosis system", "self-diagnosis system", "ecu", "engine control unit",
        "electronic control unit", "can bus", "diagnostic connector", "diagnostic mode", "blink code",
        "blink codes", "error code", "error codes", "fault diagnosis system", "diagnostic procedures",
        "diagnostic information", "sensor diagnosis", "diagnostic flow chart", "diagnostic flow",
        "self-diagnostic", "diagnosis system", "efi diagnostics", "engine management", "engine control system",
        "sensor", "sensors", "actuator", "actuators", "throttle position sensor", "crank position sensor",
        "map sensor", "iacv", "tps", "lambda sensor", "knock sensor", "temperature sensor", "speed sensor",
        "vehicle speed sensor", "gear position sensor", "tip over sensor", "bank angle sensor",
        "lean angle sensor", "breakout box", "ecm", "hfsm", "tsm", "wiggle test", "smart security system",
        "h-dsss", "arming/disarming", "service/emergency functions", "warnings and alarms", "no ecm power",
        "starts, then stalls", "engine cranks, but will not start", "immobilizer", "transponder",
        "security system", "diagnostic connector", "motronic", "motronic control unit", "control unit",
        "engine control module", "ignition control module", "fd", "fi system", "fuel injection control",
        "injection control", "idle control", "idle speed control", "throttle control", "ride mode",
        "riding mode", "rider mode", "traction control", "wheelie control", "launch control", "quick shifter",
        "quickshifter", "cruise control", "electronic suspension", "diagnostic trouble code", "malfunction",
        "system diagnosis", "control system", "sensor", "sensors", "breakout box", "fault memory",
        "fault code memory", "reading fault codes", "clearing fault codes", "retrieving trouble codes",
        "check engine lamp", "mil", "malfunction indicator", "diagnostic test", "diagnostic mode",
    ],
    "wiring-diagrams": [
        "wiring diagram", "wiring diagrams", "wiring schematic", "wiring", "schematic", "schematics",
        "circuit diagram", "circuit diagrams", "electrical circuit", "electrical circuits",
        "electrical circuit inspection", "connectors", "connector", "connector repair", "pinout",
        "wire color", "wire colors", "cable routing", "hose and wire routing", "index to wiring diagrams",
        "wiring and connectors", "wiring / connectors", "electrical wiring", "wiring diagram location",
        "wiring harness routing", "circuit inspection", "how to read wiring diagrams", "electrical schematic",
        "wire harness", "electrical connectors", "wiring diagram index", "system diagram", "system location",
        "system wiring", "wiring diagram & connectors", "wiring diagrams & connectors", "schaltplan",
        "schéma de câblage", "schema elettrico", "esquema eléctrico", "wire, and hose routing",
        "cable, wire, and hose routing", "hose routing", "wire routing", "connector pinout", "terminal",
        "terminals", "deutsch connector", "amp connector", "metri-pack", "multilock", "crimping",
        "electrical connector", "connector repair", "terminal repair", "wiring repair", "wire repair",
        "harness repair", "cable routing", "wire routing", "hose and cable routing",
    ],
    "electric-powertrain": [
        "high voltage", "high-voltage", "battery pack", "battery module", "battery modules",
        "battery management", "battery management system", "bms", "onboard charger", "on-board charger",
        "charging port", "charge port", "charge connector", "charging socket", "charging cable",
        "traction motor", "electric motor", "drive motor", "motor controller", "motor control unit",
        "motor control", "motor cable", "motor unit", "motor assembly", "motor removal",
        "motor installation", "inverter", "dc-dc", "dc/dc", "dc converter", "power electronics",
        "electric powertrain", "electric drive", "electric machine", "electric vehicle", "ev system",
        "thermal management", "battery thermal", "battery cooling", "battery heating", "high voltage battery",
        "hv battery", "hv system", "hv components", "high voltage system", "high-voltage cable",
        "high voltage cable", "battery pack removal", "battery pack installation", "traction battery",
        "service disconnect", "battery disconnect", "contactors", "contactor", "cell module",
        "battery cell", "battery cells", "battery tray", "battery enclosure", "state of charge", "soc",
        "motor hardware", "drive unit", "electrical drive",
    ],
    "troubleshooting": [
        "doesn't start", "does not start", "won't start", "will not start", "starting difficulty", "poor running",
        "no power", "overheating", "over heating", "gear shifting faulty", "shifting faulty",
        "handling and / or stability", "stability unsatisfactory", "battery trouble", "engine won't turn",
        "won't turn over", "troubleshooting", "trouble shooting", "fault finding", "troubleshoot", "symptoms",
        "symptom chart", "troubleshooting chart", "troubleshooting guide", "troubleshooting procedures",
        "problem diagnosis", "common problems", "fault table", "electronic diagnostics", "electrical diagnostics",
        "sportster troubleshooting", "diagnostic troubleshooting", "troubleshooting and diagnostics",
        "trouble diagnosis", "fehlersuche", "dépannage", "ricerca guasti", "solución de problemas",
        "symptom and possible causes", "unstable handling", "exhaust smokes excessively", "abnormal frame noise",
        "brake doesn't hold", "clutch operation faulty", "over cooling", "engine won't turn over",
        "starting problems", "running problems", "poor performance", "unusual noise", "vibration", "leak",
        "leaks", "abnormal", "fault", "faults", "problem", "problems", "symptom", "symptoms",
    ],
    "appendix-index": [
        "appendix", "appendices", "index", "glossary", "supplement", "supplements", "service supplement",
        "supplementary", "metric conversion", "unit conversion", "conversion tables", "appendix a",
        "appendix b", "appendix c", "technical supplement", "schematics index", "reference data",
        "standard torque", "standard fasteners", "conversions", "fluid conversions", "torque settings",
        "service wear limits", "conversion", "length conversion", "fluid conversion", "torque conversion",
        "metric conversions", "standard tightening torque", "tightening torque standard", "warranty",
        "supplemental", "appendix index", "index & appendix",
    ],
}

ACRONYMS = set("""ABS AC DC ECU EFI DFI DTC DTCS LED LCD HID TCI CDI IMU CAN CVT DCT OHV DOHC SOHC RPM PS HP KG KM KMH NM MM CM CC UK US USA EU SEA CAL TPS MAP IACV MAF O2 CO HC NOX SAE JASO API ISO DOT VIN BMS HV EV BEV PHEV USB GPS TPMS TFT R1 R6 R15 R125 R3 R7 R1M R1S R6S XSR MT YZF XJR FZ FZS FZR FJR WR YZ YFM YFZ XT XTZ XMAX TMAX PCX CB CBR CRF CR CBF RR SP SE LE EX LX DX SX GT GTS GTV HPE RS RT GS GSA R GSX SV DL VX TL RM RMX DR KLR KX KLX ZX VN EN Z W H2 SX NORDEN SVARTPILEN VITPILEN FE TE FC FS FX SM SMR 4T 2T 4WD 2WD AWD FI MPI MFI GDI ECM PCM HMI DRL EVAP PAIR PCV EGR ESD ISG TSM HFSM ECM H-DSSS NN RH LH FR RR FL HRC KRT A2 ADAS GPS TPMS YPVS TSSM HFSM ABS CBS PDI VIN V.I.N ETV FI I.E IE IGET TFT""".split())
SMALL_WORDS = {"and", "or", "of", "the", "to", "for", "in", "on", "with", "by", "a", "an", "from", "into",
               "at", "as", "vs", "via", "per", "up", "down", "out", "off", "over", "under", "between",
               "through", "during", "before", "after", "without", "within"}

TITLE_ALIASES = {
    "gen info": "General Information", "general info": "General Information", "gen. info": "General Information",
    "ral information": "General Information", "chk adj": "Checks and Adjustments", "chk. adj.": "Checks and Adjustments",
    "trobleshooting": "Troubleshooting", "troubleshoobl mg": "Troubleshooting", "trouble shooting": "Troubleshooting",
    "troubleshoot": "Troubleshooting", "trouble diagnosis": "Troubleshooting",
    "troubleshooting guide": "Troubleshooting Guide", "specificatons": "Specifications",
    "specifcations": "Specifications", "maintanance": "Maintenance", "maintence": "Maintenance",
    "electical system": "Electrical System", "electrical systen": "Electrical System",
    "lubricaton system": "Lubrication System", "table of content": "Contents", "table of contents": "Contents",
    "contents": "Contents", "sym contents": "Contents", "important manual information": "Important Manual Information",
    "gen info features": "Features", "torque values": "Torque Values", "torque value": "Torque Values",
    "tightening torques": "Tightening Torques", "tightening torque": "Tightening Torque",
    "technical data": "Technical Data", "technica data": "Technical Data", "general specifications": "General Specifications",
    "2005 touring models": "Touring Models", "service manual": "Service Manual", "self diagnosis": "Self-Diagnosis",
    "self diagnostics": "Self-Diagnosis", "self-diagnosis system": "Self-Diagnosis System",
    "periodical maintenance": "Periodic Maintenance", "periodic maintenance": "Periodic Maintenance",
    "regular inspection and adjustments": "Periodic Inspection and Adjustments", "special tool": "Special Tools",
    "special tools": "Special Tools", "tooling": "Special Tools", "wiring diagram": "Wiring Diagram",
    "wiring diagrams": "Wiring Diagrams", "wiring schematics": "Wiring Diagrams", "engine": "Engine",
    "engine mechanical": "Engine Mechanical", "front fork": "Front Fork", "front forks": "Front Forks",
    "rear shock absorber": "Rear Shock Absorber", "carburetor": "Carburettor", "carburetors": "Carburettors",
    "carburetion": "Fuel System", "tire": "Tyre", "tires": "Tyres", "tire data": "Tyre Data",
    "tire pressure": "Tyre Pressure", "color": "Colour", "center": "Centre", "center stand": "Centre Stand",
    "main center stand": "Main Centre Stand", "general view": "General View", "overview": "Overview",
    "setup": "Set-Up", "set up": "Set-Up", "pre delivery": "Pre-Delivery", "pre-delivery": "Pre-Delivery",
    "troubleshooting overview": "Troubleshooting Overview", "xploded v 1ew": "Exploded View",
    "xploded view": "Exploded View", "win shield": "Windshield", "wind shield": "Windshield",
    "handle bar": "Handlebar", "handle bars": "Handlebars", "spark plug": "Spark Plug",
    "spark plugs": "Spark Plugs", "drive belt": "Drive Belt", "final drive": "Final Drive",
    "bol": "Bolt", "bols": "Bolts", "air filter": "Air Filter", "oil filter": "Oil Filter",
    "front wheel": "Front Wheel", "rear wheel": "Rear Wheel", "fuel tank": "Fuel Tank",
    "fuel pump": "Fuel Pump", "oil pump": "Oil Pump", "water pump": "Water Pump", "radiator": "Radiator",
    "thermostat": "Thermostat", "battery": "Battery", "clutch": "Clutch", "transmission": "Transmission",
    "crankshaft": "Crankshaft", "crankcase": "Crankcase", "cylinder head": "Cylinder Head",
    "cylinder": "Cylinder", "piston": "Piston", "chain": "Chain", "sprocket": "Sprocket",
}

GENERIC_SUB = {
    "general", "procedure", "procedures", "removal", "installation", "inspection", "cleaning", "assembly",
    "disassembly", "disassembling", "assembling", "refitting", "removal/installation",
    "removal and installation", "installation and removal", "overview", "service information", "features",
    "caution", "warning", "note", "important", "precautions", "preparation", "check", "checks",
    "adjustment", "adjustments", "testing", "test", "measurement", "measurements",
    "inspection and adjustment", "removal/installation", "disassembly/assembly", "assembly/disassembly",
    "removing", "installing", "removing/installing", "removal/installing", "installation/removal",
    "disassemble", "assemble", "dismantling", "reassembling", "dismantling/reassembling",
    "dismantling and assembling", "disassembling and assembling", "cleaning and inspection",
    "inspection and cleaning", "checking", "measuring", "measuring and inspecting", "service",
    "warnings", "warning", "cautions", "caution", "notes", "note", "important notice", "notice",
    "contents", "table of contents",
}

COMMON_TITLES = [
    "General Information", "Specifications", "Technical Data", "Service Information", "Special Tools",
    "Maintenance", "Troubleshooting", "General Safety", "Service Rules", "Important Information",
    "How to Use This Manual", "Symbols", "Abbreviations", "Contents", "Foreword", "Preface", "Introduction",
    "Overview", "Inspection", "Adjustment", "Adjustments", "Removal", "Installation", "Disassembly",
    "Assembly", "Cleaning", "Lubrication", "Fuel System", "Electrical System", "Cooling System", "Engine",
    "Transmission", "Clutch", "Brakes", "Suspension", "Frame", "Wheels", "Tyres", "Steering",
    "Exhaust System", "Bodywork", "Wiring Diagram", "Periodic Maintenance", "Maintenance Schedule",
    "Exploded View", "Service Data", "Torque Values", "Special Tool", "General", "Procedure", "Caution",
    "Warning", "Note", "Important", "Features", "Carburettor", "Fuel Injection System", "Ignition System",
    "Charging System", "Starting System", "Battery", "Lighting System", "Instruments", "Switches", "Fuses",
    "Brake System", "Front Fork", "Rear Shock Absorber", "Swingarm", "Drive Chain", "Drive Belt",
    "Final Drive", "Primary Drive", "Crankcase", "Crankshaft", "Cylinder Head", "Cylinder", "Piston",
    "Camshaft", "Valves", "Valve Clearance", "Engine Oil", "Oil Filter", "Oil Pump", "Radiator", "Water Pump",
    "Thermostat", "Air Cleaner", "Fuel Tank", "Fuel Pump", "Throttle Body", "Diagnostics", "Self-Diagnosis",
    "Fault Codes", "Troubleshooting Guide", "Wiring Diagrams", "Connectors", "Fuse Box", "Relay",
    "Handlebar", "Controls", "Cables", "Seat", "Fender", "Fairing", "Body Panels", "Front Wheel",
    "Rear Wheel", "Spark Plug", "Spark Plugs", "Drive Chain", "Drive Belt", "Clutch Lever", "Brake Lever",
    "Brake Pads", "Brake Disc", "Brake Caliper", "Master Cylinder", "Front Brake", "Rear Brake",
    "Steering Stem", "Steering Head", "Fuel Injection", "Fuel Pump", "Oil Level", "Oil Change",
    "Cylinder Head Cover", "Valve Clearance Adjustment", "Engine Removal", "Engine Installation",
    "Engine Removal/Installation", "Fuel Line", "Throttle Cable", "Cable Adjustment", "Clutch Adjustment",
    "Chain Adjustment", "Tyre Pressure", "Wheel Removal", "Wheel Installation", "Battery Removal",
    "Battery Installation", "Brake Fluid", "Coolant", "Radiator Hose", "Water Pump", "Thermostat",
    "Engine Oil and Oil Filter", "Air Filter", "Spark Plug Replacement", "Valve Clearance",
]

# Standard quick-reference groups, derived from the standardized chapters/topics.
QUICK_REFERENCE_GROUPS = [
    ("Specifications", {"specifications"}),
    ("Torque & Tightening", set()),
    ("Fluids & Consumables", set()),
    ("Maintenance", {"maintenance"}),
    ("Special Tools", {"special-tools"}),
    ("Diagnostics & DTCs", {"diagnostics"}),
    ("Wiring & Connectors", {"wiring-diagrams"}),
    ("Troubleshooting", {"troubleshooting"}),
    ("Electric Powertrain", {"electric-powertrain"}),
]
QUICK_KEYWORDS = {
    "Torque & Tightening": ("torque", "tightening", "fastener", "locking agent"),
    "Fluids & Consumables": ("oil", "coolant", "fluid", "grease", "sealant", "lubricant"),
    "Diagnostics & DTCs": ("diagnos", "dtc", "fault code", "trouble code", "self-diagnosis"),
    "Wiring & Connectors": ("wiring", "schematic", "connector", "pinout", "terminal"),
    "Troubleshooting": ("troubleshoot", "symptom", "fault finding"),
    "Electric Powertrain": ("high voltage", "battery pack", "charger", "electric motor", "traction motor"),
}


def clean_raw_title(raw: Any) -> str:
    t = unicodedata.normalize("NFKC", str(raw or ""))
    t = t.replace("\u00ad", "").replace("_", " ").replace("\u00a0", " ")
    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def strip_prefixes(t: str) -> str:
    s = t
    s = re.sub(r"^(?:section|chapter|part|chapitre|kapitel|capitolo|cap\.?)\s*\d+[A-Za-z]?\s*[-–—.:)]?\s*", "", s, flags=re.I)
    s = re.sub(r"^\d+(?:\.\d+)+\s*[-–—.:)]?\s*", "", s)
    s = re.sub(r"^\d+\s*[-–—]\s*\d+\s*[-–—.:)]?\s*", "", s)
    s = re.sub(r"^\d+\s*[-–—:]\s+(?=[A-Za-z])", "", s)
    s = re.sub(r"^\d+\.\s+", "", s)
    s = re.sub(r"^\d{1,2}\s+(?=[A-Za-z])", "", s)
    s = re.sub(r"^[A-Z]\.\d+(?:\.\d+)?\s*", "", s)
    s = re.sub(r"^[IVXLCDM]+\.\s+", "", s, flags=re.I)
    s = re.sub(r"^Cap:[A-Za-z ]+\s*", "", s, flags=re.I)
    s = re.sub(r"^(?:page|p\.?)\s*\d+(?:\s*[-–]\s*\d+)?\s*[:.-]?\s*", "", s, flags=re.I)
    s = re.sub(r"^\([^)]{1,24}\)\s*", "", s)
    chaplist = (
        r"(?:general information(?:\s*/\s*trouble diagnosis)?|trouble diagnosis|maintenance information|"
        r"periodic maintenance|periodical maintenance|lubrication system|fuel system|removal of engine|"
        r"cylinder head/valve|electrical system|chassis|engine|drive system|steering system|"
        r"suspension system|brakes? system|body|frame)"
    )
    changed = True
    while changed:
        changed = False
        m = re.match(
            r"^(?:sym|honda|yamaha|kawasaki|suzuki|ducati|bmw|harley\s+davidson|harley|triumph|aprilia|"
            r"ktm|piaggio|vespa|kymco|hyosung|tvs|royal\s+enfield)\s*[-–:]?\s*",
            s, flags=re.I,
        )
        if m and len(s) > m.end() + 2:
            s = s[m.end():]
            changed = True
        m = re.match(
            r"^\d+(?:\.\d+)?\s*\.?\s*" + chaplist + r"\b\s*(?:/\s*trouble diagnosis)?\s*[-–:/]?\s*",
            s, flags=re.I,
        )
        if m and len(s) > m.end() + 2:
            s = s[m.end():]
            changed = True
    return s.strip(" -–—:;,./|")


def title_case(t: str) -> str:
    if not t:
        return t
    t = re.sub(r"\s+", " ", t).strip()
    out = []
    word_index = 0
    token_re = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?", re.UNICODE)
    pos = 0
    for m in token_re.finditer(t):
        out.append(t[pos:m.start()])
        word = m.group(0)
        pos = m.end()
        prev = t[m.start() - 1] if m.start() > 0 else ""
        at_word_start = m.start() == 0 or not prev.isalnum()
        up = word.upper()
        if "'" in word:
            a, b = word.split("'", 1)
            if a.upper() in ACRONYMS:
                a = a.upper()
            else:
                a = a[:1].upper() + a[1:].lower() if at_word_start else a.lower()
            new = a + "'" + b.lower()
        elif word.lower() in SMALL_WORDS and word_index > 0 and at_word_start:
            new = word.lower()
        elif up in ACRONYMS:
            new = up
        elif any(ch.isdigit() for ch in word):
            new = word if any(c.isupper() for c in word) else up
        else:
            new = word[:1].upper() + word[1:].lower() if at_word_start else word.lower()
        out.append(new)
        word_index += 1
    out.append(t[pos:])
    res = "".join(out)
    res = re.sub(r"\s*/\s*", " / ", res)
    # keep compound hyphens compact for common prefixes, otherwise preserve separator spacing
    res = re.sub(r"(?i)\b(Anti|Self|Tie|Pre|Post|Off|On|Over|Under|High|Low|Built|Plug|Quick|Lock|Four|Two|Three)\s*-\s*(?=[A-Za-z])", lambda m: m.group(1) + "-", res)
    res = re.sub(r"\s+", " ", res).strip(' \t\r\n-–—:;,./|"')
    return res


def strip_title_for_match(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(t or "").lower()).strip()


def fix_common_title(t: str) -> str:
    if len(t) > 42 or len(t) < 4:
        return t
    key = strip_title_for_match(t)
    best = None
    score = 0.0
    for c in COMMON_TITLES:
        ck = strip_title_for_match(c)
        r = difflib.SequenceMatcher(None, key, ck).ratio()
        if r > score:
            score = r
            best = c
    if score >= 0.88 and best and strip_title_for_match(best) != key:
        return best
    return t


def normalize_title(raw: Any, context: str = "", model: str = "") -> str:
    t = clean_raw_title(raw)
    if not t:
        return ""
    t = t.replace("–", "-").replace("—", "-")
    key = re.sub(r"\s+", " ", t.lower()).strip(" .:;-")
    if key in TITLE_ALIASES:
        return TITLE_ALIASES[key]
    t = strip_prefixes(t)
    if not t:
        return ""
    t = t.strip(" \t\r\n.,:;-_–—\"'")
    if t.startswith("(") and ")" not in t:
        t = t[1:].strip()
    t = re.sub(r"\bTire\b", "Tyre", t)
    t = re.sub(r"\bTires\b", "Tyres", t)
    t = re.sub(r"\bCarburetor\b", "Carburettor", t)
    t = re.sub(r"\bCarburetors\b", "Carburettors", t)
    t = re.sub(r"\bTie\s*-\s*Rod\b", "Tie-Rod", t, flags=re.I)
    t = title_case(t)
    k2 = strip_title_for_match(t)
    if k2 in TITLE_ALIASES:
        return TITLE_ALIASES[k2]
    t = fix_common_title(t)
    t = title_case(t)
    t = re.sub(r"\s*(?:&|and|or|with|for|of|to)\s*$", "", t, flags=re.I).strip()
    return t.strip()


def classify_title(title: str) -> str:
    tl = " " + strip_title_for_match(title) + " "
    if not tl.strip():
        return ""
    best_score = 0
    best_slug = ""
    for slug, kws in KEYWORDS.items():
        slug_score = 0
        for kw in kws:
            k = " " + strip_title_for_match(kw) + " "
            if k in tl:
                # slightly prefer phrases over single common words of same length
                slug_score = max(slug_score, len(k) + (3 if " " in k.strip() else 0))
        if slug_score > best_score:
            best_score = slug_score
            best_slug = slug
    return best_slug if best_score >= 3 else ""


def is_noise_title(title: Any, meta: dict[str, Any]) -> bool:
    t = clean_raw_title(title)
    if not t or len(t.strip()) <= 1:
        return True
    s = t.strip()
    if re.fullmatch(r"\d+\s*-\s*\d+", s):
        return True
    if re.fullmatch(r"page\s*\d+", s, re.I):
        return True
    if re.fullmatch(r"(?:p\.?\s*)?\d+", s, re.I):
        return True
    if re.search(r"\.pdf$", s, re.I):
        return True
    if re.fullmatch(r"[\W_]+", s):
        return True
    if re.fullmatch(r"(?:section|chapter)\s*\d+", s, re.I):
        return True
    if s.startswith(("<<", ">>", "http://", "https://")):
        return True
    if not any(ch.isalpha() for ch in s):
        return True
    letters = sum(ch.isalpha() for ch in s)
    digits = sum(ch.isdigit() for ch in s)
    symbols = len(s) - letters - digits - len(re.findall(r"\s", s))
    if symbols >= 2 and (digits > letters or letters <= 3):
        return True
    if re.search(r"\d[+\-]\d|\|", s) and not re.search(r"\b(?:O2|CO2|4T|2T|4WD|2WD|ABS|EFI|DFI)\b", s):
        return True
    words = re.findall(r"[A-Za-z0-9]+", s)
    model_words = re.findall(r"[A-Za-z0-9]+", str(meta.get("model", "")) + " " + str(meta.get("manufacturer", "")))
    model_comp = "".join(w.lower() for w in model_words)
    comp = "".join(w.lower() for w in words)
    if model_comp and len(comp) >= 4 and comp in model_comp and len(comp) <= len(model_comp) + 4:
        return True
    if len(words) >= 3 and all(len(w) <= 2 for w in words):
        return True
    if words and not any(w.isalpha() and len(w) >= 3 for w in words) and len(comp) > 3:
        return True
    if len(s) <= 3 and s.upper() not in {"ABS", "ECU", "EFI", "DFI", "TCI", "CDI", "LED", "TPS", "MAP", "O2", "AC", "DC", "CVT", "EV", "HV"}:
        return True
    return False


def topic_is_noise(raw: Any, norm: str, meta: dict[str, Any]) -> bool:
    return (not norm) or is_noise_title(raw, meta) or is_noise_title(norm, meta)


def topic_is_noise(raw: Any, norm: str, meta: dict[str, Any]) -> bool:
    return (not norm) or is_noise_title(raw, meta) or is_noise_title(norm, meta)


def make_soup(content: str) -> BeautifulSoup:
    return BeautifulSoup(content, "lxml")


def extract_raw_topics(meta: dict[str, Any], soup: BeautifulSoup) -> list[dict[str, Any]]:
    section_meta = {
        s["id"]: s
        for ch in meta.get("chapters") or []
        for s in ch.get("sections") or []
    }
    chapter_titles_by_id: dict[str, str] = {}
    for ch in soup.find_all("section", class_="chapter"):
        cid = ch.get("id") or ""
        h1 = ch.find("h1", recursive=False)
        if h1 is None:
            h1 = ch.find("h1")
        title = clean_raw_title(h1.get_text(" ", strip=True) if h1 else "")
        chapter_titles_by_id[cid] = title
    # Some documents may have chapter wrappers not carrying an id on the nearest ancestor after repair.
    topics: list[dict[str, Any]] = []
    chapters = soup.find_all("section", class_="chapter")
    seen_sections: set[str] = set()
    for chapter in chapters:
        ch_id = chapter.get("id") or ""
        h1 = chapter.find("h1", recursive=False) or chapter.find("h1")
        ch_title = clean_raw_title(h1.get_text(" ", strip=True) if h1 else chapter_titles_by_id.get(ch_id, ""))
        # direct sections whose nearest chapter ancestor is this chapter
        sections = []
        for sec in chapter.find_all("section", class_="section"):
            nearest = sec.find_parent("section", class_="chapter")
            if nearest is chapter:
                sections.append(sec)
        for sec in sections:
            sid = sec.get("id") or ""
            if sid and sid in seen_sections:
                continue
            if sid:
                seen_sections.add(sid)
            h2 = sec.find("h2", class_="section-title")
            raw_title = clean_raw_title(h2.get_text(" ", strip=True) if h2 else section_meta.get(sid, {}).get("title", ""))
            # Malformed source HTML can nest later chapters/sections inside a callout
            # or paragraph.  Strip descendant section nodes from this topic body;
            # those nested topics are extracted separately in document order.
            body_source = sec
            if sec.find("section"):
                body_source = copy.copy(sec)
                for nested in body_source.find_all("section"):
                    nested.decompose()
            body_parts: list[str] = []
            content_parts: list[str] = []
            for child in list(body_source.children):
                name = getattr(child, "name", None)
                if name == "h2":
                    continue
                if name == "section":
                    # nested malformed chapter/section; extracted separately in document order
                    continue
                classes = getattr(child, "get", lambda *a, **k: None)("class") if name else None
                classes = classes or []
                if not name and not str(child).strip():
                    continue
                if name == "span" and "source-page" in classes:
                    body_parts.append(str(child))
                    continue
                part = str(child)
                body_parts.append(part)
                content_parts.append(part)
            if not content_parts:
                # Empty heading-only section, no technical content to preserve.
                continue
            smeta = section_meta.get(sid, {})
            topics.append({
                "id": sid,
                "raw": raw_title,
                "chapter_id": ch_id,
                "chapter_raw": ch_title,
                "meta": smeta,
                "sourcePages": list(smeta.get("sourcePages") or []),
                "body_parts": body_parts,
                "content_parts": content_parts,
            })
    return topics


def group_by_source_chapter(topics: list[dict[str, Any]]) -> list[tuple[str, list[dict[str, Any]]]]:
    order: list[str] = []
    groups: dict[str, list[dict[str, Any]]] = OrderedDict()
    key_fallback = 0
    for t in topics:
        key = t.get("chapter_id") or ""
        if not key:
            key = f"__chapter_{key_fallback}"
            key_fallback += 1
        if key not in groups:
            order.append(key)
            groups[key] = []
        groups[key].append(t)
    return [(k, groups[k]) for k in order]


def build_standard_structure(meta: dict[str, Any], topics: list[dict[str, Any]]) -> list[tuple[str, list[dict[str, Any]]]]:
    manual_title = clean_raw_title(meta.get("title", ""))
    manual_model = str(meta.get("model", ""))

    def generic_chapter(ct: str) -> bool:
        if not ct:
            return True
        if ct.lower() == manual_title.lower():
            return True
        if re.search(r"\.pdf$|^page \d+|^section \d+$|_", ct, re.I):
            return True
        if is_noise_title(ct, meta):
            return True
        # Manual id/model-only headings are not meaningful chapter names.
        ct_comp = re.sub(r"[^a-z0-9]+", "", ct.lower())
        if ct_comp and len(ct_comp) >= 4 and ct_comp in re.sub(r"[^a-z0-9]+", "", manual_title.lower()) and len(ct) <= len(manual_title) + 4:
            return True
        return False

    # map source chapters to canonical chapter once
    chapter_map: dict[str, str] = {}
    for _, group in group_by_source_chapter(topics):
        ct = group[0]["chapter_raw"]
        if generic_chapter(ct):
            chapter_map[ct] = ""
        else:
            chapter_map[ct] = classify_title(ct)

    out: list[dict[str, Any]] = []
    prev_ch = "general-information"
    for _, group in group_by_source_chapter(topics):
        ch_title = group[0]["chapter_raw"]
        src = chapter_map.get(ch_title) or ""
        if src == "appendix-index":
            src = ""
        norms = [normalize_title(x["raw"], ch_title, manual_model) for x in group]
        keys = [strip_title_for_match(n) for n in norms]
        if not generic_chapter(ch_title):
            ch_norm = normalize_title(ch_title)
            ch_key = strip_title_for_match(ch_norm)
            # A single topic under a meaningful chapter inherits the chapter title
            # when the extracted subheading is only a generic placeholder/noise.
            if len(group) == 1 and ch_key and (
                not norms[0] or keys[0] in GENERIC_SUB or keys[0] == ch_key or is_noise_title(group[0]["raw"], meta)
            ):
                norms[0] = ch_norm
                keys[0] = ch_key
        if src:
            canons = [src] * len(group)
            if src in ("troubleshooting", "electrical-system"):
                for i, (n, k) in enumerate(zip(norms, keys)):
                    if not n or k in GENERIC_SUB:
                        continue
                    alt = classify_title(n)
                    if alt and alt != src and len(k) > 3 and alt in (
                        "troubleshooting", "wiring-diagrams", "diagnostics", "brakes", "suspension",
                        "cooling-system", "fuel-air-exhaust", "engine-mechanical",
                        "transmission-final-drive", "frame-bodywork", "steering-controls",
                        "wheels-tyres", "engine-lubrication", "electric-powertrain",
                    ):
                        canons[i] = alt
        else:
            hits: list[str] = []
            for x, n, k in zip(group, norms, keys):
                if not n or k in GENERIC_SUB or topic_is_noise(x["raw"], n, meta):
                    hits.append("")
                else:
                    hits.append(classify_title(n) or "")
            first_idx = next((i for i, h in enumerate(hits) if h), None)
            if first_idx is None:
                canons = [prev_ch] * len(group)
            else:
                canons = []
                last = prev_ch
                for i, h in enumerate(hits):
                    if i < first_idx:
                        canons.append(hits[first_idx])
                    elif h:
                        last = h
                        canons.append(h)
                    else:
                        canons.append(last)
        for x, n, k, canon in zip(group, norms, keys, canons):
            prev_ch = canon
            out.append({
                **x,
                "norm": n,
                "canon": canon,
                "merged_ids": [],
                "subtopics": [],
                "merged_parts": [],
            })

    # Group topics into canonical chapters first (stable source order within each
    # chapter), then merge noise/generic subheads and duplicates inside a chapter.
    by_chapter: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in out:
        by_chapter[t["canon"]].append(t)

    ordered: list[tuple[str, list[dict[str, Any]]]] = []
    for slug, title, _ in CHAPTERS:
        group = by_chapter.get(slug)
        if not group:
            continue
        kept: list[dict[str, Any]] = []
        for t in group:
            key = strip_title_for_match(t["norm"])
            noise = topic_is_noise(t["raw"], t["norm"], meta)
            generic = key in GENERIC_SUB
            if kept and (noise or generic or key == strip_title_for_match(kept[-1]["norm"])):
                prev = kept[-1]
                if not noise and key != strip_title_for_match(prev["norm"]):
                    prev["subtopics"].append(t["norm"])
                    prev["merged_parts"].append((t["norm"], t["body_parts"]))
                else:
                    prev["merged_parts"].append((None, t["body_parts"]))
                prev["merged_ids"].append(t["id"])
                prev["sourcePages"] = sorted(set(prev["sourcePages"]) | set(t["sourcePages"]))
                continue
            item = dict(t)
            if noise:
                item["norm"] = f"{title} Overview"
            kept.append(item)
        for t in kept:
            key = strip_title_for_match(t["norm"])
            if key in ("overview", "general", "service manual", "") or key == strip_title_for_match(title):
                t["norm"] = f"{title} Overview"
        dedup: list[dict[str, Any]] = []
        seen_titles: dict[str, dict[str, Any]] = {}
        for t in kept:
            key = strip_title_for_match(t["norm"])
            if key in seen_titles:
                prev = seen_titles[key]
                prev["merged_ids"].append(t["id"])
                prev["merged_ids"].extend(t.get("merged_ids", []))
                prev["merged_parts"].append((None, t["body_parts"]))
                for subtopic, parts in t.get("merged_parts", []):
                    prev["merged_parts"].append((subtopic, parts))
                prev["sourcePages"] = sorted(set(prev["sourcePages"]) | set(t["sourcePages"]))
                continue
            seen_titles[key] = t
            dedup.append(t)
        ordered.append((slug, dedup))
    return ordered


def build_quick_reference(chapters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    extra_keywords = {
        "Specifications": ("specification", "technical data", "service data"),
        "Maintenance": ("maintenance", "periodic", "daily check", "inspection"),
        "Special Tools": ("special tool", "special tools", "service tool", "tool kit"),
        "Diagnostics & DTCs": ("diagnos", "dtc", "fault code", "trouble code", "self-diagnosis", "error code"),
        "Wiring & Connectors": ("wiring", "schematic", "connector", "pinout", "terminal"),
        "Troubleshooting": ("troubleshoot", "symptom", "fault finding"),
        "Electric Powertrain": ("high voltage", "battery pack", "charger", "electric motor", "traction motor"),
        "Torque & Tightening": ("torque", "tightening", "fastener", "locking agent"),
        "Fluids & Consumables": ("oil", "coolant", "fluid", "grease", "sealant", "lubricant"),
    }
    for label, chapter_set in QUICK_REFERENCE_GROUPS:
        matches = []
        seen: set[str] = set()
        keywords = extra_keywords.get(label, ())
        for chapter in chapters:
            for section in chapter.get("sections", []):
                if section["id"] in seen:
                    continue
                title = section.get("title", "")
                tl = title.lower()
                chapter_match = chapter.get("_slug") in chapter_set if chapter_set else False
                keyword_match = any(k in tl for k in keywords)
                if chapter_match or keyword_match:
                    seen.add(section["id"])
                    matches.append({
                        "id": section["id"],
                        "title": title,
                        "chapter": chapter["title"],
                        "sourcePages": section.get("sourcePages", []),
                    })
                if len(matches) >= 12:
                    break
            if len(matches) >= 12:
                break
        if matches:
            result.append({"label": label, "topics": matches})
    return result

def normalize_h3_in_html(html_text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        attrs = m.group(1)
        inner = m.group(2)
        raw = html.unescape(re.sub(r"<[^>]+>", "", inner))
        title = normalize_title(raw)
        if not title:
            return m.group(0)
        return f"<h3{attrs}>{html.escape(title, quote=False)}</h3>"
    return re.sub(r"<h3([^>]*)>(.*?)</h3>", repl, html_text, flags=re.S | re.I)


def render_section_html(topic: dict[str, Any]) -> str:
    sid = html.escape(topic["id"], quote=True)
    title = html.escape(topic["norm"], quote=False)
    parts = list(topic["body_parts"])
    for subtopic, subparts in topic.get("merged_parts", []):
        if subtopic:
            parts.append(f"<h3>{html.escape(subtopic, quote=False)}</h3>")
        parts.extend(subparts)
    body = "".join(parts)
    return (
        f'<section class="section" id="{sid}">'
        f'<h2 class="section-title">{title}</h2>{body}</section>'
    )


def render_content_html(manual_id: str, ordered: list[tuple[str, list[dict[str, Any]]]]) -> tuple[str, list[dict[str, Any]]]:
    chapter_blocks: list[str] = []
    chapter_meta: list[dict[str, Any]] = []
    used_ids: set[str] = {t["id"] for _, topics in ordered for t in topics}
    for idx, (slug, topics) in enumerate(ordered):
        title = CHAPTER_TITLE[slug]
        kicker = CHAPTER_KICKER[slug]
        cid_base = f"{manual_id}--std-{slug}"
        cid = cid_base
        suffix = 2
        while cid in used_ids:
            cid = f"{cid_base}-{suffix}"
            suffix += 1
        used_ids.add(cid)
        sections_meta = []
        for t in topics:
            t["id"] = t["id"]  # already namespaced
            sections_meta.append({
                "id": t["id"],
                "title": t["norm"],
                "sourcePages": sorted(set(t.get("sourcePages") or [])),
            })
        sections_html = "".join(render_section_html(t) for t in topics)
        chapter_blocks.append(
            f'<section class="chapter" data-chapter="{idx}" id="{html.escape(cid, quote=True)}">'
            f'<header class="chapter-head"><div class="chapter-kicker">{html.escape(kicker, quote=False)}</div>'
            f'<h1>{html.escape(title, quote=False)}</h1></header>'
            f'{sections_html}</section>'
        )
        pages = [p for t in topics for p in (t.get("sourcePages") or []) if isinstance(p, int)]
        chapter_meta.append({
            "_slug": slug,
            "id": cid,
            "title": title,
            "sourcePageStart": min(pages) if pages else None,
            "sourcePageEnd": max(pages) if pages else None,
            "sections": sections_meta,
        })
    content = normalize_h3_in_html("\n".join(chapter_blocks))
    return content, chapter_meta


def standardize_manual(manual_path: Path, *, write: bool = False) -> dict[str, Any]:
    meta_path = manual_path / "manual.json"
    content_path = manual_path / "content.html"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    content = content_path.read_text(encoding="utf-8", errors="ignore")
    soup = make_soup(content)
    raw_topics = extract_raw_topics(meta, soup)
    ordered = build_standard_structure(meta, raw_topics)
    new_content, chapter_meta = render_content_html(meta["id"], ordered)
    quick = build_quick_reference(chapter_meta)
    # remove internal helper key before storing
    for ch in chapter_meta:
        ch.pop("_slug", None)
    new_meta = dict(meta)
    new_meta["chapters"] = chapter_meta
    new_meta["quickReference"] = quick
    new_meta["templateVersion"] = TEMPLATE_VERSION
    if isinstance(new_meta.get("stats"), dict):
        new_meta["stats"] = dict(new_meta["stats"])
        new_meta["stats"]["chapters"] = len(chapter_meta)
        new_meta["stats"]["sections"] = sum(len(c["sections"]) for c in chapter_meta)
    changed = False
    if write:
        if new_content != content:
            tmp = content_path.with_suffix(".html.tmp")
            tmp.write_text(new_content, encoding="utf-8")
            tmp.replace(content_path)
            changed = True
        new_meta_text = json.dumps(new_meta, indent=2, ensure_ascii=False) + "\n"
        if new_meta_text != meta_path.read_text(encoding="utf-8"):
            tmp = meta_path.with_suffix(".json.tmp")
            tmp.write_text(new_meta_text, encoding="utf-8")
            tmp.replace(meta_path)
            changed = True
        report_path = manual_path / "normalization-report.json"
        if report_path.exists():
            try:
                report = json.loads(report_path.read_text(encoding="utf-8"))
                report["chapters"] = len(chapter_meta)
                report["sections"] = sum(len(c["sections"]) for c in chapter_meta)
                report["standardTemplate"] = TEMPLATE_VERSION
                report_text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
                if report_text != report_path.read_text(encoding="utf-8"):
                    report_path.write_text(report_text, encoding="utf-8")
                    changed = True
            except Exception:
                pass
    return {
        "id": meta["id"],
        "raw_sections": len(raw_topics),
        "sections": sum(len(c["sections"]) for c in chapter_meta),
        "chapters": [c["title"] for c in chapter_meta],
        "changed": changed,
        "manual": new_meta,
    }


def update_registry(root: Path, results: list[dict[str, Any]]) -> bool:
    path = root / "data" / "service-manuals.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    by_id = {m["id"]: m for m in results}
    changed = False
    for entry in doc.get("manuals") or []:
        res = by_id.get(entry.get("id"))
        if not res:
            continue
        manual = res["manual"]
        for key in ("chapters", "quickReference"):
            if entry.get(key) != manual.get(key):
                entry[key] = manual.get(key)
                changed = True
        if entry.get("templateVersion") != manual.get("templateVersion"):
            entry["templateVersion"] = manual.get("templateVersion")
            changed = True
    if changed:
        text = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manual", action="append", default=[], help="Manual id to process (repeatable; default all)")
    parser.add_argument("--dry-run", action="store_true", help="Analyze and print summary without writing")
    parser.add_argument("--report", type=Path, default=None, help="Write a JSON summary report")
    args = parser.parse_args()

    manuals_root = ROOT / "manuals"
    if args.manual:
        ids = []
        for value in args.manual:
            ids.extend(x.strip() for x in value.split(",") if x.strip())
    else:
        ids = sorted(p.parent.name for p in manuals_root.glob("*/manual.json"))
    missing = [mid for mid in ids if not (manuals_root / mid / "manual.json").is_file()]
    if missing:
        raise SystemExit(f"Missing manual package(s): {', '.join(missing)}")

    results = []
    for i, mid in enumerate(ids, 1):
        res = standardize_manual(manuals_root / mid, write=not args.dry_run)
        results.append(res)
        print(
            f"[{i}/{len(ids)}] {mid}: {res['raw_sections']} raw sections -> "
            f"{res['sections']} topics in {len(res['chapters'])} chapters"
            + ("" if args.dry_run else (" (updated)" if res["changed"] else " (unchanged)"))
        )
    registry_changed = False
    if not args.dry_run:
        registry_changed = update_registry(ROOT, results)
    total_raw = sum(r["raw_sections"] for r in results)
    total_topics = sum(r["sections"] for r in results)
    channel_counts = Counter(ch for r in results for ch in r["chapters"])
    print(
        f"Standardized {len(results)} manual(s): {total_raw} source sections -> {total_topics} topics; "
        f"{len(channel_counts)} chapter types; registry_changed={registry_changed}"
    )
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps([
                {
                    "id": r["id"],
                    "raw_sections": r["raw_sections"],
                    "sections": r["sections"],
                    "chapters": r["chapters"],
                }
                for r in results
            ], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
